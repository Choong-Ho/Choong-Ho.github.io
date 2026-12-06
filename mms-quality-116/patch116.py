from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
baseline='--baseline' in sys.argv
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:140],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
def region(file,start,end,new):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(start)==1 and s.count(end)==1,(file,start,end)
 a=s.index(start);b=s.index(end,a);p.write_text(s[:a]+new+s[b:],encoding='utf-8')
if not baseline:
 f='projects/Demo.Web.Core/AnalysisState.cs'
 edit(f,'        private void NotifyChange(SelectionDelta delta)','''        // 직접 표시 정책을 변경할 때에도 통지 도중 들어온 상태 변경은
        // 현재 표시 집합을 완성한 뒤 동일한 FIFO 트랜잭션에서 처리한다.
        public void ExecutePresentation(Action presentation)
        {
            ExecuteChange(() =>
            {
                _publishingChange = true;
                try
                {
                    presentation();
                }
                finally
                {
                    _publishingChange = false;
                }
            });
        }

        private void NotifyChange(SelectionDelta delta)''')
 f='projects/MmsWebLab/ReportMessageBus.cs'
 (root/f).write_text(Path(__file__).with_name('ReportMessageBus.cs').read_text(),encoding='utf-8')
 edit('projects/MmsWebLab/MmsWebLab.csproj','    <Compile Include="ReportSelectionRouter.cs" />','    <Compile Include="ReportMessageBus.cs" />\n    <Compile Include="ReportSelectionRouter.cs" />')
 for name in ['AnalysisPanelViewModel','AnalysisItemViewModel','MeasureWaferMapViewModel','MeasureDieMapViewModel','GroupingLineChartViewModel','DetailedMeasureViewModel','ThumbnailGroupViewModel','ScopedSelectionLink','ReportSession']:
  f='projects/MmsWebLab/'+name+'.cs'
  s=(root/f).read_text(encoding='utf-8-sig')
  assert 'IMessageBus' in s,name
  s=s.replace('IMessageBus','ReportMessageBus')
  if 'ReactiveUI' in s:s=s.replace('using ReactiveUI;\n','')
  if 'System.Reactive.Linq' in s:s=s.replace('using System.Reactive.Linq;\n','')
  (root/f).write_text(s,encoding='utf-8')
 f='projects/MmsWebLab/ReportSession.cs'
 edit(f,'_bus = new MessageBus();','_bus = new ReportMessageBus();')
 edit(f,'_bus.Listen<SelectionRequest>().Subscribe(OnSelectionRequest)','_bus.Subscribe<SelectionRequest>(OnSelectionRequest)')
 f='projects/MmsWebLab/ScopedSelectionLink.cs'
 edit(f,'''            _subscription = _bus.Listen<AnalysisChanged>().Where(x => x.ParentGUID == _parent && x.CurrentGUID != _current).Subscribe(message =>
            {
                Received?.Invoke(message);
                Changed?.Invoke();
            });''','''            _subscription = _bus.Subscribe<AnalysisChanged>(message =>
            {
                if (_disposed || message.ParentGUID != _parent || message.CurrentGUID == _current)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => Receive(message),
                    () => ResourceCleanup.RunNotifications(Changed));
            });''')
 edit(f,'        public void Select(int[] ids, bool toggle, int? jobId = null)','''        private void Receive(AnalysisChanged message)
        {
            List<Exception> errors = null;
            foreach (var handler in Delegate.EnumerateInvocationList(Received))
            {
                try
                {
                    handler(message);
                }
                catch (Exception error)
                {
                    (errors ??= new List<Exception>()).Add(error);
                }
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        private void SendSelection(SelectionRequest request)
        {
            var bus = _bus;
            ResourceCleanup.RunAll(
                () => bus.SendMessage(request),
                () => ResourceCleanup.RunNotifications(Changed));
        }

        public void Select(int[] ids, bool toggle, int? jobId = null)''')
 edit(f,'using System;\n','using System;\nusing System.Collections.Generic;\n')
 for args in ['_parent, _current, ids, toggle, jobId','_parent, _current, order, first, last, toggle','_parent, _current, Array.Empty<int>(), false, entireReport: true']:
  edit(f,'            _bus.SendMessage(new SelectionRequest('+args+'));\n            Changed?.Invoke();','            SendSelection(new SelectionRequest('+args+'));')
 edit(f,'''            _subscription.Dispose();
            _subscription = null;
            _bus = null;
            Changed = null;
            Received = null;''','''            var subscription = _subscription;
            _subscription = null;
            _bus = null;
            Changed = null;
            Received = null;
            subscription.Dispose();''')
 f='projects/MmsWebLab/ThumbnailGroupViewModel.cs'
 edit(f,'''                if (IsDisposed || _showSelectedOnly == value)
                {
                    return;
                }
                SetPropertyChanged(ref _showSelectedOnly, value);
                _projection.Invalidate();
                UpdateProjection(_projection.LastExternalSelection, _state.SelectionCount, new SelectionDelta());''','''                _state.ExecutePresentation(() => ChangeShowSelectedOnly(value));''')
 edit(f,'''            Subscriptions.Add(bus.Listen<OriginalImageRequest>()
                .Where(message => message.ParentGUID == ParentGUID)
                .Subscribe(OnOriginalImageRequested));''','''            Subscriptions.Add(bus.Subscribe<OriginalImageRequest>(message =>
            {
                if (!IsDisposed && message.ParentGUID == ParentGUID)
                {
                    OnOriginalImageRequested(message);
                }
            }));''')
 edit(f,'        // Job 모델과 순서는 초기화 시 확정한다.','''        private void ChangeShowSelectedOnly(bool value)
        {
            if (IsDisposed || _showSelectedOnly == value)
            {
                return;
            }

            _showSelectedOnly = value;
            _projection.Invalidate();
            ResourceCleanup.RunAll(
                () => UpdateProjection(_projection.LastExternalSelection, _state.SelectionCount, new SelectionDelta()),
                () => OnPropertyChanged(nameof(ShowSelectedOnly)));
        }

        // Job 모델과 순서는 초기화 시 확정한다.''')
 region(f,'            IsListen = true;','        private void OnGroupSelection(','''            List<Exception> errors = null;
            try
            {
                try { IsListen = true; }
                catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }

                for (int i = 0; i < _ordered.Count && !IsDisposed; i++)
                {
                    var group = _ordered[i];
                    if (changedJobs != null && !changedJobs.Contains(group.JobID))
                    {
                        continue;
                    }

                    try
                    {
                        if (restoreDefault)
                        {
                            group.RestoreDefault();
                        }
                        else
                        {
                            group.ApplyProjection(include);
                        }
                    }
                    catch (Exception error)
                    {
                        (errors ??= new List<Exception>()).Add(error);
                    }
                }

                // 모델 갱신과 표시 컬렉션 정합을 구분한다. 이벤트에서 오류가
                // 발생하더라도 이미 수행된 Insert/Remove를 다시 수행하지 않는다.
                int index = 0;
                int count = 0;
                for (int i = 0; i < _ordered.Count && !IsDisposed; i++)
                {
                    var group = _ordered[i];
                    count += group.Count;
                    if (group.Count == 0)
                    {
                        if (index < _visible.Count && ReferenceEquals(_visible[index], group))
                        {
                            try { _visible.RemoveAt(index); }
                            catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
                        }
                        continue;
                    }

                    if (index >= _visible.Count || !ReferenceEquals(_visible[index], group))
                    {
                        try { _visible.Insert(index, group); }
                        catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
                    }

                    if (index >= _visible.Count || !ReferenceEquals(_visible[index], group))
                    {
                        // 실제 mutation이 실패한 경우 추가 편집으로 순서를 깨지 않는다.
                        (errors ??= new List<Exception>()).Add(new InvalidOperationException("Thumbnail collection update did not complete."));
                        break;
                    }

                    index++;
                }

                if (!IsDisposed)
                {
                    VisibleCount = _ordered.Sum(group => group.Count);
                    while (_visible.Count > index)
                    {
                        int before = _visible.Count;
                        try { _visible.RemoveAt(before - 1); }
                        catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
                        if (_visible.Count == before || IsDisposed)
                        {
                            break;
                        }
                    }
                }
            }
            finally
            {
                try { IsListen = false; }
                catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
            }

            ResourceCleanup.RethrowFailures(errors);
        }

''')
 # If membership mutation fails before insertion, skip trailing removals rather than remove valid groups.
 edit(f,'                int count = 0;\n                for (int i = 0; i < _ordered.Count && !IsDisposed; i++)','                bool membershipFailed = false;\n                for (int i = 0; i < _ordered.Count && !IsDisposed; i++)')
 edit(f,'                    count += group.Count;\n','')
 edit(f,'                        (errors ??= new List<Exception>()).Add(new InvalidOperationException("Thumbnail collection update did not complete."));','                        membershipFailed = true;\n                        (errors ??= new List<Exception>()).Add(new InvalidOperationException("Thumbnail collection update did not complete."));')
 edit(f,'                    while (_visible.Count > index)','                    while (!membershipFailed && _visible.Count > index)')
 edit(f,'''            ApplyProjection(row => plan.Includes(_state, row), plan.ChangedJobs, plan.RestoreDefault);
            _projection.Commit(plan);
            ProjectionChanged?.Invoke();''','''            ResourceCleanup.RunAll(
                () =>
                {
                    ApplyProjection(row => plan.Includes(_state, row), plan.ChangedJobs, plan.RestoreDefault);
                    if (!IsDisposed)
                    {
                        _projection.Commit(plan);
                    }
                },
                () => ResourceCleanup.RunNotifications(ProjectionChanged));''')
 edit(f,'''            _visible.Clear();
            _all.Clear();
            _ordered.Clear();
            VisibleCount = 0;
            ProjectionChanged = null;
            ClearRequested = null;''','''            _all.Clear();
            _ordered.Clear();
            VisibleCount = 0;
            ProjectionChanged = null;
            ClearRequested = null;
            _visible.Clear();''')
 f='projects/Demo.Web.Imaging/ThumbnailViewModel.cs'
 edit(f,'''                if (_focusId.HasValue && _provider.TryGet(_focusId.Value, out var previous))
                {
                    previous.IsKeyboardTarget = false;
                }

                _focusId = value;
                if (value.HasValue && _provider.TryGet(value.Value, out var current))
                {
                    current.IsKeyboardTarget = true;
                }

                OnPropertyChanged(nameof(FocusTarget));''','''                int? previous = _focusId;
                _focusId = value;
                ResourceCleanup.RunAll(
                    () => SetKeyboardTarget(previous, false),
                    () => SetKeyboardTarget(_focusId, true),
                    () => OnPropertyChanged(nameof(FocusTarget)));''')
 region(f,'            _rows = rows;','        public bool ContainsId(','''            // 새 목록과 통계의 모든 값을 먼저 확정하고 나서 통지한다.
            var items = new MeasureDataList(rows, _provider);
            int? previous = _focusId;
            _rows = rows;
            if (_focusId.HasValue && !ContainsId(_focusId.Value))
            {
                _focusId = null;
            }

            if (AnchorId.HasValue && !ContainsId(AnchorId.Value))
            {
                AnchorId = null;
            }

            _measureDataInfos = items;
            Average = statistics.Average;
            Max = statistics.Max;
            Min = statistics.Min;
            ThreeSigma = statistics.ThreeSigma;
            ResourceCleanup.RunAll(
                () =>
                {
                    if (previous != _focusId)
                    {
                        ResourceCleanup.RunAll(
                            () => SetKeyboardTarget(previous, false),
                            () => OnPropertyChanged(nameof(FocusTarget)));
                    }
                },
                () => OnPropertyChanged(nameof(MeasureDataInfos)),
                () => OnPropertyChanged(nameof(Count)),
                () => OnPropertyChanged(nameof(Average)),
                () => OnPropertyChanged(nameof(Max)),
                () => OnPropertyChanged(nameof(Min)),
                () => OnPropertyChanged(nameof(Range)),
                () => OnPropertyChanged(nameof(ThreeSigma)));
        }

        private void SetKeyboardTarget(int? id, bool value)
        {
            if (id.HasValue && _provider.TryGet(id.Value, out var item))
            {
                item.IsKeyboardTarget = value;
            }
        }

''')
 edit(f,'''            FocusId = null;
            _rows = Array.Empty<Measurement>();
            MeasureDataInfos = null;
            _defaultRows = Array.Empty<Measurement>();
            SelectionRequested = null;
            _openOriginal = null;
            ClearRequested = null;''','''            int? previous = _focusId;
            _focusId = null;
            AnchorId = null;
            _rows = Array.Empty<Measurement>();
            _measureDataInfos = null;
            _defaultRows = Array.Empty<Measurement>();
            SelectionRequested = null;
            _openOriginal = null;
            ClearRequested = null;
            ResourceCleanup.RunAll(
                () => SetKeyboardTarget(previous, false),
                () => OnPropertyChanged(nameof(FocusTarget)),
                () => OnPropertyChanged(nameof(MeasureDataInfos)));''')
 edit('projects/MmsWebLab.Browser/wwwroot/index.html','115-r1-candidate','116-r1-candidate',3)
 edit('verification/build_candidate.sh','CANDIDATE115_BUILD_PASS','CANDIDATE116_BUILD_PASS')
if '--probe' in sys.argv:
 f='projects/MmsWebLab/ReportLifetimeDiagnostics.cs'
 edit(f,'        public static int RetainedRasterBytes()',Path(__file__).with_name('probe.txt').read_text()+'\n        public static int RetainedRasterBytes()')
 f='projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
 edit(f,'        [JSExport]\n        public static int RetainedRasterBytes()', '''        [JSExport]
        public static Task<string> Probe116() => ReportLifetimeDiagnostics.Probe116();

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
if not baseline:
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'115-r1-candidate',b'116-r1-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED115_PASS','INTEGRATED116_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH116_PASS',flush=True)
