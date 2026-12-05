from pathlib import Path
import sys,zipfile,json,hashlib
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def replace(s,old,new):
    assert s.count(old)==1,(old[:120],s.count(old))
    return s.replace(old,new)
def edit(rel,old,new):
    p=projects/rel;p.write_text(replace(p.read_text(),old,new))

# Chart: same ownership and coordinate-space rules as MapView.
rel='MmsWebLab/ChartPanelView.xaml.cs'
edit(rel,'using System;','using System;\nusing System.ComponentModel;\nusing IndependentDemo.Desktop;')
edit(rel,'        private bool _dragging;','''        private bool _dragging;
        private bool _toggle;
        private bool _loaded;
        private DistributionPlot _plot;''')
edit(rel,'nameof(HitCommand), typeof(ICommand), typeof(ChartPanelView), new PropertyMetadata(null));','nameof(HitCommand), typeof(ICommand), typeof(ChartPanelView), new PropertyMetadata(null, (source, args) => ((ChartPanelView)source).CancelInput()));')
edit(rel,'''            Unloaded += (sender, args) =>
            {
                _dragging = false;
                PlotSurface.ReleaseMouseCapture();
            };''','''            PlotSurface.LostMouseCapture += (sender, args) => CancelInput(false);
            PlotSurface.SizeChanged += (sender, args) => CancelInput();
            DataContextChanged += (sender, args) => AttachPlot();
            Loaded += (sender, args) =>
            {
                _loaded = true;
                AttachPlot();
            };
            Unloaded += (sender, args) =>
            {
                _loaded = false;
                CancelInput();
                AttachPlot();
            };''')
edit(rel,'''        private void Begin(object sender, MouseButtonEventArgs e)
        {
            _start = e.GetPosition(PlotSurface);
            _dragging = true;
            PlotSurface.CaptureMouse();
            e.Handled = true;
        }''','''        private void AttachPlot()
        {
            var next = _loaded ? (DataContext as GroupingLineChartViewModel)?.Plot : null;
            if (ReferenceEquals(_plot, next))
            {
                return;
            }

            CancelInput();
            if (_plot != null)
            {
                _plot.PropertyChanged -= OnPlotChanged;
            }
            _plot = next;
            if (_plot != null)
            {
                _plot.PropertyChanged += OnPlotChanged;
            }
        }

        private void OnPlotChanged(object sender, PropertyChangedEventArgs args)
        {
            if (string.IsNullOrEmpty(args.PropertyName) || args.PropertyName == nameof(DistributionPlot.Image))
            {
                CancelInput();
            }
        }

        private void CancelInput(bool releaseCapture = true)
        {
            bool captured = _dragging;
            _dragging = false;
            if (Region != null)
            {
                Region.Visibility = Visibility.Collapsed;
            }

            if (captured && releaseCapture)
            {
                PlotSurface.ReleaseMouseCapture();
            }
        }

        private Point ClampPoint(Point point) => new Point(
            Math.Max(0, Math.Min(PlotSurface.ActualWidth, point.X)),
            Math.Max(0, Math.Min(PlotSurface.ActualHeight, point.Y)));

        private void Begin(object sender, MouseButtonEventArgs e)
        {
            if (!_loaded || _plot == null || PlotSurface.ActualWidth <= 0 || PlotSurface.ActualHeight <= 0)
            {
                return;
            }

            CancelInput();
            _start = ClampPoint(e.GetPosition(PlotSurface));
            _toggle = Keyboard.Modifiers.HasFlag(ModifierKeys.Control);
            _dragging = PlotSurface.CaptureMouse();
            e.Handled = true;
        }''')
edit(rel,'            var p = e.GetPosition(PlotSurface);\n            Canvas.SetLeft','            var p = ClampPoint(e.GetPosition(PlotSurface));\n            Canvas.SetLeft')
edit(rel,'''            _dragging = false;
            PlotSurface.ReleaseMouseCapture();
            Region.Visibility = Visibility.Collapsed;
            if (HitCommand != null)
            {
                var p = e.GetPosition(PlotSurface);''','''            var p = ClampPoint(e.GetPosition(PlotSurface));
            CancelInput();
            e.Handled = true;
            if (HitCommand != null)
            {''')
edit(rel,'p.Y * yScale, Keyboard.Modifiers.HasFlag(ModifierKeys.Control))','p.Y * yScale, _toggle)')
# Add actual UI attachment isolation. Normal UI has no diagnostic host until
# explicitly enabled and called through the existing opt-in diagnostics.
rel='MmsWebLab/MainPage.xaml.cs'
edit(rel,'using System;','using System;\nusing System.Threading.Tasks;')
edit(rel,'        private bool _readySent;','        private bool _readySent;\n        private FrameworkElement _diagnosticView;')
edit(rel,'''        private void OnLabSizeChanged(object sender, SizeChangedEventArgs e)''','''        internal async Task ProbeAttachedViewAsync(FrameworkElement view)
        {
            if (_diagnosticView != null)
            {
                throw new InvalidOperationException("A diagnostic view is already attached.");
            }

            _diagnosticView = view;
            var loaded = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            RoutedEventHandler onLoaded = (sender, args) => loaded.TrySetResult(true);
            view.Loaded += onLoaded;
            var row = new RowDefinition { Height = GridLength.Auto };
            LabRoot.RowDefinitions.Add(row);
            try
            {
                Grid.SetRow(view, LabRoot.RowDefinitions.Count - 1);
                LabRoot.Children.Add(view);
                if (await Task.WhenAny(loaded.Task, Task.Delay(5000)) != loaded.Task)
                {
                    throw new TimeoutException("Diagnostic view did not load.");
                }

                // 실제 native template와 virtualizing container가 레이아웃에 참가하도록 한다.
                await Task.Delay(250);
            }
            finally
            {
                view.Loaded -= onLoaded;
                LabRoot.Children.Remove(view);
                LabRoot.RowDefinitions.Remove(row);
                _diagnosticView = null;
            }
        }

        private void OnLabSizeChanged(object sender, SizeChangedEventArgs e)''')
rel='MmsWebLab/App.xaml.cs'
edit(rel,'        public Task ShutdownAsync() =>','        internal Task ProbeAttachedViewAsync(FrameworkElement view) => _page.ProbeAttachedViewAsync(view);\n\n        public Task ShutdownAsync() =>')
rel='MmsWebLab/ReportLifetimeDiagnostics.cs'
edit(rel,'using IndependentDemo.Core;','using IndependentDemo.Core;\nusing System.Windows;\nusing System.Windows.Controls;')
edit(rel,'stage < 0 || stage > 3','stage < 0 || stage > 8')
edit(rel,'            ReportView view = null;','            FrameworkElement view = null;')
edit(rel,'''                if (stage == 3)
                {
                    view = new ReportView { DataContext = report };
                }

                await Task.Delay(1);''','''                if (stage == 3)
                {
                    view = new ReportView { DataContext = report };
                }
                else if (stage >= 4)
                {
                    if (Application.Current is not App app)
                    {
                        return false;
                    }

                    view = CreateAttachedProbe(stage, report);
                    Track("AttachedProbeView", view);
                    await app.ProbeAttachedViewAsync(view);
                }

                await Task.Delay(1);''')
edit(rel,'        public static string Snapshot()','''        private static FrameworkElement CreateAttachedProbe(int stage, ReportSession report)
        {
            switch (stage)
            {
                case 4:
                    var panel = new WrapPanel();
                    panel.Children.Add(CreateMapProbe(report, report.Map, 0, false));
                    panel.Children.Add(CreateMapProbe(report, report.MapB, 1, false));
                    panel.Children.Add(CreateMapProbe(report, report.DieMap, 0, true));
                    panel.Children.Add(CreateMapProbe(report, report.DieMapB, 1, true));
                    return panel;
                case 5:
                    return new ChartPanelView { DataContext = report.ChartModule, HitCommand = report.ChartModule.HitCommand };
                case 6:
                    return new DetailPanelView { DataContext = report.DetailModule };
                case 7:
                    return new ThumbnailPanelView { DataContext = report.ThumbnailModule };
                case 8:
                    return new ReportView { DataContext = report };
                default:
                    throw new ArgumentOutOfRangeException(nameof(stage));
            }
        }

        private static MapView CreateMapProbe(ReportSession report, WaferMapViewModel model, int lot, bool isDie)
        {
            return new MapView
            {
                Width = 250,
                Model = model,
                Lot = lot,
                IsDie = isDie,
                PointCommand = report.PointCommand,
                RegionCommand = report.RegionCommand,
                FocusCommand = report.FocusCommand,
                OriginalImageCommand = report.OriginalImageCommand
            };
        }

        public static string Snapshot()''')
# View model type namespace is taken from the actual source.
p=projects/rel;s=p.read_text()
s=s.replace('using System.Windows.Controls;','using System.Windows.Controls;\nusing IndependentDemo.Desktop;')
p.write_text(s)
# Align current code-readability contract in the diagnostics and MainPage without
# changing normal report behavior or adding externally visible navigation.
for rel in ['MmsWebLab/ReportLifetimeDiagnostics.cs','MmsWebLab/MainPage.xaml.cs']:
    p=projects/rel;s=p.read_text()
    if rel.endswith('MainPage.xaml.cs'):
        s=replace(s,'        private int _reportedHeight;','        #region Fields\n        private int _reportedHeight;')
        s=replace(s,'        public MainPage()','        #endregion\n        #region Constructors\n        public MainPage()')
        s=replace(s,'        internal void ReleaseWorkspace()','        #endregion\n        #region Methods\n        internal void ReleaseWorkspace()')
    else:
        s=replace(s,'        private sealed class Observation','        #region Fields\n        private sealed class Observation')
        s=replace(s,'        public static void Begin()','        #endregion\n        #region Methods\n        public static void Begin()')
    i=s.rfind('    }');s=s[:i]+'        #endregion\n'+s[i:];p.write_text(s)
p=projects/'MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('95-candidate','96-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE95_BUILD_PASS','CANDIDATE96_BUILD_PASS'))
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
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration95','/tmp/integration96').replace('/tmp/site95','/tmp/site96').replace('/tmp/mms95.zip','/tmp/mms96.zip').replace('INTEGRATED95_PASS','INTEGRATED96_PASS').replace('HTTP95_INTEGRATED_PASS','HTTP96_INTEGRATED_PASS'))
p=integration/'gesture.py';s=p.read_text()
needle="        mark('actual viewport change invalidates an in-flight drag and next boundary gesture works')"
s=replace(s,needle,needle+'''
        click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)
        click('전체 선택');wait(r'전체 640 / 선택 0 / 제외 0',True)
        chart=None
        for img in frame.locator('img').filter(visible=True).all():
            if img.evaluate('e=>e.naturalWidth===920&&e.naturalHeight===230'):
                chart=img.locator('xpath=../..')
                break
        assert chart is not None
        chart.scroll_into_view_if_needed()
        before=chart.bounding_box();assert before and before['width']>100,before
        page.mouse.move(before['x']+before['width']*.2,before['y']+before['height']*.2)
        page.mouse.down()
        try:
            page.mouse.move(before['x']+before['width']*.45,before['y']+before['height']*.6,steps=5)
            page.set_viewport_size({'width':1440,'height':1100})
            page.wait_for_timeout(250)
            after=chart.bounding_box();assert after and abs(after['width']-before['width'])>2,(before,after)
            page.mouse.move(after['x']+after['width']*.8,after['y']+after['height']*.8,steps=5)
        finally:
            page.mouse.up()
        wait(r'전체 640 / 선택 0 / 제외 0',True)
        def chart_drag(toggle=False):
            chart.scroll_into_view_if_needed()
            box=chart.bounding_box();assert box
            if toggle:page.keyboard.down('Control')
            try:
                page.mouse.move(box['x']+box['width']*.05,box['y']+box['height']*.05)
                page.mouse.down()
                if toggle:page.keyboard.up('Control')
                page.mouse.move(box['x']+box['width']*.95,box['y']+box['height']*.95,steps=8)
            finally:
                page.mouse.up()
                if toggle:page.keyboard.up('Control')
            page.wait_for_timeout(150)
        chart_drag()
        wait(r'전체 640 / 선택 [1-9][0-9]* / 제외 0',True)
        chart_drag(True)
        wait(r'전체 640 / 선택 0 / 제외 0',True)
        mark('actual chart resize cancels stale drag; Ctrl intent frozen from pointer-down')
''')
p.write_text(s)
for directory,out in [(root,Path('/tmp/mms96.zip')),(integration,Path('/tmp/integration96.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH96_PASS',flush=True)
