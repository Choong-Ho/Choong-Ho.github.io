from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET,re
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def edit(file,old,new):
 p=root/file;s=p.read_text(encoding='utf-8-sig');assert s.count(old)==1,(file,old[:120],s.count(old));p.write_text(s.replace(old,new),encoding='utf-8')
def change(file,fn):
 p=root/file;s=p.read_text(encoding='utf-8-sig');t=fn(s);assert t!=s,file;p.write_text(t,encoding='utf-8')
# Separate the projection transition policy from ReportSession's lifecycle orchestration.
p=projects/'Demo.Web.Core/ThumbnailProjectionState.cs'
p.write_text('''using System.Collections.Generic;

namespace IndependentDemo.Core
{
    // A plan is computed from the current report state and committed only after
    // the view-model projection succeeds. A failed projection stays dirty.
    public sealed class ThumbnailProjectionState
    {
        private bool _selectedOnly;
        private bool _dirty;

        public bool LastExternalSelection { get; private set; }

        public void Invalidate() => _dirty = true;

        public Plan Prepare(AnalysisState state, bool showSelectedOnly,
            bool externalSelection, int selectionCount, SelectionDelta delta)
        {
            LastExternalSelection = externalSelection;
            bool selectedOnly = showSelectedOnly && externalSelection && selectionCount != 0;
            bool rebuild = _dirty || selectedOnly != _selectedOnly ||
                delta.FilterChanged || delta.ExclusionsChanged;
            if (!rebuild && !selectedOnly) return null;

            HashSet<int> jobs = null;
            if (!rebuild)
            {
                jobs = new HashSet<int>();
                foreach (int id in delta.Added) jobs.Add(state.DetailRows[id].JobID);
                foreach (int id in delta.Removed) jobs.Add(state.DetailRows[id].JobID);
                if (jobs.Count == 0) return null;
            }

            bool restoreDefault = !selectedOnly && !state.Lot.HasValue &&
                !state.Die.HasValue && state.ExclusionCount == 0;
            _dirty = true;
            return new Plan(selectedOnly, jobs, restoreDefault);
        }

        public void Commit(Plan plan)
        {
            _selectedOnly = plan.SelectedOnly;
            _dirty = false;
        }

        public sealed class Plan
        {
            internal Plan(bool selectedOnly, IReadOnlySet<int> changedJobs, bool restoreDefault)
            {
                SelectedOnly = selectedOnly;
                ChangedJobs = changedJobs;
                RestoreDefault = restoreDefault;
            }

            public bool SelectedOnly { get; }
            public IReadOnlySet<int> ChangedJobs { get; }
            public bool RestoreDefault { get; }

            public bool Includes(AnalysisState state, Measurement row) =>
                !state.IsExcluded(row.Id) &&
                (SelectedOnly ? state.IsSelected(row.Id) : state.MatchesFilter(row));
        }
    }
}
''',encoding='utf-8')
edit('projects/Demo.Web.Core/Demo.Web.Core.csproj','    <Compile Include="SelectionDelta.cs" />','    <Compile Include="SelectionDelta.cs" />\n    <Compile Include="ThumbnailProjectionState.cs" />')
edit('projects/MmsWebLab/ReportSession.cs','''        private bool _projectedSelection;
        private bool _projectionDirty = true;
        private bool _lastExternalSelection;''','''        private readonly ThumbnailProjectionState _projection = new ThumbnailProjectionState();''')
change('projects/MmsWebLab/ReportSession.cs',lambda s:s.replace('_projectionDirty = true;', '_projection.Invalidate();').replace('_lastExternalSelection, new SelectionDelta()', '_projection.LastExternalSelection, new SelectionDelta()').replace('            _projectionDirty = false; // 초기 Job 배열은 전체 범위와 일치하므로 재투영하지 않는다.\n',''))
p=projects/'MmsWebLab/ReportSession.cs';s=p.read_text();a=s.index('            // 66차의 외부 선택 투영 옵션');b=s.index('        private void ConfirmExclude()',a)
s=s[:a]+'''            // Own-list selection does not force a selected-only projection.
            var plan = _projection.Prepare(_state, ShowSelectedOnly,
                message.IsSelection, message.SelectionCount, message.Delta);
            if (plan == null)
            {
                return;
            }

            ThumbnailModule.ApplyProjection(row => plan.Includes(_state, row),
                plan.ChangedJobs, plan.RestoreDefault);
            _projection.Commit(plan);
            OnPropertyChanged(nameof(Status));
        }

'''+s[b:];p.write_text(s)
# Actual production Core planner regression with real AnalysisState and deltas.
edit('projects/MmsWebLab/ReportSession.cs','using System.Collections.Generic;\n','')
edit('verification/CoreTests/Program.cs','        Console.WriteLine("CORE103_POINTER_SEQUENCE_PASS");','''        Console.WriteLine("CORE103_POINTER_SEQUENCE_PASS");

        var projectedState = new AnalysisState(1000);
        var projection = new ThumbnailProjectionState();
        SelectionDelta projectedDelta = new SelectionDelta();
        projectedState.Changed += d => projectedDelta = d;
        Assert(projection.Prepare(projectedState, true, false, 0, projectedDelta) == null,
            "Initial default projection is already complete");
        projectedState.Select(new[] { 2, 3 }, false);
        var projectionPlan = projection.Prepare(projectedState, true, true,
            projectedState.SelectionCount, projectedDelta);
        Assert(projectionPlan.SelectedOnly && projectionPlan.ChangedJobs == null &&
            !projectionPlan.RestoreDefault && projectionPlan.Includes(projectedState, projectedState.DetailRows[2]) &&
            !projectionPlan.Includes(projectedState, projectedState.DetailRows[4]),
            "External selection creates a full selected-only projection");
        projection.Commit(projectionPlan);
        projectedState.Select(new[] { 4 }, true);
        projectionPlan = projection.Prepare(projectedState, true, true,
            projectedState.SelectionCount, projectedDelta);
        Assert(projectionPlan.SelectedOnly && projectionPlan.ChangedJobs.Count == 1 &&
            projectionPlan.ChangedJobs.Contains(projectedState.DetailRows[4].JobID), "Incremental projection only changes affected job");
        // Simulate an apply failure by deliberately not committing the plan.
        projectionPlan = projection.Prepare(projectedState, true, true,
            projectedState.SelectionCount, new SelectionDelta());
        Assert(projectionPlan != null && projectionPlan.ChangedJobs == null,
            "Uncommitted projection is rebuilt rather than silently treated as current");
        projection.Commit(projectionPlan);
        Assert(projection.Prepare(projectedState, true, true, projectedState.SelectionCount, new SelectionDelta()) == null,
            "An unchanged selected-only projection does not rebuild");
        projectedState.Filter(1, null);
        projectionPlan = projection.Prepare(projectedState, true, false, projectedState.SelectionCount, projectedDelta);
        Assert(!projectionPlan.SelectedOnly && !projectionPlan.RestoreDefault &&
            projectionPlan.Includes(projectedState, projectedState.DetailRows[3]) &&
            !projectionPlan.Includes(projectedState, projectedState.DetailRows[2]), "Filter projection respects current scope");
        projection.Commit(projectionPlan);
        projectedState.Filter(null, null);
        projectionPlan = projection.Prepare(projectedState, true, false, projectedState.SelectionCount, projectedDelta);
        Assert(projectionPlan.RestoreDefault && projectionPlan.ChangedJobs == null, "Cleared filter restores original groups");
        projection.Commit(projectionPlan);
        projection.Invalidate();
        projectionPlan = projection.Prepare(projectedState, true, false, projectedState.SelectionCount, new SelectionDelta());
        Assert(!projectionPlan.SelectedOnly && projectionPlan.RestoreDefault, "Own-list selection does not force selected-only projection");
        projection.Commit(projectionPlan);
        Assert(!projection.LastExternalSelection && new ThumbnailProjectionState().Prepare(projectedState, true, false, 0, new SelectionDelta()) == null,
            "Independent report projection state");
        Console.WriteLine("CORE104_PROJECTION_PASS");''')
# Native Click for a pure View action, no reflected CallMethodAction.
p=projects/'MmsWebLab/ReportView.xaml';s=p.read_text()
s=re.sub(r'\\n\\s+xmlns:(ei|i)="[^"]+"','',s) if False else s
for line in ['    xmlns:ei="clr-namespace:Microsoft.Expression.Interactivity.Core;assembly=OpenSilver.Expression.Interactions"\\n','    xmlns:i="clr-namespace:System.Windows.Interactivity;assembly=OpenSilver.Interactivity"\\n']:
 pass
s=s.replace('    xmlns:ei="clr-namespace:Microsoft.Expression.Interactivity.Core;assembly=OpenSilver.Expression.Interactions"\n','').replace('    xmlns:i="clr-namespace:System.Windows.Interactivity;assembly=OpenSilver.Interactivity"\n','')
old='''                <Button
                    Content="썸네일 보기"
                    Margin="6,0">
                    <i:Interaction.Triggers>
                        <i:EventTrigger EventName="Click">
                            <ei:CallMethodAction MethodName="ShowThumbnails" TargetObject="{Binding ElementName=ReportRoot}" />
                        </i:EventTrigger>
                    </i:Interaction.Triggers>
                </Button>'''
assert s.count(old)==1
s=s.replace(old,'''                <Button Content="썸네일 보기" Click="OnShowThumbnails" Margin="6,0" />''')
assert '<i:' not in s and '<ei:' not in s
# Fixed command objects and module references are stable for the Report lifetime.
s=re.sub(r'(Command|Model)="\{Binding ([A-Za-z0-9]+)\}"',r'\1="{Binding \2, Mode=OneWay}"',s)
s=re.sub(r'(Visibility|Text)="\{Binding (Lot[AB]Visibility|Status|ImageStatus)\}"',r'\1="{Binding \2, Mode=OneWay}"',s)
for binding,name in [('LotLabels','Lot 필터'),('DieLabels','Die 필터'),('Map.Options.Modes','맵 표시 모드'),('Resolutions','보간 해상도'),('Map.Options.DecimalPlaces','표시 소수점')]:
 needle='ItemsSource="{Binding '+binding+', Mode=OneTime}"'
 assert s.count(needle)==1,needle
 s=s.replace(needle,'AutomationProperties.Name="'+name+'"\n                    '+needle)
p.write_text(s)
edit('projects/MmsWebLab/ReportView.xaml.cs','        public void ShowThumbnails()','        private void OnShowThumbnails(object sender, RoutedEventArgs e)')
# Build contract: isolated package cache, guarded minimal runtime change before linker.
p=root/'verification/RuntimePatch';p.mkdir(exist_ok=True)
for name in ['RuntimePatch.csproj','Program.cs','README.md']:
 (p/name).write_bytes((Path(__file__).parent/'RuntimePatch'/name).read_bytes())
edit('verification/build_candidate.sh','dotnet publish projects/MmsWebLab.Browser/MmsWebLab.Browser.csproj', '''# Restore before applying the verified version-scoped fix. Never mutate a user-wide NuGet cache.
export NUGET_PACKAGES="$(mktemp -d /tmp/mms104-nuget.XXXXXXXX)"
trap 'rm -rf -- "$NUGET_PACKAGES"' EXIT
audit=(-p:NuGetAudit=true -p:NuGetAuditMode=all '-p:WarningsAsErrors=NU1901%3BNU1902%3BNU1903%3BNU1904')
dotnet restore projects/MmsWebLab.Browser/MmsWebLab.Browser.csproj "${audit[@]}"
if [ "\${MMS104_SKIP_RUNTIME_PATCH:-0}" != "1" ]; then
  runtime="$NUGET_PACKAGES/opensilver/3.3.3/lib/netstandard2.0/OpenSilver.dll"
  test -f "$runtime"
  dotnet run --project verification/RuntimePatch/RuntimePatch.csproj -c Release "${audit[@]}" -- "$runtime"
fi
dotnet publish projects/MmsWebLab.Browser/MmsWebLab.Browser.csproj --no-restore'''.replace('\\$','$'))
change('verification/build_candidate.sh',lambda s:s.replace('CANDIDATE103_BUILD_PASS','CANDIDATE104_BUILD_PASS'))
# Keep the independent source mirror and graph anchors exact.
change('projects/MmsWebLab.Browser/wwwroot/index.html',lambda s:s.replace('103-r2-candidate','104-r2-candidate'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
 if v.get('source')!='web':continue
 for ref in v['refs']:
  lines=(projects/ref['file']).read_text().splitlines()
  if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
  matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  if not matches and ref['file']=='MmsWebLab/ReportView.xaml.cs' and 'ShowThumbnails' in ref['anchor']:
   ref['anchor']='private void OnShowThumbnails'
   matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  if not matches and ref['file']=='MmsWebLab/ReportSession.cs' and 'projection' in ref['anchor'].lower():
   ref['anchor']='private void UpdateThumbnailProjection'
   matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  assert len(matches)==1,ref
  ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'103-r2-candidate',b'104-r2-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):p.write_text(p.read_text().replace('/tmp/integration103','/tmp/integration104').replace('/tmp/site103','/tmp/site104').replace('/tmp/mms103.zip','/tmp/mms104.zip').replace('INTEGRATED103_PASS','INTEGRATED104_PASS'))
for p in projects.rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms104.zip')),(integration,Path('/tmp/integration104.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH104_PASS',flush=True)
