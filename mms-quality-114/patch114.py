from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
baseline='--baseline' in sys.argv
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:150],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
def add(file,name):
 (root/file).write_text(Path(__file__).with_name(name).read_text(),encoding='utf-8')
f='projects/MmsWebLab/BrowserReportExportService.cs'
# 동일한 실제 Export 서비스에 실행 경계만 주입하여 Core에서 오류를 재현한다.
edit(f,'        private CancellationTokenSource _pending;','        private readonly Action<string> _execute;\n        private CancellationTokenSource _pending;')
edit(f,'        #region Methods\n        public Task ExportAsync','''        #region Constructors
        public BrowserReportExportService(Action<string> execute)
        {
            _execute = execute ?? throw new ArgumentNullException(nameof(execute));
        }
        #endregion
        #region Methods
        public Task ExportAsync''')
s=(root/f).read_text()
assert s.count('OpenSilver.Interop.ExecuteJavaScriptVoid(')==5
(root/f).write_text(s.replace('OpenSilver.Interop.ExecuteJavaScriptVoid(', '_execute('))
edit('projects/MmsWebLab/App.xaml.cs','new CommonDialogService(), new BrowserReportExportService());','new CommonDialogService(), new BrowserReportExportService(script => OpenSilver.Interop.ExecuteJavaScriptVoid(script)));')
if not baseline:
 edit(f,'                _execute($"window.{key}=[];");','                _execute($"window.{key}=[];");\n                token.ThrowIfCancellationRequested();')
 edit(f,'                    string part = JsonSerializer.Serialize(chunk.ToString());','                    token.ThrowIfCancellationRequested();\n                    string part = JsonSerializer.Serialize(chunk.ToString());',2)
 edit(f,'''                _execute($"(() => {{const u=URL.createObjectURL(new Blob(window.{key},{{type:'text/csv;charset=utf-8'}}));" +
                    "const a=document.createElement('a');a.href=u;a.download='MMS_Measurements.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);})()");''','''                token.ThrowIfCancellationRequested();
                // 다운로드 시작에 실패해도 이미 생성한 Blob URL의 소유권을 반환한다.
                // 정상 다운로드에서는 브라우저에 넘길 시간을 확보한다.
                _execute($"(() => {{const u=URL.createObjectURL(new Blob(window.{key},{{type:'text/csv;charset=utf-8'}}));" +
                    "try{const a=document.createElement('a');a.href=u;a.download='MMS_Measurements.csv';a.click();" +
                    "setTimeout(()=>URL.revokeObjectURL(u),1000);}catch(error){" +
                    "try{URL.revokeObjectURL(u);}catch(cleanup){throw new AggregateError([error,cleanup],'CSV download and URL cleanup failed');}" +
                    "throw error;}})()");''')
 edit(f,'catch (OperationCanceledException) when (token.IsCancellationRequested)','catch (OperationCanceledException error) when (token.IsCancellationRequested && error.CancellationToken == token)')
 edit(f,'''                ExceptionDispatchInfo.Capture(failure).Throw();''','''                // async Task은 단독 OCE를 Canceled로 바꾼다. 소유 토큰이 아닌
                // 예외는 실제 작업 실패이므로 fault 상태와 원래 예외를 보존한다.
                if (failure is OperationCanceledException)
                {
                    throw new AggregateException(failure);
                }
                ExceptionDispatchInfo.Capture(failure).Throw();''')
 # ReportSession은 표시 상태만 연결하고 실제 맵 설정 적용/범위 상태는 맵 조정 객체가 소유한다.
 f='projects/MmsWebLab/ReportMapCoordinator.cs'
 edit(f,'        private bool _selectionDirty;','        private bool _selectionDirty;\n        private bool _wide;')
 edit(f,'        public void Retry() => _lifecycle.Retry();','''        public void Retry() => _lifecycle.Retry();

        // 네 맵에 독립적으로 적용한다. 앞선 맵의 알림 실패가 뒤의 맵을 막지 않는다.
        public void ApplyPresentation(Action<WaferMapViewModel> apply)
        {
            if (_lifecycle.IsClosed)
            {
                return;
            }

            ResourceCleanup.RunAll(
                () => apply(Map),
                () => apply(MapB),
                () => apply(DieMap),
                () => apply(DieMapB));
        }

        public void ChangeRange()
        {
            if (_lifecycle.IsClosed)
            {
                return;
            }

            _wide = !_wide;
            ApplyPresentation(map => map.Colorize(_wide ? 25 : 27, _wide ? 37 : 34));
        }''')
 f='projects/MmsWebLab/ReportSession.cs'
 edit(f,'        private bool _wide;\n','')
 for prop,guard,expression in [('ShowDefects','value == ShowDefects','map.ShowDefects = value'),('MapMode','value == MapMode || value == null','map.Options.Mode = value'),('MapResolution','value == MapResolution || value < 16','map.Options.Resolution = value'),('MapDigits','value == MapDigits','map.Options.Digits = value')]:
  old='''                if ('''+guard+''')
                {
                    return;
                }

                foreach (var map in Maps)
                {
                    '''+expression+''';
                }

                OnPropertyChanged();'''
  check={'ShowDefects':'_closed || IsDisposed','MapMode':'_closed || IsDisposed || !Map.Options.Modes.Contains(value)','MapResolution':'_closed || IsDisposed || value < 16 || value > 128','MapDigits':'_closed || IsDisposed || !Map.Options.DecimalPlaces.Contains(value)'}[prop]
  new='''                if ('''+check+''')
                {
                    return;
                }

                if ('''+prop+''' == value && Maps.All(map => '''+expression.split(' = ')[0]+''' == value))
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _maps.ApplyPresentation(map => '''+expression+'''),
                    () => OnPropertyChanged(nameof('''+prop+''')));'''
  edit(f,old,new)
 edit(f,'public ICommand RangeCommand => _rangeCommand ??= CreateCommand(ChangeRange);','public ICommand RangeCommand => _rangeCommand ??= CreateCommand(_maps.ChangeRange);')
 edit(f,'''        private void ChangeRange()
        {
            _wide = !_wide;
            foreach (var map in Maps)
            {
                map.Colorize(_wide ? 25 : 27, _wide ? 37 : 34);
            }
        }

''','')
 edit(f,'''                foreach (var map in Maps)
                {
                    map.ApplyOptions(model.Mode, model.Digits, model.Resolution, model.Minimum, model.Maximum);
                }

                OnPropertyChanged(nameof(MapMode));
                OnPropertyChanged(nameof(MapDigits));
                OnPropertyChanged(nameof(MapResolution));''','''                string mode = model.Mode;
                int digits = model.Digits;
                int resolution = model.Resolution;
                double minimum = model.Minimum;
                double maximum = model.Maximum;
                ResourceCleanup.RunAll(
                    () => _maps.ApplyPresentation(map => map.ApplyOptions(mode, digits, resolution, minimum, maximum)),
                    () => OnPropertyChanged(nameof(MapMode)),
                    () => OnPropertyChanged(nameof(MapDigits)),
                    () => OnPropertyChanged(nameof(MapResolution)));''')
 # 소스 상태 변경 중 알림 실패와 관계없이 다른 표시 속성까지 동기화한다.
 edit(f,'''                _state.Filter(value < 0 ? null : (int? )value, _state.Die);
                OnPropertyChanged();
                OnPropertyChanged(nameof(SelectedLotLabel));
                OnPropertyChanged(nameof(LotAVisibility));
                OnPropertyChanged(nameof(LotBVisibility));''','''                if (_closed || IsDisposed || value < -1 || value > 1) return;
                ResourceCleanup.RunAll(
                    () => _state.Filter(value < 0 ? null : (int?)value, _state.Die),
                    () => OnPropertyChanged(nameof(SelectedLot)),
                    () => OnPropertyChanged(nameof(SelectedLotLabel)),
                    () => OnPropertyChanged(nameof(LotAVisibility)),
                    () => OnPropertyChanged(nameof(LotBVisibility)));''')
 edit(f,'''                _state.Filter(_state.Lot, value < 0 ? null : (int? )value);
                OnPropertyChanged();
                OnPropertyChanged(nameof(SelectedDieLabel));''','''                if (_closed || IsDisposed || value < -1 || value >= 20) return;
                ResourceCleanup.RunAll(
                    () => _state.Filter(_state.Lot, value < 0 ? null : (int?)value),
                    () => OnPropertyChanged(nameof(SelectedDie)),
                    () => OnPropertyChanged(nameof(SelectedDieLabel)));''')
 edit(f,'''            _state.Filter(null, null);
            OnPropertyChanged(nameof(SelectedLot));
            OnPropertyChanged(nameof(SelectedLotLabel));
            OnPropertyChanged(nameof(LotAVisibility));
            OnPropertyChanged(nameof(LotBVisibility));
            OnPropertyChanged(nameof(SelectedDie));
            OnPropertyChanged(nameof(SelectedDieLabel));''','''            if (_closed || IsDisposed) return;
            ResourceCleanup.RunAll(
                () => _state.Filter(null, null),
                () => OnPropertyChanged(nameof(SelectedLot)),
                () => OnPropertyChanged(nameof(SelectedLotLabel)),
                () => OnPropertyChanged(nameof(LotAVisibility)),
                () => OnPropertyChanged(nameof(LotBVisibility)),
                () => OnPropertyChanged(nameof(SelectedDie)),
                () => OnPropertyChanged(nameof(SelectedDieLabel)));''')
 # 중복 HTTP 상태의 단일 소유자를 저장소로 통일한다.
 edit(f,'''        private bool _httpMode;
        public bool HttpMode
        {
            get => _httpMode;
            set
            {
                if (value == _httpMode)
                {
                    return;
                }

                _httpMode = value;
                _store.HttpMode = value;
                OnPropertyChanged();
            }
        }''','''        public bool HttpMode
        {
            get => _store.HttpMode;
            set
            {
                if (_closed || IsDisposed || value == _store.HttpMode)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _store.HttpMode = value,
                    () => OnPropertyChanged(nameof(HttpMode)));
            }
        }''')
 for prop,guard in [('ImageSize','value != 100 && value != 600'),('ImageDelay','value < 0')]:
  field={'ImageSize':'Size','ImageDelay':'Delay'}[prop]
  edit(f,'''                if ('''+guard+''')
                {
                    return;
                }

                _store.'''+field+''' = value;
                OnPropertyChanged();''','''                if (_closed || IsDisposed || ('''+guard+''') || _store.'''+field+''' == value)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _store.'''+field+''' = value,
                    () => OnPropertyChanged(nameof('''+prop+''')));''')
 # 오류 복구 중 placeholder 알림 실패도 원래 오류와 함께 보존한다.
 f='projects/MmsWebLab/OriginalImageViewModel.cs'
 edit(f,'        public string Label =>','        internal Exception LastRequestError { get; private set; }\n\n        public string Label =>')
 edit(f,'''                token.ThrowIfCancellationRequested();
                bool http = _store.HttpMode;''','''                token.ThrowIfCancellationRequested();
                LastRequestError = null;
                bool http = _store.HttpMode;''')
 edit(f,'''            catch (OperationCanceledException) when (token.IsCancellationRequested)''','''            catch (OperationCanceledException error) when (token.IsCancellationRequested && error.CancellationToken == token)''')
 edit(f,'''                if (!IsDisposed && ReferenceEquals(_pending, request))
                {
                    Image = _store.Placeholder;
                }
                Console.Error.WriteLine(error);''','''                Exception failure = error;
                if (!IsDisposed && ReferenceEquals(_pending, request))
                {
                    try
                    {
                        Image = _store.Placeholder;
                    }
                    catch (Exception recovery)
                    {
                        failure = new AggregateException(error, recovery);
                    }
                    if (!IsDisposed && ReferenceEquals(_pending, request))
                    {
                        LastRequestError = failure;
                    }
                }

                try
                {
                    Console.Error.WriteLine(failure);
                }
                catch (Exception diagnostic)
                {
                    if (!IsDisposed && ReferenceEquals(_pending, request))
                    {
                        LastRequestError = new AggregateException(failure, diagnostic);
                    }
                }''')
 edit(f,'''            _pending = null;
            ResourceCleanup.RunAll(''','''            _pending = null;
            LastRequestError = null;
            ResourceCleanup.RunAll(''')
 # 창 입력 해제, 완료 알림 및 모델 폐기를 독립 경계로 유지한다.
 f='projects/MmsWebLab/OwnedChildWindow.cs'
 edit(f,'''                () =>
                {
                    detach?.Invoke();
                    if (completed && !_disposed) callback?.Invoke();
                },''','''                () => detach?.Invoke(),
                () =>
                {
                    if (completed && !_disposed)
                    {
                        callback?.Invoke();
                    }
                },''')
 edit('projects/MmsWebLab.Browser/wwwroot/index.html','113-r2-candidate','114-r1-candidate',3)
 edit('verification/build_candidate.sh','CANDIDATE113R2_BUILD_PASS','CANDIDATE114_BUILD_PASS')
# 실제 CSV 서비스를 링크하고 브라우저 실행 경계의 오류를 주입한다.
add('verification/CoreTests/Csv114Tests.cs','Csv114Tests.cs')
edit('verification/CoreTests/CoreTests.csproj','    <Compile Include="../../projects/MmsWebLab/ReportSelectionRouter.cs" Link="ReportSelectionRouter.cs" />','''    <Compile Include="../../projects/MmsWebLab/BrowserReportExportService.cs" Link="BrowserReportExportService.cs" />
    <Compile Include="../../projects/MmsWebLab/IReportExportService.cs" Link="IReportExportService.cs" />
    <Compile Include="../../projects/MmsWebLab/ReportSelectionRouter.cs" Link="ReportSelectionRouter.cs" />''')
edit('verification/CoreTests/Program.cs','        await Lifetime112Tests.RunAsync();','        await Lifetime112Tests.RunAsync();\n        await Csv114Tests.RunAsync();')
if '--probe' in sys.argv:
 f='projects/MmsWebLab/ReportLifetimeDiagnostics.cs'
 edit(f,'        public static int RetainedRasterBytes()',Path(__file__).with_name('probe.txt').read_text()+'\n        public static int RetainedRasterBytes()')
 f='projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
 edit(f,'        [JSExport]\n        public static int RetainedRasterBytes()', '''        [JSExport]
        public static Task<string> Probe114() =>
            ReportLifetimeDiagnostics.Probe114();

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
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'113-r2-candidate',b'114-r1-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED113_PASS','INTEGRATED114_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH114_PASS',flush=True)
