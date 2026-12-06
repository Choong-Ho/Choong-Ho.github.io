from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
baseline='--baseline' in sys.argv
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:150],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
if not baseline:
 f='projects/Demo.Web.Core/ResourceCleanup.cs'
 edit(f,'        public static void DisposeAll(IEnumerable<IDisposable> resources)', '''        // Dispatch each independent subscriber even when another subscriber fails.
        // Preserve all leaf failures and the original registration order.
        public static void RunNotifications(Action notifications)
        {
            if (notifications == null) return;
            var handlers = notifications.GetInvocationList();
            List<Exception> errors = null;
            foreach (Action handler in handlers)
            {
                try { handler(); }
                catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
            }
            ThrowIfFailed(errors);
        }

        public static void DisposeAll(IEnumerable<IDisposable> resources)''')
 f='projects/Demo.Web.Imaging/ThumbnailImageStore.cs'
 edit(f,'''                _httpMode = value;
                RefreshMode();
                TransportChanged?.Invoke();''','''                _httpMode = value;
                ResourceCleanup.RunAll(RefreshMode, () => ResourceCleanup.RunNotifications(TransportChanged));''')
 edit(f,'actions.Add(() => ModeChanged?.Invoke());','actions.Add(() => ResourceCleanup.RunNotifications(ModeChanged));')
 # Closed owners must not mutate state or dispatch stale notifications.
 for name in ['_size','_delay','_httpMode']:
  edit(f,'                if ('+name+' == value)','                VerifyAccess();\n                if (_closed || '+name+' == value)')
 edit(f,'''        public void Retry()
        {
            _cache.Clear();''','''        public void Retry()
        {
            VerifyAccess();
            if (_closed) return;
            _cache.Clear();''')
 f='projects/MmsWebLab/ReportSession.cs'
 edit(f,'''            _maps.SetActive(active);
            _store.SetActive(active);
            _chartModule.Plot.SetActive(active);
            foreach (var map in Maps)
            {
                map.SetActive(active);
            }''','''            // Each module owns a distinct resource boundary. Failure in one
            // must not leave the other modules in the old activation state.
            ResourceCleanup.RunAll(
                () => _maps.SetActive(active),
                () => _store.SetActive(active),
                () => _chartModule.Plot.SetActive(active),
                () => Map.SetActive(active), () => MapB.SetActive(active),
                () => DieMap.SetActive(active), () => DieMapB.SetActive(active));''')
 f='projects/MmsWebLab/DeferredReportSession.cs'
 edit(f,'''                _pending?.Cancel();
                Report?.SetActive(false);
                _failed = false;''','''                _failed = false;
                ResourceCleanup.RunAll(() => _pending?.Cancel(), () => Report?.SetActive(false));''')
 f='projects/MmsWebLab/OriginalImageViewModel.cs'
 edit(f,'''            _pending?.Cancel();
            var request = new CancellationTokenSource();
            _pending = request;
            var token = request.Token;
            bool http = _store.HttpMode;
            _index = (_index + delta + _rows.Count) % _rows.Count;
            OnPropertyChanged(nameof(Label));
            Image = null;
            try
            {
                BitmapSource image''','''            var previous = _pending;
            var request = new CancellationTokenSource();
            _pending = request;
            var token = request.Token;
            try
            {
                // Publish this request before cancellation and notification
                // callbacks can reenter, and always dispose it on failure.
                previous?.Cancel();
                if (IsDisposed || !ReferenceEquals(_pending, request) || _rows.Count == 0) return;
                token.ThrowIfCancellationRequested();
                bool http = _store.HttpMode;
                _index = (_index + delta + _rows.Count) % _rows.Count;
                OnPropertyChanged(nameof(Label));
                if (IsDisposed || !ReferenceEquals(_pending, request)) return;
                Image = null;
                if (IsDisposed || !ReferenceEquals(_pending, request)) return;
                BitmapSource image''')
 edit(f,'''            pending?.Cancel();
            Image = null;
            _cache.Clear();
            _rows.Clear();''','''            ResourceCleanup.RunAll(
                () => pending?.Cancel(),
                () => Image = null,
                _cache.Clear,
                _rows.Clear);''')
 f='projects/Demo.Web.Visualization/MapView.xaml.cs'
 edit(f,'private static readonly Brush LabelBackground =','private readonly Brush _labelBackground =')
 edit(f,'Background = LabelBackground,','Background = _labelBackground,')
 # Clear local value when removing our own label, not on native unload traversal.
 edit(f,'                Labels.Children.Clear();','                TrimLabels(0);',2)
 edit(f,'''            while (Labels.Children.Count > index)
            {
                Labels.Children.RemoveAt(Labels.Children.Count - 1);
            }''','''            TrimLabels(index);''')
 edit(f,'        private void AddLabel(IndependentDemo.Core.MapPosition position, double value, string format,','''        private void TrimLabels(int count)
        {
            while (Labels.Children.Count > count)
            {
                int last = Labels.Children.Count - 1;
                // This is an explicitly owned, discarded label, not an
                // arbitrary descendant or an element being unloaded.
                var badge = (Border)Labels.Children[last];
                badge.Background = null;
                Labels.Children.RemoveAt(last);
            }
        }

        private void AddLabel(IndependentDemo.Core.MapPosition position, double value, string format,''')
 edit('projects/MmsWebLab.Browser/wwwroot/index.html','112-r2-candidate','113-r2-candidate',3)
 q=root/'verification/RuntimePatch/Program.cs'
 q.write_text(q.read_text()+Path(__file__).with_name('runtime-patch.txt').read_text())
 edit('verification/build_candidate.sh','CANDIDATE112R2_BUILD_PASS','CANDIDATE113R2_BUILD_PASS')
if '--probe' in sys.argv:
 f='projects/MmsWebLab/ReportLifetimeDiagnostics.cs'
 edit(f,'        public static int RetainedRasterBytes()',Path(__file__).with_name('probe.txt').read_text()+'\n        public static int RetainedRasterBytes()')
 f='projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
 edit(f,'        [JSExport]\n        public static int RetainedRasterBytes()', '''        [JSExport]
        public static Task<string> ProbeNotification113() =>
            ReportLifetimeDiagnostics.ProbeNotification113();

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
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'112-r2-candidate',b'113-r2-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED112_PASS','INTEGRATED113_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH113_PASS',flush=True)
