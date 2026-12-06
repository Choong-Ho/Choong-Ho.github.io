from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:150],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
def region(file,start,end,new):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(start)==1 and s.count(end)==1,(file,start,end)
 a=s.index(start);b=s.index(end,a)
 p.write_text(s[:a]+new+s[b:],encoding='utf-8')
if '--baseline' not in sys.argv:
 f='projects/MmsWebLab/DeferredReportSession.cs'
 edit(f,'using System.Threading;','using System.Runtime.ExceptionServices;\nusing System.Threading;')
 edit(f,'            _loading = LoadAsync(request);','            _ = ResourceCleanup.RunOnceAsync(ref _loading, () => LoadAsync(request));')
 region(f,'        private async Task LoadAsync(CancellationTokenSource request)','        public override Task CloseAsync()', '''        private async Task LoadAsync(CancellationTokenSource request)
        {
            ReportSession report = null;
            Exception failure = null;
            try
            {
                try
                {
                    // 선택 이벤트와 View 생성 호출 스택을 벗어난 뒤 준비한다.
                    await Task.Delay(1, request.Token);
                    LoadingStatus = "계측 데이터 및 인덱스 준비 중";
                    request.Token.ThrowIfCancellationRequested();
                    var state = await AnalysisState.CreateAsync(_count, _seed, request.Token);
                    await Task.Delay(1, request.Token);
                    LoadingStatus = "분석 모듈 준비 중";
                    request.Token.ThrowIfCancellationRequested();
                    report = _createReport(state);
                    request.Token.ThrowIfCancellationRequested();
                    await report.InitializeAsync(request.Token);
                    request.Token.ThrowIfCancellationRequested();
                    if (!IsDisposed && _active)
                    {
                        var ready = report;
                        report = null;
                        Report = ready;
                    }
                }
                catch (OperationCanceledException) when (request.IsCancellationRequested)
                {
                    // 취소된 준비 작업은 게시하지 않는다.
                }
                catch (Exception error)
                {
                    failure = error;
                }

                // 게시하지 못한 Report도 준비 요청의 소유 자원이다.
                if (report != null)
                {
                    try { await report.CloseAsync(); }
                    catch (Exception error)
                    {
                        failure = failure == null ? error : new AggregateException(failure, error);
                    }
                }

                if (failure != null)
                {
                    if (!IsDisposed && _closing == null)
                    {
                        _failed = true;
                        try { LoadingStatus = $"분석 준비 실패: {failure.Message}"; }
                        catch (Exception error) { failure = new AggregateException(failure, error); }
                    }

                    // 상태 알림에서 종료가 재진입할 수 있다.
                    if (IsDisposed || _closing != null)
                    {
                        ExceptionDispatchInfo.Capture(failure).Throw();
                    }
                    Console.Error.WriteLine(failure);
                }
            }
            finally
            {
                _pending = null;
                // 직접 Dispose 뒤의 늦은 CloseAsync도 drain 결과를 인수한다.
                if (!IsDisposed && _closing == null)
                {
                    _loading = null;
                }
                request.Dispose();
                StartIfNeeded();
            }
        }

''')
 edit(f,'''            var report = Report;
            ResourceCleanup.RunAll(''','''            var report = Report;
            if (!_closingViaAsync && _loading != null)
            {
                _ = ObserveCloseAsync(_loading);
            }
            ResourceCleanup.RunAll(''')
 edit(f,'private static async Task ObserveCloseAsync(Task close)','private async Task ObserveCloseAsync(Task close)')
 edit(f,'''            catch (Exception error)
            {
                Console.Error.WriteLine(error);
            }''','''            catch (Exception error)
            {
                if (!_closingViaAsync)
                {
                    Console.Error.WriteLine(error);
                }
            }''')
 f='projects/MmsWebLab/BrowserReportExportService.cs'
 edit(f,'using System.Globalization;','using System.Globalization;\nusing System.Runtime.ExceptionServices;')
 edit(f,'''            var task = ExportCoreAsync(state, request);
            _pendingTask = task.IsCompleted ? null : task;
            return task;''','''            return ResourceCleanup.RunOnceAsync(ref _pendingTask, () => ExportCoreAsync(state, request));''')
 edit(f,'''            string key = $"mms_{Guid.NewGuid():N}";
            try''','''            string key = $"mms_{Guid.NewGuid():N}";
            Exception failure = null;
            try''')
 edit(f,'''            finally
            {
                try
                {
                    OpenSilver.Interop.ExecuteJavaScriptVoid($"delete window.{key};");''','''            catch (Exception error)
            {
                failure = error;
            }
            finally
            {
                try
                {
                    OpenSilver.Interop.ExecuteJavaScriptVoid($"delete window.{key};");''')
 edit(f,'''                finally
                {
                    _pending = null;
                    _pendingTask = null;
                    request.Dispose();
                }
            }
        }''','''                catch (Exception error)
                {
                    failure = failure == null ? error : new AggregateException(failure, error);
                }
                finally
                {
                    _pending = null;
                    if (!_disposal.IsStarted)
                    {
                        _pendingTask = null;
                    }
                    request.Dispose();
                }
            }
            if (failure != null)
            {
                ExceptionDispatchInfo.Capture(failure).Throw();
            }
        }''')
 f='projects/MmsWebLab/ReportSession.cs'
 edit(f,'        private readonly ThumbnailProjectionState _projection = new ThumbnailProjectionState();\n','')
 region(f,'        private bool _showSelectedOnly = true;','        public int[] Resolutions','')
 edit(f,'new ThumbnailGroupViewModel(CurrentGUID, createOriginalImages(_store), _bus)','new ThumbnailGroupViewModel(CurrentGUID, _state, createOriginalImages(_store), _bus)')
 edit(f,'ThumbnailModule.InitializeGroups(_state.JobRows, _items);','ThumbnailModule.InitializeGroups(_items);')
 edit(f,'ThumbnailModule.ProjectionRequested += UpdateThumbnailProjection;','ThumbnailModule.ProjectionChanged += NotifyThumbnailProjection;')
 edit(f,'ThumbnailModule.ProjectionRequested -= UpdateThumbnailProjection;','ThumbnailModule.ProjectionChanged -= NotifyThumbnailProjection;')
 edit(f,'_projection.Invalidate();','ThumbnailModule.InvalidateProjection();')
 region(f,'        private void UpdateThumbnailProjection(AnalysisChanged message)','        private void ConfirmExclude()', '''        private void NotifyThumbnailProjection() => OnPropertyChanged(nameof(Status));

''')
 f='projects/MmsWebLab/ThumbnailGroupViewModel.cs'
 edit(f,'        private readonly IOriginalImageService _originalImages;','''        private readonly AnalysisState _state;
        private readonly ThumbnailProjectionState _projection = new ThumbnailProjectionState();
        private readonly IOriginalImageService _originalImages;''')
 edit(f,'        private bool _isListen;','''        private bool _showSelectedOnly = true;
        public bool ShowSelectedOnly
        {
            get => _showSelectedOnly;
            set
            {
                if (IsDisposed || _showSelectedOnly == value)
                {
                    return;
                }
                SetPropertyChanged(ref _showSelectedOnly, value);
                _projection.Invalidate();
                UpdateProjection(_projection.LastExternalSelection, _state.SelectionCount, new SelectionDelta());
            }
        }

        private bool _isListen;''')
 edit(f,'public event Action<AnalysisChanged> ProjectionRequested;','public event Action ProjectionChanged;')
 edit(f,'''public ThumbnailGroupViewModel(string parent, IOriginalImageService originalImages, IMessageBus bus) : base(parent, typeof(ThumbnailPanelView), "Thumbnail", bus)
        {
            _originalImages''','''public ThumbnailGroupViewModel(string parent, AnalysisState state, IOriginalImageService originalImages, IMessageBus bus)
            : base(parent, typeof(ThumbnailPanelView), "Thumbnail", bus)
        {
            _state = state ?? throw new ArgumentNullException(nameof(state));
            _originalImages''')
 edit(f,'public void InitializeGroups(IEnumerable<Measurement[]> jobs, MeasureDataProvider provider)','public void InitializeGroups(MeasureDataProvider provider)')
 edit(f,'foreach (var rows in jobs)','foreach (var rows in _state.JobRows)')
 edit(f,'        public void ApplyProjection(Func<Measurement, bool> include, IReadOnlySet<int> changedJobs = null, bool restoreDefault = false)','        private void ApplyProjection(Func<Measurement, bool> include, IReadOnlySet<int> changedJobs, bool restoreDefault)')
 edit(f,'''        protected override void OnReceived(AnalysisChanged message)
        {
            ProjectionRequested?.Invoke(message);
        }''','''        public void InvalidateProjection() => _projection.Invalidate();

        protected override void OnReceived(AnalysisChanged message) =>
            UpdateProjection(message.IsSelection, message.SelectionCount, message.Delta);

        private void UpdateProjection(bool externalSelection, int selectionCount, SelectionDelta delta)
        {
            if (IsDisposed)
            {
                return;
            }

            // 썸네일 그룹이 투영 정책과 적용 결과를 소유한다.
            var plan = _projection.Prepare(_state, ShowSelectedOnly, externalSelection, selectionCount, delta);
            if (plan == null)
            {
                return;
            }

            ApplyProjection(row => plan.Includes(_state, row), plan.ChangedJobs, plan.RestoreDefault);
            _projection.Commit(plan);
            ProjectionChanged?.Invoke();
        }''')
 edit(f,'ProjectionRequested = null;','ProjectionChanged = null;')
 edit('projects/MmsWebLab/ReportView.xaml','IsChecked="{Binding ShowSelectedOnly, Mode=TwoWay}"','IsChecked="{Binding ThumbnailModule.ShowSelectedOnly, Mode=TwoWay}"')
 edit('projects/MmsWebLab.Browser/wwwroot/index.html','110-r2-candidate','111-r1-candidate',3)
 edit('verification/build_candidate.sh','CANDIDATE110_BUILD_PASS','CANDIDATE111_BUILD_PASS')
if '--probe' in sys.argv:
 f='projects/MmsWebLab/ReportLifetimeDiagnostics.cs'
 edit(f,'        public static int RetainedRasterBytes()',Path(__file__).with_name('fault-probe.txt').read_text()+'\n        public static int RetainedRasterBytes()')
 f='projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
 edit(f,'        [JSExport]\n        public static int RetainedRasterBytes()', '''        [JSExport]
        public static Task<string> ProbeDeferredCloseFault(bool direct) =>
            ReportLifetimeDiagnostics.ProbeDeferredCloseFaultAsync(direct);

        [JSExport]
        public static int RetainedRasterBytes()''')
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
 if v.get('source')!='web':continue
 for ref in v['refs']:
  lines=(root/'projects'/ref['file']).read_text().splitlines()
  if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
  found=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  assert len(found)==1,ref
  ref['line']=found[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
if '--baseline' not in sys.argv:
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'110-r2-candidate',b'111-r1-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if '--baseline' not in sys.argv:
 for p in integration.glob('*.py'):
  s=p.read_text().replace('INTEGRATED110_PASS','INTEGRATED111_PASS')
  p.write_text(s)
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH111_PASS',flush=True)
