from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def edit(file,old,new):
 p=root/file;s=p.read_text(encoding='utf-8-sig');assert s.count(old)==1,(file,old[:120],s.count(old));p.write_text(s.replace(old,new),encoding='utf-8')
for f,where in [('ReportRefreshOwner.cs','projects/Demo.Web.Core'),('ReportSelectionRouter.cs','projects/MmsWebLab'),('RefreshAndSelectionTests.cs','verification/CoreTests')]:
 (root/where/f).write_bytes((Path(__file__).parent/f).read_bytes())
edit('projects/Demo.Web.Core/Demo.Web.Core.csproj','    <Compile Include="ResourceCleanup.cs" />','    <Compile Include="ResourceCleanup.cs" />\n    <Compile Include="ReportRefreshOwner.cs" />')
edit('projects/MmsWebLab/MmsWebLab.csproj','    <Compile Include="ReportMapCoordinator.cs" />','    <Compile Include="ReportMapCoordinator.cs" />\n    <Compile Include="ReportSelectionRouter.cs" />')
# SelectionRequest is the real message type, linked into the Core test project.
matches=list(projects.rglob('SelectionRequest.cs'));assert len(matches)==1
req=matches[0].relative_to(projects).as_posix()
edit('verification/CoreTests/CoreTests.csproj','    <ProjectReference Include="../../projects/Demo.Web.Core/Demo.Web.Core.csproj" />',
 '    <ProjectReference Include="../../projects/Demo.Web.Core/Demo.Web.Core.csproj" />\n    <Compile Include="../../projects/MmsWebLab/ReportSelectionRouter.cs" Link="ReportSelectionRouter.cs" />\n    <Compile Include="../../projects/'+req+'" Link="SelectionRequest.cs" />')
edit('verification/CoreTests/Program.cs','        Console.WriteLine("CORE105_BATCH_FAILURES_PASS");','        Console.WriteLine("CORE105_BATCH_FAILURES_PASS");\n        await RefreshAndSelectionTests.RunAsync();')
# Extract refresh scheduling/lifetime. Data preparation and commit remain in the existing coordinator.
p=projects/'MmsWebLab/ReportMapCoordinator.cs';s=p.read_text(encoding='utf-8-sig')
assert 'internal sealed class ReportMapCoordinator : IDisposable' in s
start=s.index('        private Action _notify;');end=s.index('        #endregion',start)
s=s[:start]+'''        private readonly ReportRefreshOwner _lifecycle;
        private bool _selectionDirty;
'''+s[end:]
s=s.replace('public bool IsReady => !_dirty && !_failed;', 'public bool IsReady => _lifecycle.IsReady;').replace('public bool HasFailed => _failed;', 'public bool HasFailed => _lifecycle.HasFailed;').replace('public string Status => _failed ? "분석 갱신 실패 · 다시 분석" : _dirty ? "분석 갱신 중" : "분석 갱신 완료";','public string Status => HasFailed ? "분석 갱신 실패 · 다시 분석" : _lifecycle.IsDirty ? "분석 갱신 중" : "분석 갱신 완료";')
s=s.replace('_notify = notify;', '''_lifecycle = new ReportRefreshOwner(
                token => PrepareAndCommitAsync(_state.CaptureScope(), token),
                notify, Console.Error.WriteLine);''')
start=s.index('        public void ApplyChange(');end=s.index('        // 준비는',start)
s=s[:start]+'''        public void ApplyChange(SelectionDelta delta)
        {
            if (_lifecycle.IsClosed) return;

            if (delta.FilterChanged || delta.ExclusionsChanged)
            {
                _selectionDirty |= delta.HasSelectionChanges;
                _lifecycle.Invalidate();
            }
            else if (delta.HasSelectionChanges)
            {
                if (!IsReady)
                {
                    _selectionDirty = true;
                    return;
                }

                try
                {
                    Map.ApplySelection(delta);
                    MapB.ApplySelection(delta);
                    DieMap.ApplySelection(delta);
                    DieMapB.ApplySelection(delta);
                    _chartModule.ApplySelection(delta);
                }
                catch (Exception error)
                {
                    // Any partial incremental commit is repaired from the
                    // authoritative selection on explicit retry.
                    _selectionDirty = true;
                    _lifecycle.Fail(error);
                }
            }
        }

        public Task BuildInitialAsync(CancellationToken token) => PrepareAndCommitAsync(_state.CaptureScope(), token);

        public void SetActive(bool active) => _lifecycle.SetActive(active);

        public void Retry() => _lifecycle.Retry();

'''+s[end:]
start=s.index('        public Task CloseAsync()');end=s.index('        private WaferMapViewModel GetMap',start)
s=s[:start]+'''        public Task CloseAsync() => _lifecycle.CloseAsync();

        public void Dispose() => _lifecycle.Stop();

'''+s[end:]
s=s.replace('_disposed','_lifecycle.IsClosed')
assert '_request' not in s and '_notify' not in s and '_refresh' not in s
p.write_text(s,encoding='utf-8')
# Move module identity/scope logic out of ReportSession; keep bus composition in the owning VM.
p=projects/'MmsWebLab/ReportSession.cs';s=p.read_text(encoding='utf-8-sig')
assert s.count('        private string _selectionSender;')==1
s=s.replace('        private string _selectionSender;','        private readonly ReportSelectionRouter _selection;')
needle='            Subscriptions.Add(_bus.Listen<SelectionRequest>().Where(message => message.ParentGUID == CurrentGUID && modules.Any(m => m.CurrentGUID == message.CurrentGUID)).Subscribe(OnSelectionRequest));'
assert s.count(needle)==1
s=s.replace(needle,'''            _selection = new ReportSelectionRouter(_state, CurrentGUID,
                _waferModule.CurrentGUID, _dieModule.CurrentGUID, _chartModule.CurrentGUID,
                _detailModule.CurrentGUID, ThumbnailModule.CurrentGUID,
                () => _maps.IsReady, ThumbnailModule.GetScope);
            Subscriptions.Add(_bus.Listen<SelectionRequest>().Subscribe(OnSelectionRequest));''')
a=s.index('        private void OnSelectionRequest(');b=s.index('        private void PublishChange(',a)
s=s[:a]+'''        private void OnSelectionRequest(SelectionRequest message)
        {
            if (!_closed && !IsDisposed) _selection.Route(message);
        }

'''+s[b:]
s=s.replace('_selectionSender','_selection.CurrentSender')
# Reactive LINQ extension Subscribe is supplied by System namespace; keep using
# until actual compile confirms no semantic changes.
p.write_text(s,encoding='utf-8')
edit('verification/build_candidate.sh','CANDIDATE106_BUILD_PASS','CANDIDATE107_BUILD_PASS')
p=projects/'MmsWebLab.Browser/wwwroot/index.html';s=p.read_text();assert '106-r3-candidate' in s;p.write_text(s.replace('106-r3-candidate','107-r2-candidate'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
 if v.get('source')!='web':continue
 for ref in v['refs']:
  lines=(projects/ref['file']).read_text().splitlines()
  if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
  matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  assert len(matches)==1,ref
  ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'106-r3-candidate',b'107-r2-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
 s=p.read_text().replace('/tmp/integration106','/tmp/integration107').replace('/tmp/site106','/tmp/site107').replace('/tmp/mms106.zip','/tmp/mms107.zip').replace('INTEGRATED106_PASS','INTEGRATED107_PASS')
 s=s.replace('files.count()==150','files.count()==152').replace('150 exact sources','152 exact sources')
 p.write_text(s)
for p in projects.rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms107.zip')),(integration,Path('/tmp/integration107.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH107_PASS',flush=True)
