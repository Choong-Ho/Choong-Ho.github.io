from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root, integration = map(Path,sys.argv[1:3])
projects=root/'projects'
def edit(file,old,new):
    p=projects/file
    s=p.read_text(encoding='utf-8-sig')
    assert s.count(old)==1,(file,old[:100],s.count(old))
    p.write_text(s.replace(old,new),encoding='utf-8')
# Platform independent gesture state: no references to visual, model or command.
edit('Demo.Web.Core/AnalysisInput.cs','    public enum ListNavigation', '''    // Native click count can span keyboard actions or different controls.
    // Accept a double click only when an uninterrupted pair belongs to this list.
    public sealed class PointerClickSequence
    {
        private bool _pending;
        private int _id;
        private SelectionModifiers _modifiers;
        private long _serial;

        public void Reset() => _pending = false;

        public int Register(int id, SelectionModifiers modifiers, int nativeCount, long serial)
        {
            // OpenSilver 3.3.3 already enforces the native 400ms/<5px interval.
            // A consecutive browser input serial disallows intervening physical
            // input without depending on transient focus and container recycling.
            bool paired = _pending && id == _id && modifiers == _modifiers &&
                nativeCount >= 2 && serial > 0 && _serial > 0 && serial - _serial == 1;
            if (paired)
            {
                Reset();
                return 2;
            }

            _id = id;
            _modifiers = modifiers;
            _serial = serial;
            _pending = true;
            return 1;
        }
    }

    public enum ListNavigation''')
edit('Demo.Web.Imaging/ThumbnailListBox.cs','        private ScrollViewer _scrollViewer;', '''        private ScrollViewer _scrollViewer;
        private readonly PointerClickSequence _pointer = new PointerClickSequence();

        public static bool TracePointerInput { get; set; }''')
edit('Demo.Web.Imaging/ThumbnailListBox.cs','            DetachNavigation();\n            base.OnApplyTemplate();','            _pointer.Reset();\n            DetachNavigation();\n            base.OnApplyTemplate();')
edit('Demo.Web.Imaging/ThumbnailListBox.cs','        private void OnUnloaded(object sender, RoutedEventArgs e) => LayoutUpdated -= OnLayoutUpdated;', '''        private void OnUnloaded(object sender, RoutedEventArgs e)
        {
            LayoutUpdated -= OnLayoutUpdated;
            _pointer.Reset();
        }

        internal int RegisterPointer(int id, SelectionModifiers modifiers, MouseButtonEventArgs e)
        {
            // The browser adapter exposes event ordering only, no input content.
            // Selection, double-click recognition and commands remain in C#.
            long serial = (long)OpenSilver.Interop.ExecuteJavaScriptGetResult<double>(
                "window.__mmsInputSequence || 0");
            int count = _pointer.Register(id, modifiers, e.ClickCount, serial);
            if (TracePointerInput)
            {
                Console.WriteLine($"INPUT103_POINTER id={id} native={e.ClickCount} normalized={count} modifiers={modifiers} serial={serial}");
            }
            return count;
        }''')
edit('Demo.Web.Imaging/ThumbnailListBox.cs','            var keys = Keyboard.Modifiers;', '''            // Even a non-navigation key interrupts a pointer double-click sequence.
            _pointer.Reset();
            if (TracePointerInput) Console.WriteLine($"INPUT103_KEY {e.Key}");
            var keys = Keyboard.Modifiers;''')
edit('Demo.Web.Imaging/ThumbnailCell.xaml','''    xmlns:ei="clr-namespace:Microsoft.Expression.Interactivity.Core;assembly=OpenSilver.Expression.Interactions"
    xmlns:i="clr-namespace:System.Windows.Interactivity;assembly=OpenSilver.Interactivity"
''','')
edit('Demo.Web.Imaging/ThumbnailCell.xaml','''                AutomationProperties.Name="{Binding ImageName, Mode=OneWay}">
                <i:Interaction.Triggers>
                    <i:EventTrigger EventName="MouseLeftButtonDown">
                        <ei:CallMethodAction MethodName="FocusList" TargetObject="{Binding ElementName=CellRoot}" />
                        <i:InvokeCommandAction
                            Command="{Binding Owner.ImageInputCommand, Mode=OneWay}"
                            EventArgsConverter="{StaticResource MeasurementPointerInput}"
                            EventArgsConverterParameter="{Binding Mode=OneWay}" />
                    </i:EventTrigger>
                </i:Interaction.Triggers>
            </Image>''','''                AutomationProperties.Name="{Binding ImageName, Mode=OneWay}"
                MouseLeftButtonDown="OnImagePointerDown" />''')
edit('Demo.Web.Imaging/ThumbnailCell.xaml.cs','using System.Windows.Media;','using System.Windows.Media;\nusing System.Windows.Input;')
edit('Demo.Web.Imaging/ThumbnailCell.xaml.cs','        public MeasureDataInfo Item', '''        public static readonly DependencyProperty ImageInputCommandProperty =
            DependencyProperty.Register(nameof(ImageInputCommand), typeof(ICommand),
                typeof(ThumbnailCell), new PropertyMetadata(null));

        public ICommand ImageInputCommand
        {
            get => (ICommand)GetValue(ImageInputCommandProperty);
            set => SetValue(ImageInputCommandProperty, value);
        }

        public MeasureDataInfo Item''')
edit('Demo.Web.Imaging/ThumbnailCell.xaml.cs','''        // 포커스만 이동한다. 선택과 원본 조회는 XAML에서 소유 ViewModel에 연결한다.
        public void FocusList()
        {
            DependencyObject ancestor = this;
            while ((ancestor = VisualTreeHelper.GetParent(ancestor)) != null)
            {
                if (ancestor is ThumbnailListBox list)
                {
                    list.Focus();
                    break;
                }
            }
        }''','''        // UI input adapter only. The XAML-bound command owns selection and original lookup.
        private void OnImagePointerDown(object sender, MouseButtonEventArgs e)
        {
            var item = Item;
            var list = FindList();
            var command = ImageInputCommand;
            if (!_loaded || item == null || list == null || command == null) return;

            list.Focus();
            var modifiers = SelectionModifiers.None;
            if (Keyboard.Modifiers.HasFlag(ModifierKeys.Control)) modifiers |= SelectionModifiers.Toggle;
            if (Keyboard.Modifiers.HasFlag(ModifierKeys.Shift)) modifiers |= SelectionModifiers.Extend;
            var request = (item, modifiers, list.RegisterPointer(item.Data.Id, modifiers, e));
            if (command.CanExecute(request)) command.Execute(request);
        }

        private ThumbnailListBox FindList()
        {
            DependencyObject ancestor = this;
            while ((ancestor = VisualTreeHelper.GetParent(ancestor)) != null)
            {
                if (ancestor is ThumbnailListBox list) return list;
            }
            return null;
        }''')
edit('MmsWebLab/LabTheme.xaml','<imaging:ThumbnailCell Item="{Binding}"/>','<imaging:ThumbnailCell Item="{Binding Mode=OneWay}" ImageInputCommand="{Binding Owner.ImageInputCommand, Mode=OneWay}"/>')
edit('MmsWebLab.Browser/RuntimeDiagnostics.cs','        [JSExport]\n        public static int RetainedRasterBytes()', '''        [JSExport]
        public static void TraceThumbnailPointer(bool enabled) =>
            ThumbnailListBox.TracePointerInput = enabled;

        [JSExport]
        public static int RetainedRasterBytes()''')
p=root/'verification/CoreTests/Program.cs'
s=p.read_text()
needle='        var membership = new AnalysisState(100000);'
assert s.count(needle)==1
s=s.replace(needle,'''        var pointer = new PointerClickSequence();
        Assert(pointer.Register(2, SelectionModifiers.None, 1, 100) == 1, "First pointer selects");
        pointer.Reset();
        Assert(pointer.Register(2, SelectionModifiers.None, 2, 110) == 1, "Stale framework click count after keyboard is single");
        Assert(pointer.Register(2, SelectionModifiers.None, 3, 111) == 2, "Real consecutive pair after stale count opens once");
        Assert(pointer.Register(2, SelectionModifiers.None, 4, 112) == 1, "Completed pair does not repeat");
        Assert(pointer.Register(4, SelectionModifiers.None, 2, 113) == 1, "Different ID starts a pair");
        Assert(pointer.Register(4, SelectionModifiers.Toggle, 2, 114) == 1, "Different modifiers start a pair");
        Assert(pointer.Register(4, SelectionModifiers.Toggle, 2, 116) == 1, "Intervening physical event invalidates pair");
        Assert(pointer.Register(4, SelectionModifiers.Toggle, 1, 117) == 1, "Native time and distance rejection respected");
        Assert(pointer.Register(4, SelectionModifiers.Toggle, 2, 118) == 2, "Same physical pair remains supported");
        Assert(pointer.Register(4, SelectionModifiers.Toggle, 2, 0) == 1, "Absent serial fails closed");
        Assert(pointer.Register(4, SelectionModifiers.Toggle, 2, 0) == 1, "Absent serial cannot open original");
        Console.WriteLine("CORE103_POINTER_SEQUENCE_PASS");
''' +needle)
p.write_text(s)
# Existing public source and diagram exactness contract.
p=projects/'MmsWebLab.Browser/wwwroot/index.html'
s=p.read_text().replace('102-candidate','103-r2-candidate')
needle='    <script>\n        (function () {\n            const script = document.createElement'
assert s.count(needle)==1
# Install the sequence counter before the framework's input listeners. Only a
# monotonically increasing number is stored, never input values or DOM targets.
s=s.replace(needle,'''    <script>
        (() => {
            let serial = 0;
            Object.defineProperty(window, '__mmsInputSequence', { get: () => serial });
            const advance = () => { serial++; };
            for (const type of ['pointerdown', 'keydown', 'wheel', 'pointercancel'])
                document.addEventListener(type, advance, { capture: true, passive: true });
            window.addEventListener('blur', advance);
        })();
    </script>
    <script>
        (function () {
            const script = document.createElement''')
p.write_text(s)
p=root/'verification/build_candidate.sh';p.write_text(p.read_text().replace('CANDIDATE102_BUILD_PASS','CANDIDATE103_BUILD_PASS'))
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
for key,file,anchor in [('web78-image','Demo.Web.Core/AnalysisInput.cs','public sealed class PointerClickSequence'),('web78-image','Demo.Web.Imaging/ThumbnailCell.xaml.cs','private void OnImagePointerDown')]:
    lines=(projects/file).read_text().splitlines()
    a[key]['refs'].append({'file':file,'line':next(i+1 for i,line in enumerate(lines) if anchor in line),'anchor':anchor})
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'102-candidate',b'103-r2-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration102','/tmp/integration103').replace('/tmp/site102','/tmp/site103').replace('/tmp/mms102.zip','/tmp/mms103.zip').replace('INTEGRATED102_PASS','INTEGRATED103_PASS').replace('HTTP102_INTEGRATED_PASS','HTTP103_INTEGRATED_PASS'))
for p in projects.rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms103.zip')),(integration,Path('/tmp/integration103.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH103_PASS',flush=True)
