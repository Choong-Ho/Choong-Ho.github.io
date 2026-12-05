from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def replace(s,old,new):
    assert s.count(old)==1,(old[:160],s.count(old))
    return s.replace(old,new)
def edit(rel,old,new):
    p=projects/rel;p.write_text(replace(p.read_text(),old,new))

# A budget of retained field, encoded payload and estimated RGBA; do not
# pretend that this estimates the entire browser heap. Active readers pinned.
rel='Demo.Web.Foundation/RasterSurface.cs'
edit(rel,'        public BitmapSource Source => _source;','''        public BitmapSource Source => _source;

        public int PublishedEncodedBytes
        {
            get;
            private set;
        }''')
edit(rel,'''            SetPixels(_source ?? throw new ObjectDisposedException(nameof(RasterSurface)),''','''            PublishedEncodedBytes = SetPixels(_source ?? throw new ObjectDisposedException(nameof(RasterSurface)),''')
edit(rel,'        private static void SetPixels(BitmapImage image, int[] pixels, int width, int height)','        private static int SetPixels(BitmapImage image, int[] pixels, int width, int height)')
edit(rel,'            image.SetSource(encoded);','            image.SetSource(encoded);\n            return checked((int)encoded.Length);')
edit(rel,'            _pixels = null;\n            source?.SetSource','            _pixels = null;\n            PublishedEncodedBytes = 0;\n            source?.SetSource')
rel='Demo.Web.Visualization/WaferMapViewModel.cs'
edit(rel,'        private bool _selectionNeedsPublish;','        private bool _selectionNeedsPublish;\n        private bool _previewColorValid;')
edit(rel,'        public string Status =>','''        public long PreviewCacheBytes => !_isPreview ? 0 :
            (_field == null ? 0L : (long)_field.Size * _field.Size * sizeof(float)) +
            (_previewSurface == null ? 0L : (long)_previewSurface.PixelWidth * _previewSurface.PixelHeight * 4 +
                _previewSurface.PublishedEncodedBytes + _previewSurface.RetainedPixelBytes);

        private string _previewMessage = "보간 준비 / 계산 중";
        public string PreviewMessage
        {
            get => _previewMessage;
            private set => SetPropertyChanged(ref _previewMessage, value);
        }

        public void MarkPreviewFailed() => PreviewMessage = "보간 실패 · 페이지 이동 후 재시도";

        public string Status =>''')
edit(rel,'''            _fieldResolution = resolution;
            _cduPixels = null;
            FieldBuilds++;''','''            _fieldResolution = resolution;
            _cduPixels = null;
            _previewColorValid = false;
            FieldBuilds++;''')
edit(rel,'''            RenderBase();
        }

        public sealed class PreparedMap''','''            RenderBase();
            PreviewMessage = string.Empty;
        }

        public sealed class PreparedMap''')
edit(rel,'            if (_cduPixels != null && _colorMinimum','            if ((_cduPixels != null || (_isPreview && _previewColorValid)) && _colorMinimum')
edit(rel,'''                _previewSurface.Publish();
            }
            _colorMinimum''','''                _previewSurface.Publish();
                _previewSurface.DiscardPixels();
                _cduPixels = null;
                _previewColorValid = true;
            }
            _colorMinimum''')
edit(rel,'            _field = null;\n            _cduPixels = null;\n            Image = SelectionImage = null;','            _field = null;\n            _cduPixels = null;\n            _previewColorValid = false;\n            Image = SelectionImage = null;')

rel='MmsWebLab/PreviewMapCache.cs'
edit(rel,'        private readonly int _capacity;','        private readonly int _capacity;\n        private readonly long _idleByteBudget;')
edit(rel,'        public IEnumerable<WaferMapViewModel> Maps => _entries.Values.Select(entry => entry.Map);','''        public IEnumerable<WaferMapViewModel> Maps => _entries.Values.Select(entry => entry.Map);

        public IEnumerable<WaferMapViewModel> VisibleMaps =>
            _entries.Values.Where(entry => entry.Readers > 0).Select(entry => entry.Map);

        public int VisibleCount => _entries.Values.Count(entry => entry.Readers > 0);

        public int VisibleReady => _entries.Values.Count(entry => entry.Readers > 0 && entry.Pending == null && !entry.Failed);

        public int VisiblePending => _entries.Values.Count(entry => entry.Readers > 0 && entry.Pending != null);

        public int VisibleFailed => _entries.Values.Count(entry => entry.Readers > 0 && entry.Failed);

        public long IdleBytes => _entries.Values.Where(entry => entry.Readers == 0).Sum(entry => entry.Map.PreviewCacheBytes);

        public long VisibleBytes => VisibleMaps.Sum(map => map.PreviewCacheBytes);

        public long IdleByteBudget => _idleByteBudget;''')
edit(rel,'        public PreviewMapCache(int capacity)','        public PreviewMapCache(int capacity, long idleByteBudget = 384 * 1024)')
edit(rel,'            _capacity = capacity;','''            if (idleByteBudget < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(idleByteBudget));
            }
            _capacity = capacity;
            _idleByteBudget = idleByteBudget;''')
edit(rel,'''                entry.Failed = true;
            }''','''                entry.Failed = true;
                entry.Map.MarkPreviewFailed();
            }''')
edit(rel,'''                    if (!_disposed && !cancelled)
                    {
                        changed();
                    }''','''                    if (!_disposed && !cancelled)
                    {
                        Trim();
                        changed();
                    }''')
edit(rel,'''            var node = _recency.Last;
            while (_entries.Count > _capacity && node != null)''','''            // 용량은 활성 reader를 제외하고 강제한다. 화면이 넓어 활성 항목이
            // 목표 개수를 초과해도 살아 있는 View의 자원을 해제하지 않는다.
            long idleBytes = IdleBytes;
            var node = _recency.Last;
            while ((_entries.Count > _capacity || idleBytes > _idleByteBudget) && node != null)''')
edit(rel,'''                if (entry.Readers == 0)
                {
                    Remove(entry);
                }
                node = previous;''','''                if (entry.Readers == 0)
                {
                    idleBytes -= entry.Map.PreviewCacheBytes;
                    Remove(entry);
                }
                node = previous;''')

rel='MmsWebLab/LotVariablePreviewModel.cs'
edit(rel,'        public string PreviewStatus => $"검색 {Previews.Length:N0} / 생성 {_cache.Created:N0} / 캐시 {_cache.Count} / 보간 {_cache.Maps.Sum(map => map.FieldBuilds)} / 색상 {_cache.Maps.Sum(map => map.ColorBuilds)}";','''        public string PreviewStatus => $"검색 {Previews.Length:N0} / 생성 {_cache.Created:N0} / 캐시 {_cache.Count}" +
            $" / 보간 {_cache.Maps.Sum(map => map.FieldBuilds)} / 색상 {_cache.Maps.Sum(map => map.ColorBuilds)}" +
            $" / 표시 {_cache.VisibleCount} / 완료 {_cache.VisibleReady} / 계산 {_cache.VisiblePending} / 실패 {_cache.VisibleFailed}" +
            $" / 비가시 예상 {_cache.IdleBytes / 1024:N0}/{_cache.IdleByteBudget / 1024:N0} KiB" +
            $" / 표시 예상 {_cache.VisibleBytes / 1024:N0} KiB";

        // 첫 게시 결과가 있어야 분석 준비 완료라고 보고한다. 화면 크기만으로 판정하지 않는다.
        public string PreviewState => Previews.Length == 0 ? "empty" :
            _cache.VisibleReady > 0 ? "ready" :
            _cache.VisibleCount > 0 && _cache.VisiblePending == 0 && _cache.VisibleFailed > 0 ? "failed" : "pending";''')
p=projects/rel;s=p.read_text()
assert s.count('foreach (var map in _cache.Maps)')==2
s=s.replace('foreach (var map in _cache.Maps)','foreach (var map in _cache.VisibleMaps.ToArray())')
s=replace(s,'                OnPropertyChanged(nameof(PreviewStatus));','                OnPropertyChanged(nameof(PreviewStatus));\n                OnPropertyChanged(nameof(PreviewState));')
s=replace(s,'''            QueueStatusUpdate();
            return map;''','''            // 비가시 캐시에는 최신 옵션 적용을 지연한다. 재사용 시 값은 현재 설정과 일치한다.
            map.Options.Palette = Palette;
            map.Colorize(_minimum, _maximum);
            QueueStatusUpdate();
            return map;''')
p.write_text(s)
edit('MmsWebLab/PreviewWorkspaceView.xaml','Text="보간 준비 / 계산 중" HorizontalAlignment','Text="{Binding Source.PreviewMessage, Mode=OneWay}" HorizontalAlignment')
# MainPage owns the browser presentation bridge; the view model has no JS coupling.
rel='MmsWebLab/MainPage.xaml.cs'
edit(rel,'using System;','using System;\nusing System.ComponentModel;')
edit(rel,'        private bool _readySent;','        private bool _shellSent;\n        private string _lastPreviewState;\n        private AnalysisWorkspaceViewModel _workspace;')
edit(rel,'''        internal void ReleaseWorkspace()
        {
            ReportTabs.Workspace = null;
            DataContext = null;
        }''','''        internal void AttachWorkspace(AnalysisWorkspaceViewModel workspace)
        {
            _workspace = workspace ?? throw new ArgumentNullException(nameof(workspace));
            _workspace.PropertyChanged += OnWorkspaceChanged;
            _workspace.PreviewModel.PropertyChanged += OnPreviewChanged;
            DataContext = workspace;
        }

        internal void ReleaseWorkspace()
        {
            if (_workspace != null)
            {
                _workspace.PropertyChanged -= OnWorkspaceChanged;
                _workspace.PreviewModel.PropertyChanged -= OnPreviewChanged;
                _workspace = null;
            }
            ReportTabs.Workspace = null;
            DataContext = null;
        }

        private void OnWorkspaceChanged(object sender, PropertyChangedEventArgs args)
        {
            if (args.PropertyName == nameof(AnalysisWorkspaceViewModel.SelectedPageIndex))
            {
                SendPreviewState();
            }
        }

        private void OnPreviewChanged(object sender, PropertyChangedEventArgs args)
        {
            if (args.PropertyName == nameof(LotVariablePreviewModel.PreviewState))
            {
                SendPreviewState();
            }
        }

        private void SendPreviewState()
        {
            if (!_shellSent || _workspace == null)
            {
                return;
            }
            string state = _workspace.SelectedPageIndex == 0 ? _workspace.PreviewModel.PreviewState : "report";
            if (state == _lastPreviewState)
            {
                return;
            }
            _lastPreviewState = state;
            OpenSilver.Interop.ExecuteJavaScriptVoid("window.parent.postMessage({type:'mms-lab-preview-state',state:$0},location.origin)", state);
        }''')
edit(rel,'''            if (!_readySent)
            {
                _readySent = true;
                OpenSilver.Interop.ExecuteJavaScriptVoid("window.parent.postMessage({type:'mms-lab-ready'},location.origin)");
            }
            using var result = OpenSilver.Interop.ExecuteJavaScript("window.parent.postMessage({type:'mms-lab-size',height:$0},location.origin)", height);''','''            if (!_shellSent)
            {
                _shellSent = true;
                OpenSilver.Interop.ExecuteJavaScriptVoid("window.parent.postMessage({type:'mms-lab-shell-ready'},location.origin)");
            }
            SendPreviewState();
            using var result = OpenSilver.Interop.ExecuteJavaScript("window.parent.postMessage({type:'mms-lab-size',height:$0},location.origin)", height);''')
rel='MmsWebLab/App.xaml.cs'
edit(rel,'            page.DataContext = new AnalysisWorkspaceViewModel(() =>','            page.AttachWorkspace(new AnalysisWorkspaceViewModel(() =>')
edit(rel,'                state => CreateReport(parent, title, state)));','                state => CreateReport(parent, title, state))));')

# Independent UI-free tests of the production cache with deterministic resource cost.
p=root/'verification/CoreTests/PreviewMapProbe.cs';s=p.read_text()
s=replace(s,'        public int Disposals { get; private set; }','''        public int Disposals { get; private set; }
        public long PreviewCacheBytes { get; set; } = 100;
        public bool Failed { get; private set; }
        public void MarkPreviewFailed() => Failed = true;''')
p.write_text(s)
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
needle='        Console.WriteLine("CORE98_PREVIEW_DRAIN_PASS");'
s=replace(s,needle,needle+'''
        var budgetCache = new PreviewMapCache(12, 250);
        var maps = new List<WaferMapViewModel>();
        for (int i=0; i<4; i++)
        {
            string key = "budget-" + i;
            var done = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            var map = budgetCache.Acquire(key,()=>new WaferMapViewModel(),(m,t)=>Task.CompletedTask,
                ()=>done.TrySetResult(true));
            maps.Add(map);
            await done.Task.WaitAsync(TimeSpan.FromSeconds(5));
        }
        Assert(budgetCache.VisibleReady==4 && budgetCache.VisibleBytes==400 &&
            budgetCache.IdleBytes==0 && maps.All(m=>m.Disposals==0), "Pinned readers never evicted by idle budget");
        budgetCache.Release("budget-0");
        budgetCache.Release("budget-1");
        budgetCache.Release("budget-2");
        Assert(budgetCache.IdleBytes==200 && maps[0].Disposals==1 &&
            maps[1].Disposals==0 && maps[3].Disposals==0, "Idle LRU budget evicts only oldest unpinned map");
        var reused = budgetCache.Acquire("budget-1",()=>throw new InvalidOperationException("Expected reuse"),
            (m,t)=>Task.CompletedTask,()=>{});
        Assert(ReferenceEquals(reused,maps[1]) && budgetCache.VisibleReady==2, "Retained map reused");
        budgetCache.Release("budget-1");
        budgetCache.Release("budget-3");
        Assert(budgetCache.IdleBytes<=250 && maps[2].Disposals==1 && maps[3].Disposals==0,"Release returns within budget");
        await budgetCache.CloseAsync();
        Assert(maps.All(m=>m.Disposals==1) && budgetCache.Count==0,"Budget cache closes all resources");
        var failedCache = new PreviewMapCache(2);
        var failedDone = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var failedMap = failedCache.Acquire("fail",()=>new WaferMapViewModel(),
            (m,t)=>Task.FromException(new InvalidOperationException("Injected preview failure")),()=>failedDone.TrySetResult(true));
        await failedDone.Task.WaitAsync(TimeSpan.FromSeconds(5));
        Assert(failedMap.Failed && failedCache.VisibleFailed==1 && failedCache.VisibleReady==0 &&
            failedCache.VisiblePending==0,"Failed preview is not reported ready");
        failedCache.Release("fail");
        Assert(failedMap.Disposals==1 && failedCache.Count==0,"Failed result not retained");
        await failedCache.CloseAsync();
        Console.WriteLine("CORE100_PREVIEW_BUDGET_STATE_PASS");
''')
p.write_text(s)

# Clean up overly long actual command/callback declarations without changing binding names.
rel='MmsWebLab/ReportSession.cs'
edit(rel,'''        public ICommand PointCommand => _pointCommand ??= CreateCommand<(double X, double Y, bool Die, int Lot, bool Toggle)>(request => _maps.SelectMap(request.X, request.Y, request.Die, request.Lot, request.Toggle));''','''        public ICommand PointCommand => _pointCommand ??=
            CreateCommand<(double X, double Y, bool Die, int Lot, bool Toggle)>(
                request => _maps.SelectMap(request.X, request.Y, request.Die, request.Lot, request.Toggle));''')
edit(rel,'''        public ICommand RegionCommand => _regionCommand ??= CreateCommand<(double Left, double Top, double Right, double Bottom, bool Die, int Lot, bool Toggle)>(request => _maps.SelectRegion(request.Left, request.Top, request.Right, request.Bottom, request.Die, request.Lot, request.Toggle));''','''        public ICommand RegionCommand => _regionCommand ??=
            CreateCommand<(double Left, double Top, double Right, double Bottom, bool Die, int Lot, bool Toggle)>(
                request => _maps.SelectRegion(request.Left, request.Top, request.Right, request.Bottom,
                    request.Die, request.Lot, request.Toggle));''')
edit(rel,'''        public ReportSession(string parent, string title, AnalysisState state, Func<ThumbnailImageStore, IOriginalImageService> createOriginalImages, IDialogService dialog, IReportExportService export) : base(parent, typeof(ReportView), title, false)''','''        public ReportSession(string parent, string title, AnalysisState state,
            Func<ThumbnailImageStore, IOriginalImageService> createOriginalImages,
            IDialogService dialog, IReportExportService export)
            : base(parent, typeof(ReportView), title, false)''')

p=projects/'MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('99-candidate','100-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE99_BUILD_PASS','CANDIDATE100_BUILD_PASS'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
s=data['mms/assets/portfolio.js'].decode()
s=replace(s,'''    if (data?.type === 'mms-lab-ready') {
      frame.dataset.ready = 'true';
      byId('wasm-state').textContent = '실행 중 · 분석 준비 완료';
    } else if''','''    if (data?.type === 'mms-lab-shell-ready') {
      frame.dataset.ready = 'true';
      byId('wasm-state').textContent = '실행 중 · 미리보기 계산 중';
    } else if (data?.type === 'mms-lab-preview-state') {
      const labels = {pending:'실행 중 · 미리보기 계산 중', ready:'실행 중 · 분석 준비 완료',
        empty:'실행 중 · 검색 결과 없음', failed:'실행 중 · 미리보기 계산 실패',
        report:'실행 중 · Report 페이지'};
      if (Object.hasOwn(labels,data.state)) {
        frame.dataset.ready = 'true';
        frame.dataset.previewState = data.state;
        byId('wasm-state').textContent = labels[data.state];
      }
    } else if''')
data['mms/assets/portfolio.js']=s.encode()
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(projects/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
for key,file,anchor in [('web78-preview','MmsWebLab/PreviewMapCache.cs','public long IdleBytes'),('web78-preview','MmsWebLab/MainPage.xaml.cs','private void SendPreviewState()'),('web78-preview','Demo.Web.Visualization/WaferMapViewModel.cs','public long PreviewCacheBytes')]:
    lines=(projects/file).read_text().splitlines()
    a[key]['refs'].append({'file':file,'line':next(i+1 for i,line in enumerate(lines) if anchor in line),'anchor':anchor})
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'99-candidate',b'100-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration99','/tmp/integration100').replace('/tmp/site99','/tmp/site100').replace('/tmp/mms99.zip','/tmp/mms100.zip').replace('INTEGRATED99_PASS','INTEGRATED100_PASS').replace('HTTP99_INTEGRATED_PASS','HTTP100_INTEGRATED_PASS'))
# XAML parser independently detects malformed XML before the real compiler.
for p in projects.rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms100.zip')),(integration,Path('/tmp/integration100.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH100_PASS',flush=True)
