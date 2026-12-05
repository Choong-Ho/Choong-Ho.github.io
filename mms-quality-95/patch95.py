from pathlib import Path
import sys,zipfile,json,hashlib
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def replace(s,old,new):
    assert s.count(old)==1,(old[:160],s.count(old))
    return s.replace(old,new)
def edit(rel,old,new):
    p=projects/rel
    p.write_text(replace(p.read_text(),old,new))

# A pointer transaction belongs to the current model and coordinate space only.
rel='Demo.Web.Visualization/MapView.xaml.cs'
edit(rel,'''            Viewport.LostMouseCapture += (sender, args) =>
            {
                _dragging = false;
                DragBox.Visibility = Visibility.Collapsed;
            };''','''            Viewport.LostMouseCapture += (sender, args) => CancelInput(false);''')
edit(rel,'''                _loaded = false;
                _dragging = false;
                DragBox.Visibility = Visibility.Collapsed;
                Viewport.ReleaseMouseCapture();
                Attach();''','''                _loaded = false;
                CancelInput();
                Attach();''')
edit(rel,'''            double ratio = next / _size;''','''            CancelInput();
            double ratio = next / _size;''')
edit(rel,'''            if (_attached != null)
            {
                _attached.PropertyChanged -= Refresh;
            }''','''            CancelInput();
            if (_attached != null)
            {
                _attached.PropertyChanged -= Refresh;
            }''')
edit(rel,'''            if (e == null || e.PropertyName == nameof(WaferMapViewModel.Samples))
            {
                RenderLabels();''','''            if (e == null || e.PropertyName == nameof(WaferMapViewModel.Samples))
            {
                CancelInput();
                RenderLabels();''')
edit(rel,'''        private void BeginInput(object sender, MouseButtonEventArgs e)
        {
            _start = _last = ClampPoint(e.GetPosition(Viewport));''','''        private void CancelInput(bool releaseCapture = true)
        {
            bool captured = _dragging;
            _dragging = false;
            if (DragBox != null)
            {
                DragBox.Visibility = Visibility.Collapsed;
            }

            if (captured && releaseCapture)
            {
                Viewport.ReleaseMouseCapture();
            }
        }

        private void BeginInput(object sender, MouseButtonEventArgs e)
        {
            if (!_loaded || _attached == null)
            {
                return;
            }

            CancelInput();
            _start = _last = ClampPoint(e.GetPosition(Viewport));''')
edit(rel,'''            _dragging = false;
            Viewport.ReleaseMouseCapture();
            DragBox.Visibility = Visibility.Collapsed;
            if (_dragPan)
            {
                QueueLabels();
                return;
            }

            var point = ClampPoint(e.GetPosition(Viewport));''','''            // 좌표를 캡처가 해제되기 전에 확보한다. 마지막 move 없이 up이 전달되는 경우도 반영한다.
            var end = e.GetPosition(Viewport);
            CancelInput();
            e.Handled = true;
            if (_dragPan)
            {
                Translation.X += end.X - _last.X;
                Translation.Y += end.Y - _last.Y;
                ClampPan();
                QueueLabels();
                return;
            }

            var point = ClampPoint(end);''')
edit(rel,'''        public void Reset()
        {
            Scale.ScaleX''','''        public void Reset()
        {
            CancelInput();
            Scale.ScaleX''')
edit(rel,'''        private void Zoom(double multiplier, Point center, bool centerRegion = false)
        {
            var camera''','''        private void Zoom(double multiplier, Point center, bool centerRegion = false)
        {
            CancelInput();
            var camera''')
# Ownership: one exceptional child must not prevent later children from being disposed.
rel='Demo.Web.Foundation/DisposableCollection.cs'
edit(rel,'using System.Collections.ObjectModel;','using System.Collections.ObjectModel;\nusing System.Collections.Generic;')
edit(rel,'        private bool _disposed;','        private bool _disposed;\n        private bool _clearing;')
edit(rel,'''                throw new ObjectDisposedException(GetType().Name);
            }
        }''','''                throw new ObjectDisposedException(GetType().Name);
            }
            if (_clearing)
            {
                throw new InvalidOperationException("Cannot change ownership while releasing children.");
            }
        }''')
edit(rel,'''        protected override void ClearItems()
        {
            Check();
            CheckReentrancy();
            for (int i = 0; i < Count; i++)
            {
                this[i].Dispose();
            }

            base.ClearItems();
        }''','''        protected override void ClearItems()
        {
            Check();
            ClearOwned();
        }

        private void ClearOwned()
        {
            CheckReentrancy();
            List<Exception> errors = null;
            _clearing = true;
            try
            {
                for (int i = 0; i < Count; i++)
                {
                    try
                    {
                        this[i].Dispose();
                    }
                    catch (Exception error)
                    {
                        (errors ??= new List<Exception>()).Add(error);
                    }
                }

                // 이벤트 처리기가 실패하더라도 모든 하위 자원의 해제를 이미 시도했다.
                try
                {
                    base.ClearItems();
                }
                catch (Exception error)
                {
                    (errors ??= new List<Exception>()).Add(error);
                }
            }
            finally
            {
                _clearing = false;
            }

            if (errors != null)
            {
                throw new AggregateException("Failed to release owned children.", errors);
            }
        }''')
edit(rel,'''            if (_disposed)
            {
                return;
            }

            Clear();
            _disposed = true;''','''            if (_disposed || _clearing)
            {
                return;
            }

            _disposed = true;
            ClearOwned();''')
# Actual workspace shared factory. The optional memory diagnostic uses exactly
# this same factory, but never publishes a diagnostic report to the user's tabs.
rel='MmsWebLab/App.xaml.cs'
edit(rel,'''            }, (parent, title, count, seed) => new DeferredReportSession(parent, title, count, seed, state => new ReportSession(parent, title, state,
                store => new OriginalImageService(store), new CommonDialogService(), new BrowserReportExportService())));''','''            }, (parent, title, count, seed) => new DeferredReportSession(parent, title, count, seed,
                state => CreateReport(parent, title, state)));''')
edit(rel,'''        public Task ShutdownAsync() => _shutdown ??= ShutdownCoreAsync();''','''        internal static ReportSession CreateReport(string parent, string title, IndependentDemo.Core.AnalysisState state) =>
            new ReportSession(parent, title, state, store => new OriginalImageService(store),
                new CommonDialogService(), new BrowserReportExportService());

        public Task ShutdownAsync() => _shutdown ??= ShutdownCoreAsync();''')
rel='MmsWebLab/ReportLifetimeDiagnostics.cs'
edit(rel,'using System.Text;','using System.Text;\nusing System.Threading;\nusing System.Threading.Tasks;\nusing IndependentDemo.Core;')
edit(rel,'        private static bool _enabled;','        private static bool _enabled;\n        private static bool _probeRunning;')
edit(rel,'''        public static string Snapshot()
        {
            var text''','''        // 진단은 사용자 탭에 게시하지 않는다. 데이터/VM/계산/미부착 View 비용을 분리한다.
        // 실제 표시된 View와는 별도의 시험이며, 정상 실행에는 호출되지 않는다.
        public static async Task<bool> ProbeAsync(int stage, int count)
        {
            if (!_enabled || _probeRunning || stage < 0 || stage > 3 ||
                (count != 640 && count != 100000))
            {
                return false;
            }

            _probeRunning = true;
            ReportSession report = null;
            ReportView view = null;
            try
            {
                var state = await AnalysisState.CreateAsync(count, 95, CancellationToken.None);
                Track("ProbeState", state);
                if (stage == 0)
                {
                    return true;
                }

                report = App.CreateReport("diagnostic", "diagnostic", state);
                if (stage >= 2)
                {
                    await report.InitializeAsync(CancellationToken.None);
                }
                if (stage == 3)
                {
                    view = new ReportView { DataContext = report };
                }

                await Task.Delay(1);
                return true;
            }
            finally
            {
                try
                {
                    if (view != null)
                    {
                        view.DataContext = null;
                    }
                }
                finally
                {
                    try
                    {
                        if (report != null)
                        {
                            await report.CloseAsync();
                        }
                    }
                    finally
                    {
                        _probeRunning = false;
                    }
                }
            }
        }

        public static string Snapshot()
        {
            _providers.RemoveAll(reference => !reference.TryGetTarget(out _));
            var text''')
rel='MmsWebLab.Browser/RuntimeDiagnostics.cs'
edit(rel,'''        [JSExport]
        public static void BeginLifetimeObservation()''','''        [JSExport]
        public static Task<bool> ProbeReportPhase(int stage, int count) =>
            ReportLifetimeDiagnostics.ProbeAsync(stage, count);

        [JSExport]
        public static void BeginLifetimeObservation()''')
# Clear fields/properties/method organization in the central tab ownership API.
rel='Demo.Web.Core/TabWorkspace.cs'
edit(rel,'''        private readonly Dictionary<string, TabEntry<T>> _index''','''        #region Fields
        private readonly Dictionary<string, TabEntry<T>> _index''')
edit(rel,'''        public TabWorkspace(Action verifyAccess, int maxOpen = 12)''','''        #endregion
        #region Constructors
        public TabWorkspace(Action verifyAccess, int maxOpen = 12)''')
edit(rel,'''        public ReadOnlyObservableCollection<TabEntry<T>> Items''','''        #endregion
        #region Properties
        public ReadOnlyObservableCollection<TabEntry<T>> Items''')
edit(rel,'''        #region Events
        // View 호스트''','''        #endregion
        #region Events
        // View 호스트''')
edit(rel,'''        // 단순 추가는 선택이나 분석 데이터 생성을 유발하지 않는다.''','''        #region Methods
        // 단순 추가는 선택이나 분석 데이터 생성을 유발하지 않는다.''')
p=projects/rel;s=p.read_text();i=s.rfind('    }');p.write_text(s[:i]+'        #endregion\n'+s[i:])
# Exercise failures in the actual common collection source without UI dependencies.
p=root/'verification/CoreTests/CoreTests.csproj';s=p.read_text()
s=replace(s,'    <Compile Include="../../projects/Demo.Web.Imaging/ImagePayload.cs" Link="ImagePayload.cs" />','    <Compile Include="../../projects/Demo.Web.Foundation/DisposableCollection.cs" Link="DisposableCollection.cs" />\n    <Compile Include="../../projects/Demo.Web.Imaging/ImagePayload.cs" Link="ImagePayload.cs" />')
p.write_text(s)
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
needle='        Console.WriteLine("CORE79R2_TAB_RELEASE_PASS");'
s=replace(s,needle,needle+'''
        var children = new IndependentDemo.Foundation.DisposableCollection<DisposeProbe>();
        var bad = new DisposeProbe(true);
        var good = new DisposeProbe(false);
        var badAgain = new DisposeProbe(true);
        children.Add(bad);
        children.Add(good);
        children.Add(badAgain);
        bool aggregated = false;
        try
        {
            children.Dispose();
        }
        catch (AggregateException error)
        {
            aggregated = error.InnerExceptions.Count == 2;
        }
        Assert(aggregated && children.Count == 0 && bad.Calls == 1 && good.Calls == 1 && badAgain.Calls == 1,
            "Faulted child never prevents other owned child cleanup");
        children.Dispose();
        Assert(good.Calls == 1, "Repeat disposal is idempotent");
        bool addRejected = false;
        try { children.Add(new DisposeProbe(false)); }
        catch (ObjectDisposedException) { addRejected = true; }
        Assert(addRejected, "Closed collection refuses new ownership");
        var reusable = new IndependentDemo.Foundation.DisposableCollection<DisposeProbe>();
        var reentrant = new DisposeProbe(false, () => reusable.Add(new DisposeProbe(false)));
        var tail = new DisposeProbe(false);
        reusable.Add(reentrant);
        reusable.Add(tail);
        try { reusable.Clear(); }
        catch (AggregateException) { }
        Assert(reusable.Count == 0 && tail.Calls == 1 && reentrant.Calls == 1, "Clear rejects reentrant ownership and releases remaining children");
        var nextChild = new DisposeProbe(false);
        reusable.Add(nextChild);
        reusable.Dispose();
        Assert(nextChild.Calls == 1, "Explicit Clear permits later ownership");
        Console.WriteLine("CORE95_OWNED_COLLECTION_PASS");
''')
s=replace(s,'    private sealed class ProbeSession : ITabSession','''    private sealed class DisposeProbe : IDisposable
    {
        private readonly bool _fail;
        private readonly Action _action;
        public int Calls { get; private set; }
        public DisposeProbe(bool fail, Action action = null) { _fail = fail; _action = action; }
        public void Dispose()
        {
            Calls++;
            _action?.Invoke();
            if (_fail) throw new InvalidOperationException("Injected child failure");
        }
    }
    private sealed class ProbeSession : ITabSession''')
p.write_text(s)
p=projects/'MmsWebLab.Browser/wwwroot/index.html'
p.write_text(p.read_text().replace('94r1-candidate','95-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE94_BUILD_PASS','CANDIDATE95_BUILD_PASS'))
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
# All existing exact runtime tests remain unchanged in scope.
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration94','/tmp/integration95').replace('/tmp/site94','/tmp/site95').replace('/tmp/mms94.zip','/tmp/mms95.zip').replace('INTEGRATED94_PASS','INTEGRATED95_PASS').replace('HTTP94_INTEGRATED_PASS','HTTP95_INTEGRATED_PASS'))
# New real pointer boundary and viewport-change scenario. Use the same exact
# native map locator from the 94r1 verified physical gesture test.
p=integration/'gesture.py';s=p.read_text()
needle="        mark('actual off-center region zoom, temporary Shift pan, independent native pan and selection')"
s=replace(s,needle,needle+'''
        # Clear the prior selected region before testing invalidated gestures.
        # Clicking a currently selected row count is not a reliable toggle of the entire scope.
        click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)
        click('전체 선택');wait(r'전체 640 / 선택 0 / 제외 0',True)
        view.scroll_into_view_if_needed()
        before=view.bounding_box();assert before
        page.mouse.move(before['x']+before['width']*.35,before['y']+before['height']*.35)
        page.mouse.down()
        try:
            page.mouse.move(before['x']+before['width']*.55,before['y']+before['height']*.55,steps=5)
            page.set_viewport_size({'width':1050,'height':1050})
            page.wait_for_timeout(250)
            after=view.bounding_box();assert after
            assert abs(after['width']-before['width'])>2,(before,after)
            page.mouse.move(after['x']+after['width']*.7,after['y']+after['height']*.7,steps=4)
        finally:
            page.mouse.up()
        wait(r'전체 640 / 선택 0 / 제외 0',True)
        page.wait_for_timeout(250)
        assert loc(r'전체 640 / 선택 0 / 제외 0',True).count()==1
        # A new gesture after invalidation still works; pointer end outside the left edge
        # may be delivered by native capture and must never select another scope.
        drag(.55,.75,-.08,.25)
        wait(r'전체 640 / 선택 [1-9][0-9]* / 제외 0',True)
        mark('actual viewport change invalidates an in-flight drag and next boundary gesture works')
''')
p.write_text(s)
for directory,out in [(root,Path('/tmp/mms95.zip')),(integration,Path('/tmp/integration95.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH95_PASS',flush=True)
