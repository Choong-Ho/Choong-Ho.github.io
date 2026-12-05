from pathlib import Path
import sys, zipfile, hashlib, json, re
root, integration = map(Path, sys.argv[1:3])
projects=root/'projects'
def edit(rel,old,new):
    p=projects/rel;s=p.read_text()
    assert s.count(old)==1,(rel,old[:120],s.count(old))
    p.write_text(s.replace(old,new))
def replace(s,old,new):
    assert s.count(old)==1,(old[:120],s.count(old))
    return s.replace(old,new)

# Native map modes are mutually exclusive per View, independent of other maps.
edit('Demo.Web.Visualization/MapView.xaml','''            <CheckBox
                x:Name="ZoomRegion"
                Content="영역 확대"
                Margin="4,0" />
            <CheckBox x:Name="PanMap" Content="이동" Margin="4,0"/>''','''            <ComboBox x:Name="ModeSelector" Width="84" Margin="4,0" SelectedIndex="0"
                      AutomationProperties.Name="맵 조작 모드">
                <ComboBoxItem Content="선택"/>
                <ComboBoxItem Content="이동"/>
                <ComboBoxItem Content="영역 확대"/>
            </ComboBox>
            <TextBlock x:Name="ZoomPercent" Text="100%" VerticalAlignment="Center" Margin="4,0"/>''')
rel='Demo.Web.Visualization/MapView.xaml.cs'
edit(rel,'        private bool IsPanning => MoveMode || PanMap.IsChecked == true;','        private bool IsPanning => ModeSelector.SelectedIndex == 1;')
edit(rel,'''        public static readonly DependencyProperty MoveModeProperty = DependencyProperty.Register(nameof(MoveMode), typeof(bool), typeof(MapView), new PropertyMetadata(false));

        public bool MoveMode
        {
            get => (bool)GetValue(MoveModeProperty);
            set => SetValue(MoveModeProperty, value);
        }

''','')
edit(rel,'''            _dragZoom = ZoomRegion.IsChecked == true;
            _dragPan = !_dragZoom && (IsPanning || Keyboard.Modifiers.HasFlag(ModifierKeys.Shift));''','''            // Shift 이동은 선택/확대 영역 모드에서도 일시적으로 우선한다.
            _dragPan = IsPanning || Keyboard.Modifiers.HasFlag(ModifierKeys.Shift);
            _dragZoom = !_dragPan && ModeSelector.SelectedIndex == 2;''')
edit(rel,'''            _dragging = true;
            Viewport.CaptureMouse();''','''            _dragging = Viewport.CaptureMouse();''')
edit(rel,'''            InitializeComponent();
            Loaded += (s, e) =>''','''            InitializeComponent();
            Viewport.LostMouseCapture += (sender, args) =>
            {
                _dragging = false;
                DragBox.Visibility = Visibility.Collapsed;
            };
            Loaded += (s, e) =>''')
edit(rel,'''            Translation.X = Translation.Y = 0;
            RenderLabels();''','''            Translation.X = Translation.Y = 0;
            UpdateZoomText();
            RenderLabels();''')
edit(rel,'''            Scale.ScaleX = Scale.ScaleY = next;
            ClampPan();
            RenderLabels();
        }''','''            Scale.ScaleX = Scale.ScaleY = next;
            ClampPan();
            UpdateZoomText();
            RenderLabels();
        }

        private void UpdateZoomText() => ZoomPercent.Text = $"{Scale.ScaleX * 100:0}%";''')
rel='MmsWebLab/ReportView.xaml'
edit(rel,'''                <CheckBox
                    Content="전체 맵 이동"
                    IsChecked="{Binding MoveMode, Mode=TwoWay}"
                    Margin="10,4" />
''','')
p=projects/rel;s=p.read_text();assert s.count('                                    MoveMode="{Binding MoveMode}"\n')==4;p.write_text(s.replace('                                    MoveMode="{Binding MoveMode}"\n',''))
edit('MmsWebLab/ReportSession.cs','''        private bool _moveMode;
        public bool MoveMode
        {
            get => _moveMode;
            set => SetPropertyChanged(ref _moveMode, value);
        }

''','')
# Search tracks all outstanding tasks, not only the current debounce, so shutdown drains canceled predecessors too.
rel='Demo.Web.Search/StandardDataFinderViewModel.cs'
edit(rel,'        private CancellationTokenSource _search;','''        private CancellationTokenSource _search;
        private readonly HashSet<Task> _pendingSearches = new HashSet<Task>();''')
edit(rel,'                _ = SearchAsync(value);','                StartSearch(value);')
edit(rel,'        private async Task SearchAsync(string keyword)','''        private void StartSearch(string keyword)
        {
            if (IsDisposed)
            {
                return;
            }
            var task = SearchAsync(keyword);
            if (!task.IsCompleted)
            {
                _pendingSearches.Add(task);
                _ = ObserveCompletionAsync(task);
            }
        }

        private async Task ObserveCompletionAsync(Task task)
        {
            try
            {
                await task;
            }
            finally
            {
                _pendingSearches.Remove(task);
            }
        }

        public async Task CloseAsync()
        {
            try
            {
                Dispose();
            }
            finally
            {
                await Task.WhenAll(_pendingSearches.ToArray());
            }
        }

        private async Task SearchAsync(string keyword)''')
# Preview cache drain includes removed/cancelled entries still computing.
rel='MmsWebLab/PreviewMapCache.cs'
edit(rel,'        private bool _disposed;','''        private bool _disposed;
        private bool _gateDisposed;
        private TaskCompletionSource<bool> _drained;''')
edit(rel,'''                if (_disposed && _pendingCount == 0)
                {
                    _computeGate.Dispose();
                }''','''                CompleteDrain();''')
edit(rel,'''            if (_pendingCount == 0)
            {
                _computeGate.Dispose();
            }
        }''','''            CompleteDrain();
        }

        public Task CloseAsync()
        {
            _drained ??= new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            Dispose();
            CompleteDrain();
            return _drained.Task;
        }

        private void CompleteDrain()
        {
            if (!_disposed || _pendingCount != 0)
            {
                return;
            }
            if (!_gateDisposed)
            {
                _gateDisposed = true;
                _computeGate.Dispose();
            }
            _drained?.TrySetResult(true);
        }''')
rel='MmsWebLab/LotVariablePreviewModel.cs'
edit(rel,'        private bool _statusQueued;','        private bool _statusQueued;\n        private Task _statusTask;')
edit(rel,'            _ = PublishStatusAsync();','            _statusTask = PublishStatusAsync();')
edit(rel,'''            _statusQueued = false;
            if (!IsDisposed)''','''            _statusQueued = false;
            _statusTask = null;
            if (!IsDisposed)''')
edit(rel,'        protected override void DisposeManagedObjects()','''        public async Task CloseAsync()
        {
            var jobs = new Task[Finders.Length + 2];
            jobs[Finders.Length] = _statusTask ?? Task.CompletedTask;
            for (int i = 0; i < Finders.Length; i++)
            {
                jobs[i] = Finders[i].CloseAsync();
            }
            try
            {
                Dispose();
            }
            finally
            {
                jobs[jobs.Length - 1] = _cache.CloseAsync();
                await Task.WhenAll(jobs);
            }
        }

        protected override void DisposeManagedObjects()''')
# Shutdown owns both workspace and preview. Native page is disabled before draining.
rel='MmsWebLab/AnalysisWorkspaceViewModel.cs'
edit(rel,'        private string _error;','        private string _error;\n        private bool _shuttingDown;\n        private Task _shutdown;')
edit(rel,'        private void UpdateActiveReport()\n        {','''        private void UpdateActiveReport()
        {
            if (_shuttingDown)
            {
                return;
            }
''')
edit(rel,'        private async Task RunAsync(Func<Task> action)','''        public Task ShutdownAsync() => _shutdown ??= ShutdownCoreAsync();

        private async Task ShutdownCoreAsync()
        {
            _shuttingDown = true;
            _active?.SetActive(false);
            _active = null;
            PreviewModel.SetActive(false);
            try
            {
                await Task.WhenAll(Workspace.ShutdownAsync(), PreviewModel.CloseAsync());
            }
            finally
            {
                Dispose();
            }
        }

        private async Task RunAsync(Func<Task> action)''')
rel='MmsWebLab/App.xaml.cs'
edit(rel,'using System;\n','using System;\nusing System.Threading.Tasks;\n')
edit(rel,'        public App()\n        {','''        #region Fields
        private readonly MainPage _page;
        private Task _shutdown;
        #endregion

        #region Constructors
        public App()
        {''')
edit(rel,'            var page = new MainPage();','            var page = _page = new MainPage();')
edit(rel,'            RootVisual = page;\n        }','''            RootVisual = page;
        }
        #endregion

        #region Methods
        public Task ShutdownAsync() => _shutdown ??= ShutdownCoreAsync();

        private async Task ShutdownCoreAsync()
        {
            _page.IsEnabled = false;
            try
            {
                if (_page.DataContext is AnalysisWorkspaceViewModel workspace)
                {
                    await workspace.ShutdownAsync();
                }
            }
            finally
            {
                _page.ReleaseWorkspace();
            }
        }
        #endregion''')
edit('MmsWebLab/MainPage.xaml.cs','        private void OnLabSizeChanged(object sender, SizeChangedEventArgs e)','''        internal void ReleaseWorkspace()
        {
            ReportTabs.Workspace = null;
            DataContext = null;
        }

        private void OnLabSizeChanged(object sender, SizeChangedEventArgs e)''')
rel='MmsWebLab.Browser/RuntimeDiagnostics.cs'
edit(rel,'using System.Runtime.InteropServices.JavaScript;','using System.Runtime.InteropServices.JavaScript;\nusing System.Threading.Tasks;\nusing System.Windows;')
edit(rel,'        [JSExport]\n        public static void BeginLifetimeObservation()','''        [JSExport]
        public static async Task<bool> ShutdownLab()
        {
            if (Application.Current is not MmsWebLab.App app)
            {
                return false;
            }
            await app.ShutdownAsync();
            return true;
        }

        [JSExport]
        public static void BeginLifetimeObservation()''')
# Explicit user stop awaits .NET before detaching the frame. Pagehide remains best-effort browser disposal.
p=projects/'MmsWebLab.Browser/wwwroot/index.html'
s=p.read_text().replace('91-candidate','92-candidate')
s=replace(s,'            document.body.appendChild(script);\n        })();','''            document.body.appendChild(script);
        })();
        window.addEventListener('message', async event => {
            if (event.origin !== location.origin || event.source !== window.parent ||
                event.data?.type !== 'mms-lab-stop') return;
            try {
                const runtime = globalThis.getDotnetRuntime(0);
                const exports = await runtime.getAssemblyExports('MmsWebLab.Browser.dll');
                const completed = await exports.MmsWebLab.Browser.RuntimeDiagnostics.ShutdownLab();
                window.parent.postMessage({type:'mms-lab-stopped', completed}, location.origin);
            } catch (error) {
                console.error(error);
                window.parent.postMessage({type:'mms-lab-stopped', completed:false}, location.origin);
            }
        });''')
p.write_text(s)
# Format the large common controls and lifetime/algorithm files without changing their semantics.
for rel in ['Demo.Web.Controls/ImageListBox.cs','Demo.Web.Controls/PathRepeatButton.cs','Demo.Web.Core/CduField.cs','Demo.Web.Core/TabLifetime.cs']:
    p=projects/rel;s=p.read_text()
    if rel.endswith('PathRepeatButton.cs'):
        # All properties precede the end; actual constructors, if any, remain a separate group.
        m=re.search(r'        public PathRepeatButton\\(\\)',s)
        start=s.index('        public static readonly DependencyProperty')
        if m and m.start()<start:
            s=s[:m.start()]+'        #region Constructors\n'+s[m.start():start]+'        #endregion\n        #region Properties\n'+s[start:]
        elif not m:
            s=s[:start]+'        #region Properties\n'+s[start:]
        else:
            s=s[:start]+'        #region Properties\n'+s[start:m.start()]+'        #endregion\n        #region Constructors\n'+s[m.start():]
        i=s.rfind('    }');s=s[:i]+'        #endregion\n'+s[i:]
    elif rel.endswith('ImageListBox.cs'):
        s=replace(s,'        public static readonly DependencyProperty FocusTargetProperty','        #region Properties\n        public static readonly DependencyProperty FocusTargetProperty')
        s=replace(s,'        public ImageListBox()','        #endregion\n        #region Constructors\n        public ImageListBox()')
        s=replace(s,'        protected override void PrepareContainer','        #endregion\n        #region Methods\n        protected override void PrepareContainer')
        i=s.rfind('    }');s=s[:i]+'        #endregion\n'+s[i:]
    elif rel.endswith('CduField.cs'):
        s=replace(s,'        private readonly float[] _values;','        #region Fields\n        private readonly float[] _values;\n        #endregion')
        s=replace(s,'        private CduField(int size, float[] values)','        #region Constructors\n        private CduField(int size, float[] values)')
        s=replace(s,'        public int Size','        #endregion\n        #region Properties\n        public int Size')
        s=replace(s,'        public static CduField Create(','        #endregion\n        #region Methods\n        public static CduField Create(')
        i=s.rfind('    }');s=s[:i]+'        #endregion\n'+s[i:]
    elif rel.endswith('TabLifetime.cs'):
        s=replace(s,'        private readonly CancellationTokenSource','        #region Fields\n        private readonly CancellationTokenSource')
        s=replace(s,'        public TabLifetime(Action verifyAccess)','        #endregion\n        #region Constructors\n        public TabLifetime(Action verifyAccess)')
        s=replace(s,'        public void Own(IDisposable resource)','        #endregion\n        #region Methods\n        public void Own(IDisposable resource)')
        i=s.rfind('    }');s=s[:i]+'        #endregion\n'+s[i:]
    assert s.count('#region')==s.count('#endregion'),rel
    p.write_text(s)
p=root/'verification/build_candidate.sh';p.write_text(p.read_text().replace('CANDIDATE91_BUILD_PASS','CANDIDATE92_BUILD_PASS'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
js=data['mms/assets/portfolio.js'].decode()
a=js.index('  function stopLab() {');b=js.index('  function navigate(',a)
js=js[:a]+'''  let stopping = null;
  function removeLabFrame(completed) {
    if (frame) { const oldFrame = frame; frame = null; oldFrame.remove(); }
    host.style.height='';
    host.replaceChildren();
    const p=document.createElement('p');p.className='wasm-notice';p.textContent='시연 세션이 종료되었습니다. 다시 시작 버튼을 눌러 실행할 수 있습니다.';host.append(p);
    byId('wasm-state').textContent=completed===true?'세션 종료 · 작업 정리 완료':completed===false?'세션 종료 · 런타임 제거':'세션 종료';
    byId('wasm-stop').hidden=true;
  }

  function stopLab() {
    if (stopping) return stopping;
    const current=frame;
    if (!current || current.dataset.ready!=='true') {
      removeLabFrame(null);
      return Promise.resolve();
    }
    byId('wasm-state').textContent='세션 종료 · 작업 정리 중';
    byId('wasm-stop').disabled=true;
    byId('wasm-restart').disabled=true;
    stopping = new Promise(resolve=>{
      let timeout;
      const finish=completed=>{
        clearTimeout(timeout);
        window.removeEventListener('message',onStop);
        if (frame===current) removeLabFrame(completed);
        resolve();
      };
      const onStop=event=>{
        if(event.origin===location.origin && event.source===current.contentWindow &&
           event.data?.type==='mms-lab-stopped') finish(event.data.completed===true);
      };
      window.addEventListener('message',onStop);
      // Browser removal is a fallback, not a successful managed drain.
      timeout=setTimeout(()=>finish(false),15000);
      current.contentWindow.postMessage({type:'mms-lab-stop'},location.origin);
    }).finally(()=>{
      stopping=null;
      byId('wasm-stop').disabled=false;
      byId('wasm-restart').disabled=false;
    });
    return stopping;
  }

'''+js[b:]
js=replace(js,'  byId(\'wasm-restart\').onclick=()=>{stopLab();startLab();};','  byId(\'wasm-restart\').onclick=async()=>{await stopLab();startLab();};')
js=replace(js,"  window.addEventListener('pagehide',()=>{stopLab();releaseEditor();});","  window.addEventListener('pagehide',()=>{removeLabFrame(null);releaseEditor();});")
data['mms/assets/portfolio.js']=js.encode()
a=json.loads(data['mms/assets/architecture.json'])
def add(key,file,anchor):
    lines=(projects/file).read_text().splitlines()
    matches=[i+1 for i,line in enumerate(lines) if anchor in line]
    assert len(matches)==1,(file,anchor,matches)
    a[key]['refs'].append({'file':file,'line':matches[0],'anchor':anchor})
add('web78-tab','MmsWebLab/AnalysisWorkspaceViewModel.cs','private async Task ShutdownCoreAsync()')
add('web78-preview','MmsWebLab/PreviewMapCache.cs','public Task CloseAsync()')
add('web78-image','Demo.Web.Core/SparseWeakIndex.cs','public void VisitLive(Action<T> action)')
add('web78-window','MmsWebLab/BrowserWindowInput.cs','let router = document.__mmsWindowRouter;')
add('web78-data','Demo.Web.Visualization/MapView.xaml.cs','private void BeginInput(object sender, MouseButtonEventArgs e)')
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(projects/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'91-candidate',b'92-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
# User-facing map interaction and actual stop/restart test in the real browser.
p=integration/'browser.py';s=p.read_text()
needle="        mark('actual decoded map and chart correct RGBA selection colors')"
s=replace(s,needle,needle+'''
        # Each visible map has its own exclusive mode; zoom/Reset do not affect adjacent map.
        zooms=frame.get_by_text('100%',exact=True).filter(visible=True)
        assert zooms.count()==4
        mode=frame.get_by_text('선택',exact=True).filter(visible=True)
        # Map container: the native viewport is the clipped parent of the raster surface.
        maps=frame.locator('img').filter(visible=True)
        box=None
        for img in maps.all():
            if img.evaluate("e=>e.naturalWidth===256&&e.naturalHeight===256"):
                box=img.locator('xpath=../../..').bounding_box()
                break
        assert box
        frame.get_by_text('+',exact=True).filter(visible=True).first.click()
        frame.get_by_text('130%',exact=True).filter(visible=True).first.wait_for()
        assert zooms.count()==3
        frame.get_by_text('맵 초기화',exact=True).filter(visible=True).first.click()
        assert zooms.count()==4
        mark('four independent native map camera modes and zoom/reset status')
''')
needle="        mark('141 exact sources, current-source diagram and single editor cleanup')"
s=replace(s,needle,needle+'''
        # Explicit stop while a newly selected report is preparing; no forced iframe removal
        # may be represented as a successful managed shutdown.
        page.locator('.side-nav [data-nav="lab-page"]').click()
        choose('100000','1000')
        click('Report 추가')
        frame.get_by_text('Report-24',exact=True).filter(visible=True).last.click()
        page.locator('#wasm-stop').click()
        page.get_by_text('세션 종료 · 작업 정리 완료',exact=True).wait_for(timeout=30000)
        assert page.locator('#wasm-host iframe').count()==0
        page.locator('#wasm-restart').click()
        wait(r'검색 720 / 생성',True)
        wait(r'열린 Report 0 / 생성된 세션 0',True)
        page.locator('#wasm-stop').click()
        page.get_by_text('세션 종료 · 작업 정리 완료',exact=True).wait_for(timeout=30000)
        assert page.locator('#wasm-host iframe').count()==0
        mark('actual graceful report/preview shutdown and clean restart without a second iframe')
''')
s=s.replace('INTEGRATED91_PASS','INTEGRATED92_PASS')
p.write_text(s)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration91','/tmp/integration92').replace('/tmp/site91','/tmp/site92').replace('/tmp/mms91.zip','/tmp/mms92.zip').replace('HTTP91_INTEGRATED_PASS','HTTP92_INTEGRATED_PASS'))
for directory,out in [(root,Path('/tmp/mms92.zip')),(integration,Path('/tmp/integration92.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH92_PASS',flush=True)
