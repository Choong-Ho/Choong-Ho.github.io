from pathlib import Path
import sys,zipfile,json,hashlib,re,textwrap
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def replace(s,old,new):
    assert s.count(old)==1,(old[:140],s.count(old))
    return s.replace(old,new)
def edit(rel,old,new):
    p=projects/rel;p.write_text(replace(p.read_text(),old,new))

# Shared immutable template definitions, not shared View instances. Preserve all
# native visual trees, group scroll semantics, commands and virtualization modes.
resources=[]
for rel,prefix,tag in [
    ('Demo.Web.Imaging/ThumbnailView.xaml','ThumbnailItem','local:ThumbnailListBox'),
    ('MmsWebLab/ThumbnailPanelView.xaml','ThumbnailGroup','ListBox'),
    ('MmsWebLab/DetailPanelView.xaml','DetailRow','controls:PagedListBox')]:
    p=projects/rel;s=p.read_text()
    for prop,key,typ in [('ItemsPanel',prefix+'Panel','ItemsPanelTemplate'),('ItemContainerStyle',prefix+'Container','Style'),('ItemTemplate',prefix+'Template','DataTemplate')]:
        pat=r'(?m)^[ \t]*<ListBox\.'+prop+r'>\n([\s\S]*?)^[ \t]*</ListBox\.'+prop+r'>\n'
        m=re.search(pat,s)
        assert m,(rel,prop)
        value=textwrap.dedent(m.group(1)).rstrip()
        value=replace(value,'<'+typ,'<'+typ+' x:Key="'+key+'"') if typ!='Style' else replace(value,'<Style TargetType=','<Style x:Key="'+key+'" TargetType=')
        if prefix=='ThumbnailItem':
            value=value.replace('<local:ThumbnailCell','<imaging:ThumbnailCell')
        if prefix=='DetailRow' and prop=='ItemTemplate':
            # The inner detail grid had five columns but six values; Group overlapped CD.
            columns=re.search(r'<Grid.ColumnDefinitions>\s*(?:<ColumnDefinition Width="\*"\s*/>\s*){5}</Grid.ColumnDefinitions>',value)
            assert columns
            block=columns.group()
            block=block.replace('</Grid.ColumnDefinitions>','    <ColumnDefinition Width="*"/>\n            </Grid.ColumnDefinitions>')
            value=value[:columns.start()]+block+value[columns.end():]
        resources.append(textwrap.indent(value,'    '))
        s=s[:m.start()]+s[m.end():]
        # Add shared resources on the actual list element (not its child).
        start=s.index('<'+tag);end=s.index('>',start)
        # Binding markup uses } not >. Keep existing opening tag syntax.
        s=s[:end]+'\n            '+prop+'="{StaticResource '+key+'}"'+s[end:]
    p.write_text(s)
p=projects/'MmsWebLab/LabTheme.xaml';s=p.read_text()
s=replace(s,'</ResourceDictionary>','    <!-- Shared native list templates; containers and bindings are instantiated per item. -->\n'+'\n'.join(resources)+'\n</ResourceDictionary>')
# Navigation actions belong solely to the view/control; remove per-template
# ElementName/TemplatedParent action bindings. Keep the same RepeatButton.
for action in ['ScrollFirst','ScrollPrevious','ScrollNext','ScrollLast']:
    pat=r'(<controls:PathRepeatButton\s+)([\s\S]*?)(>\s*<i:Interaction.Triggers>\s*<i:EventTrigger EventName="Click">\s*<ei:CallMethodAction MethodName="'+action+r'" TargetObject="\{Binding RelativeSource=\{RelativeSource TemplatedParent\}\}" />\s*</i:EventTrigger>\s*</i:Interaction.Triggers>\s*</controls:PathRepeatButton>)'
    # Restrict search to one button, so earlier buttons cannot be consumed.
    pat=pat.replace('([\\s\\S]*?)','([^>]*?)')
    s,n=re.subn(pat,lambda m:m.group(1)+'x:Name="PART_'+action+'"\n                                '+m.group(2)+' />',s)
    assert n==1,(action,n)
p.write_text(s)
rel='Demo.Web.Imaging/ThumbnailListBox.cs'
edit(rel,'using System.Windows.Input;','using System.Windows.Input;\nusing System.Windows.Controls.Primitives;\nusing IndependentDemo.Core;')
edit(rel,'        private ScrollViewer _scrollViewer;','''        private ScrollViewer _scrollViewer;
        private ButtonBase _first, _previous, _next, _last;''')
edit(rel,'''            Loaded += OnLoaded;
            Unloaded += OnUnloaded;''','''            VisualLifetimeProbe.Track("ThumbnailListBox", this);
            Loaded += OnLoaded;
            Unloaded += OnUnloaded;''')
edit(rel,'''            base.OnApplyTemplate();
            _scrollViewer = GetTemplateChild("ScrollViewer") as ScrollViewer;
            UpdateNavigation();''','''            DetachNavigation();
            base.OnApplyTemplate();
            _scrollViewer = GetTemplateChild("ScrollViewer") as ScrollViewer;
            _first = GetTemplateChild("PART_ScrollFirst") as ButtonBase;
            _previous = GetTemplateChild("PART_ScrollPrevious") as ButtonBase;
            _next = GetTemplateChild("PART_ScrollNext") as ButtonBase;
            _last = GetTemplateChild("PART_ScrollLast") as ButtonBase;
            if (_first != null) _first.Click += FirstClick;
            if (_previous != null) _previous.Click += PreviousClick;
            if (_next != null) _next.Click += NextClick;
            if (_last != null) _last.Click += LastClick;
            UpdateNavigation();''')
edit(rel,'        private void OnLoaded(object sender, RoutedEventArgs e)','''        private void DetachNavigation()
        {
            if (_first != null) _first.Click -= FirstClick;
            if (_previous != null) _previous.Click -= PreviousClick;
            if (_next != null) _next.Click -= NextClick;
            if (_last != null) _last.Click -= LastClick;
            _first = _previous = _next = _last = null;
            _scrollViewer = null;
        }

        private void FirstClick(object sender, RoutedEventArgs e) => ScrollFirst();

        private void PreviousClick(object sender, RoutedEventArgs e) => ScrollPrevious();

        private void NextClick(object sender, RoutedEventArgs e) => ScrollNext();

        private void LastClick(object sender, RoutedEventArgs e) => ScrollLast();

        private void OnLoaded(object sender, RoutedEventArgs e)''')
# Pure camera UI actions: native events; business selection remains VM commands.
p=projects/'Demo.Web.Visualization/MapView.xaml';s=p.read_text()
for action in ['ZoomOut','ZoomIn','Reset']:
    pat=r'(<Button\b[^>]*?)>\s*<i:Interaction.Triggers>\s*<i:EventTrigger EventName="Click">\s*<ei:CallMethodAction MethodName="'+action+r'" TargetObject="\{Binding ElementName=MapRoot\}" />\s*</i:EventTrigger>\s*</i:Interaction.Triggers>\s*</Button>'
    s,n=re.subn(pat,lambda m:m.group(1)+' Click="'+action+'Click" />',s)
    assert n==1,(action,n)
p.write_text(s)
rel='Demo.Web.Visualization/MapView.xaml.cs'
edit(rel,'            InitializeComponent();\n            Viewport.LostMouseCapture','            InitializeComponent();\n            VisualLifetimeProbe.Track("MapView", this);\n            Viewport.LostMouseCapture')
edit(rel,'        public void ZoomIn() =>','''        private void ZoomInClick(object sender, RoutedEventArgs e) => ZoomIn();

        private void ZoomOutClick(object sender, RoutedEventArgs e) => ZoomOut();

        private void ResetClick(object sender, RoutedEventArgs e) => Reset();

        public void ZoomIn() =>''')
# Separate opt-in diagnostics for actual child visuals. The original model
# lifetime measurements are unchanged, and the normal path stores nothing.
p=projects/'Demo.Web.Core/VisualLifetimeProbe.cs'
p.write_text('''using System;
using System.Collections.Generic;
using System.Text;

namespace IndependentDemo.Core
{
    // 진단이 명시적으로 활성화된 경우에만 실제 UI 자식의 수명을 관찰한다.
    public static class VisualLifetimeProbe
    {
        #region Fields
        private sealed class Observation
        {
            internal int Created;
            internal readonly List<WeakReference<object>> References = new List<WeakReference<object>>();
        }

        private static readonly Dictionary<string, Observation> Observations = new Dictionary<string, Observation>();
        private static bool _enabled;
        #endregion

        #region Methods
        public static void Begin()
        {
            Observations.Clear();
            _enabled = true;
        }

        public static void End()
        {
            _enabled = false;
            Observations.Clear();
        }

        public static void Track(string kind, object visual)
        {
            if (!_enabled || visual == null)
            {
                return;
            }
            if (!Observations.TryGetValue(kind, out var observation))
            {
                observation = new Observation();
                Observations.Add(kind, observation);
            }
            observation.Created++;
            if ((observation.Created & 63) == 0)
            {
                observation.References.RemoveAll(reference => !reference.TryGetTarget(out _));
            }
            observation.References.Add(new WeakReference<object>(visual));
        }

        public static string Snapshot()
        {
            var result = new StringBuilder();
            foreach (var pair in Observations)
            {
                pair.Value.References.RemoveAll(reference => !reference.TryGetTarget(out _));
                if (result.Length != 0) result.Append(';');
                result.Append(pair.Key).Append(':').Append(pair.Value.Created).Append(':').Append(pair.Value.References.Count);
            }
            return result.ToString();
        }
        #endregion
    }
}
''')
edit('Demo.Web.Core/Demo.Web.Core.csproj','    <Compile Include="ViewCache.cs" />','    <Compile Include="ViewCache.cs" />\n    <Compile Include="VisualLifetimeProbe.cs" />')
for rel,kind in [('Demo.Web.Imaging/ThumbnailCell.xaml.cs','ThumbnailCell'),('Demo.Web.Imaging/ThumbnailView.xaml.cs','ThumbnailView'),('MmsWebLab/ThumbnailPanelView.xaml.cs','ThumbnailPanelView'),('MmsWebLab/DetailPanelView.xaml.cs','DetailPanelView'),('MmsWebLab/ChartPanelView.xaml.cs','ChartPanelView')]:
    p=projects/rel;s=p.read_text()
    if 'using IndependentDemo.Core;' not in s:s='using IndependentDemo.Core;\n'+s
    s=replace(s,'            InitializeComponent();','            InitializeComponent();\n            VisualLifetimeProbe.Track("'+kind+'", this);'+('\n            VisualLifetimeProbe.Track("ThumbnailImage", Picture);' if kind=='ThumbnailCell' else ''))
    p.write_text(s)
edit('MmsWebLab.Browser/RuntimeDiagnostics.cs','using System.Windows;','using System.Windows;\nusing IndependentDemo.Core;')
edit('MmsWebLab.Browser/RuntimeDiagnostics.cs','        [JSExport]\n        public static void BeginLifetimeObservation()','''        [JSExport]
        public static void BeginVisualObservation() => VisualLifetimeProbe.Begin();

        [JSExport]
        public static string VisualSnapshot()
        {
            GC.GetTotalMemory(true);
            return VisualLifetimeProbe.Snapshot();
        }

        [JSExport]
        public static void EndVisualObservation() => VisualLifetimeProbe.End();

        [JSExport]
        public static void BeginLifetimeObservation()''')
# Preserve exact source inspector anchors and expose the shared resources.
p=projects/'MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('96-candidate','97-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE96_BUILD_PASS','CANDIDATE97_BUILD_PASS'))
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
for key,file,anchor in [('web78-image','MmsWebLab/LabTheme.xaml','<DataTemplate x:Key="ThumbnailItemTemplate">'),('web78-image','Demo.Web.Imaging/ThumbnailListBox.cs','private void DetachNavigation()')]:
    lines=(projects/file).read_text().splitlines()
    a[key]['refs'].append({'file':file,'line':next(i+1 for i,line in enumerate(lines) if anchor in line),'anchor':anchor})
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration96','/tmp/integration97').replace('/tmp/site96','/tmp/site97').replace('/tmp/mms96.zip','/tmp/mms97.zip').replace('INTEGRATED96_PASS','INTEGRATED97_PASS').replace('HTTP96_INTEGRATED_PASS','HTTP97_INTEGRATED_PASS').replace('files.count()==143','files.count()==144').replace('143 exact sources','144 exact sources'))
for directory,out in [(root,Path('/tmp/mms97.zip')),(integration,Path('/tmp/integration97.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH97_PASS',flush=True)
