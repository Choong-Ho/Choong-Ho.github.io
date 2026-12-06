from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
baseline='--baseline' in sys.argv
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:140],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
if not baseline:
 f='projects/MmsWebLab/ReportSession.cs'
 s=(root/f).read_text()
 for t,n in [('ThumbnailImageStore','_store'),('MeasureDataProvider','_items'),('MeasureWaferMapViewModel','_waferModule'),('MeasureDieMapViewModel','_dieModule'),('GroupingLineChartViewModel','_chartModule'),('DetailedMeasureViewModel','_detailModule'),('ReportMapCoordinator','_maps'),('ReportSelectionRouter','_selection'),('IDialogService','_dialog'),('IReportExportService','_export')]:
  old='private readonly '+t+' '+n+';'
  assert s.count(old)==1,old
  s=s.replace(old,'private '+t+' '+n+';')
 s=s.replace('private WaferMapViewModel[] Maps\n        {\n            get;\n        }','private WaferMapViewModel[] Maps\n        {\n            get;\n            set;\n        }').replace('public ThumbnailGroupViewModel ThumbnailModule\n        {\n            get;\n        }','public ThumbnailGroupViewModel ThumbnailModule\n        {\n            get;\n            private set;\n        }')
 (root/f).write_text(s)
 edit(f,'''        public ReportSession(string parent, string title, AnalysisState state,
            Func<ThumbnailImageStore, IOriginalImageService> createOriginalImages,
            IDialogService dialog, IReportExportService export)
            : base(parent, typeof(ReportView), title, false)
        {
            _dialog = dialog;
            _export = export;
            _state = state ?? throw new ArgumentNullException(nameof(state));''','''        private ReportSession(string parent, string title, AnalysisState state)
            : base(parent, typeof(ReportView), title, false)
        {
            _state = state ?? throw new ArgumentNullException(nameof(state));
            _publishImageStatus = PublishImageStatus;
        }
        #endregion

        #region Methods
        // Create a minimal owner first. No partially composed Report escapes.
        // The same close operation drains both successful and failed creation.
        internal static async Task<ReportSession> CreateAsync(string parent, string title, AnalysisState state,
            Func<ThumbnailImageStore, IOriginalImageService> createOriginalImages,
            Func<IDialogService> createDialog, Func<IReportExportService> createExport)
        {
            var report = new ReportSession(parent, title, state);
            try
            {
                report.Compose(createOriginalImages, createDialog, createExport);
                return report;
            }
            catch (Exception creation)
            {
                try
                {
                    await report.CloseAsync();
                }
                catch (Exception cleanup)
                {
                    throw new AggregateException(creation, cleanup);
                }

                System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(creation).Throw();
                throw;
            }
        }

        private void Compose(Func<ThumbnailImageStore, IOriginalImageService> createOriginalImages,
            Func<IDialogService> createDialog, Func<IReportExportService> createExport)
        {
            // Each successful construction is registered before the next
            // factory can throw. Null factory results are contract violations.
            _dialog = createDialog() ?? throw new InvalidOperationException("Dialog factory returned null.");
            Subscriptions.Add(_dialog);
            _export = createExport() ?? throw new InvalidOperationException("Export factory returned null.");
            Subscriptions.Add(_export);''')
 # original second assignment no longer valid
 edit(f,'''            ReportLifetimeDiagnostics.Track("MessageBus", _bus);
            _publishImageStatus = PublishImageStatus;''','''            ReportLifetimeDiagnostics.Track("MessageBus", _bus);''')
 for field,expr in [('_waferModule','new MeasureWaferMapViewModel(CurrentGUID, _bus)'),('_dieModule','new MeasureDieMapViewModel(CurrentGUID, _bus)'),('_chartModule','new GroupingLineChartViewModel(CurrentGUID, _bus)'),('_detailModule','new DetailedMeasureViewModel(CurrentGUID, _state, new MeasureDataList(_state.DetailRows, _items, new MeasurementOrder(_state.DetailRows)), _bus)')]:
  line='            '+field+' = '+expr+';'
  edit(f,line,line+'\n            Subscriptions.Add('+field+');')
 edit(f,'''            ThumbnailModule = new ThumbnailGroupViewModel(CurrentGUID, _state, createOriginalImages(_store), _bus);
            ThumbnailModule.InitializeGroups(_items);''','''            var originalImages = createOriginalImages(_store) ?? throw new InvalidOperationException("Image factory returned null.");
            Subscriptions.Add(originalImages);
            ThumbnailModule = new ThumbnailGroupViewModel(CurrentGUID, _state, originalImages, _bus);
            Subscriptions.Add(ThumbnailModule);
            ThumbnailModule.InitializeGroups(_items);''')
 edit(f,'''            var modules = new DisposableCollection<IAnalysisModule>
            {
                _waferModule,
                _dieModule,
                _chartModule,
                _detailModule,
                ThumbnailModule
            };
            Subscriptions.Add(modules);
            Subscriptions.Add(_dialog);
            Subscriptions.Add(_export);
''','')
 edit(f,'''        }
        #endregion
        #region Methods
        internal int RetainedRasterBytes''','''        }

        internal int RetainedRasterBytes''')
 edit(f,'''                () => ResourceCleanup.Run(_items.Release),
                _maps.CloseAsync, _store.CloseAsync, _export.CloseAsync,
                Map.CloseAsync, MapB.CloseAsync, DieMap.CloseAsync, DieMapB.CloseAsync);''','''                () => ResourceCleanup.Run(() => _items?.Release()),
                () => _maps?.CloseAsync() ?? Task.CompletedTask,
                () => _store?.CloseAsync() ?? Task.CompletedTask,
                () => _export?.CloseAsync() ?? Task.CompletedTask,
                () => _waferModule?.Map?.CloseAsync() ?? Task.CompletedTask,
                () => _waferModule?.MapB?.CloseAsync() ?? Task.CompletedTask,
                () => _dieModule?.Map?.CloseAsync() ?? Task.CompletedTask,
                () => _dieModule?.MapB?.CloseAsync() ?? Task.CompletedTask);''')
 edit('projects/MmsWebLab/ThumbnailGroupViewModel.cs','            Subscriptions.Add(_originalImages);\n','')
 for name in ['MeasureWaferMapViewModel','MeasureDieMapViewModel']:
  edit('projects/MmsWebLab/'+name+'.cs','''            Map = new WaferMapViewModel();
            MapB = new WaferMapViewModel();
            Subscriptions.Add(MapB);
            Subscriptions.Add(Map);''','''            Map = new WaferMapViewModel();
            Subscriptions.Add(Map);
            try
            {
                MapB = new WaferMapViewModel();
                Subscriptions.Add(MapB);
            }
            catch (System.Exception creation)
            {
                try
                {
                    Dispose();
                }
                catch (System.Exception cleanup)
                {
                    throw new System.AggregateException(creation, cleanup);
                }

                throw;
            }''')
 f='projects/MmsWebLab/App.xaml.cs'
 edit(f,'''        internal static ReportSession CreateReport(string parent, string title, IndependentDemo.Core.AnalysisState state) =>
            new ReportSession(parent, title, state, store => new OriginalImageService(store),
                new CommonDialogService(), new BrowserReportExportService(script => OpenSilver.Interop.ExecuteJavaScriptVoid(script)));''','''        internal static Task<ReportSession> CreateReport(string parent, string title, IndependentDemo.Core.AnalysisState state) =>
            ReportSession.CreateAsync(parent, title, state, store => new OriginalImageService(store),
                () => new CommonDialogService(),
                () => new BrowserReportExportService(script => OpenSilver.Interop.ExecuteJavaScriptVoid(script)));''')
 edit('projects/MmsWebLab/ReportLifetimeDiagnostics.cs','report = App.CreateReport("diagnostic", "diagnostic", state);','report = await App.CreateReport("diagnostic", "diagnostic", state);')
 f='projects/MmsWebLab/DeferredReportSession.cs'
 edit(f,'Func<AnalysisState, ReportSession>','Func<AnalysisState, Task<ReportSession>>',2)
 edit(f,'            Report?.SetActive(true);\n            StartIfNeeded();','            ResourceCleanup.RunAll(() => Report?.SetActive(true), StartIfNeeded);')
 edit(f,'if (!_active || _failed || IsDisposed || Report != null || _pending != null)','if (!_active || _failed || IsDisposed || _closing != null || Report != null || _pending != null)')
 edit(f,'                    report = _createReport(state);','                    report = await _createReport(state);')
 edit(f,'''                    if (!IsDisposed && _active)
                    {
                        var ready = report;
                        report = null;
                        Report = ready;
                    }''','''                    if (!IsDisposed && _closing == null && _active)
                    {
                        // A notification can fail or close the owner during
                        // publication. Keep the local ownership until it returns.
                        Report = report;
                        report = null;
                    }''')
 edit(f,'catch (OperationCanceledException) when (request.IsCancellationRequested)','catch (OperationCanceledException error) when (request.IsCancellationRequested && error.CancellationToken == request.Token)')
 edit(f,'''                if (report != null)
                {
                    try { await report.CloseAsync(); }''','''                if (report != null)
                {
                    // The setter commits its field before invoking observers.
                    // Roll back only our own publication, never a newer owner.
                    if (ReferenceEquals(Report, report))
                    {
                        try { Report = null; }
                        catch (Exception error)
                        {
                            failure = failure == null ? error : new AggregateException(failure, error);
                        }
                    }

                    try { await report.CloseAsync(); }''')
 edit(f,'''                        ExceptionDispatchInfo.Capture(failure).Throw();''','''                        if (failure is OperationCanceledException)
                        {
                            throw new AggregateException(failure);
                        }

                        ExceptionDispatchInfo.Capture(failure).Throw();''')
 edit('projects/MmsWebLab.Browser/wwwroot/index.html','117-r1-candidate','118-r1-candidate',3)
 edit('verification/build_candidate.sh','CANDIDATE117_BUILD_PASS','CANDIDATE118_BUILD_PASS')
if '--probe' in sys.argv:
 f='projects/MmsWebLab/ReportLifetimeDiagnostics.cs'
 code=Path(__file__).with_name('probe.txt').read_text()
 if baseline:
  code=code.replace('/*CANDIDATE_BEGIN*/','/*').replace('/*CANDIDATE_END*/','*/')
  code=code.replace('await ReportSession.CreateAsync("probe", "partial", new AnalysisState(640), factory, () => dialog, () => export)','new ReportSession("probe", "partial", new AnalysisState(640), factory, dialog, export)')
 edit(f,'        public static int RetainedRasterBytes()',code+'\n        public static int RetainedRasterBytes()')
 edit('projects/MmsWebLab.Browser/RuntimeDiagnostics.cs','        [JSExport]\n        public static int RetainedRasterBytes()', '''        [JSExport]
        public static Task<string> Probe118() => ReportLifetimeDiagnostics.Probe118();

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
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'117-r1-candidate',b'118-r1-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED117_PASS','INTEGRATED118_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH118_PASS',flush=True)
