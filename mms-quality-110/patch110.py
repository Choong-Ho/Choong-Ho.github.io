from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:150],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
test='verification/CoreTests/RefreshAndSelectionTests.cs'
anchor='        var state = new AnalysisState(1000);'
edit(test,anchor,Path(__file__).with_name('direct-test.txt').read_text()+'\n'+anchor)
if '--baseline' in sys.argv:sys.exit(0)
edit(test,anchor,Path(__file__).with_name('gate-test.txt').read_text()+'\n'+anchor)
f='projects/Demo.Web.Core/ResourceCleanup.cs'
p=root/f;s=p.read_text();assert s.rstrip().endswith('}')
p.write_text(s.rstrip()[:-1]+Path(__file__).with_name('gate.txt').read_text()+'\n}\n')
edit(f,'        public static async Task RunAllAsync(','''        // A direct Dispose can reenter CloseAsync before it has finished
        // registering the resource drains. Wait for that synchronous owner,
        // then start the remaining drain even when disposal failed.
        public static async Task CompleteAfterAsync(Task first, Func<Task> next)
        {
            try { await first; }
            catch (Exception) { /* AwaitAllAsync below reports the original fault. */ }
            await AwaitAllAsync(new[] { first, InvokeAsync(next) });
        }

        public static async Task RunAllAsync(''')
edit(f,'''                throw new AggregateException("One or more owned resources failed to close.", errors);''','''                // The same owned exception may be visible through direct
                // Dispose and its shared async completion. Deduplicate only
                // reference-identical leaves; retain all independent failures.
                var unique = new HashSet<Exception>(System.Collections.Generic.ReferenceEqualityComparer.Instance);
                var leaves = new List<Exception>();
                foreach (var error in errors)
                {
                    IEnumerable<Exception> candidates = error is AggregateException aggregate ?
                        aggregate.Flatten().InnerExceptions : new[] { error };
                    foreach (var candidate in candidates)
                        if (unique.Add(candidate)) leaves.Add(candidate);
                }
                throw new AggregateException("One or more owned resources failed to close.", leaves);''')
f='projects/Demo.Web.Core/ReportRefreshOwner.cs'
edit(f,'        private bool _notifying;','        private bool _notifying;\n        private readonly SynchronousDisposal _stop = new SynchronousDisposal();')
edit(f,'''        public void Stop()
        {
            if (IsClosed) return;''','''        public void Stop() => _stop.Run(StopCore);

        private void StopCore()
        {''')
edit(f,'() => ResourceCleanup.Run(Stop),','() => _stop.RunAsync(StopCore),')
f='projects/Demo.Web.Foundation/LifetimeViewModel.cs'
edit(f,'using System.Threading;\n','')
edit(f,'        private int _disposed;','        private readonly SynchronousDisposal _disposal = new SynchronousDisposal();')
edit(f,'public bool IsDisposed => Volatile.Read(ref _disposed) != 0;','public bool IsDisposed => _disposal.IsStarted;')
edit(f,'''        public void Dispose()
        {
            if (Interlocked.Exchange(ref _disposed, 1) != 0)
            {
                return;
            }

            ResourceCleanup.RunAll(Subscriptions.Dispose, DisposeManagedObjects, ClearPropertyChangedHandlers);
        }''','''        public void Dispose() => _disposal.Run(DisposeCore);

        protected Task DisposeAndWaitAsync() => _disposal.RunAsync(DisposeCore);

        private void DisposeCore() =>
            ResourceCleanup.RunAll(Subscriptions.Dispose, DisposeManagedObjects, ClearPropertyChangedHandlers);''')
f='projects/Demo.Web.Foundation/TabItemContentViewModel.cs'
edit(f,'''        public virtual Task CloseAsync()
        {
            Dispose();
            return Task.CompletedTask;
        }''','''        public virtual Task CloseAsync() => DisposeAndWaitAsync();''')
f='projects/MmsWebLab/ReportSession.cs'
edit(f,'''            await ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(Dispose),
                () => _resourceCloseTask ?? Task.CompletedTask);''','''            await ResourceCleanup.CompleteAfterAsync(DisposeAndWaitAsync(),
                () => _resourceCloseTask ?? Task.CompletedTask);''')
f='projects/MmsWebLab/DeferredReportSession.cs'
edit(f,'''            await ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(Dispose),
                () => _loading ?? Task.CompletedTask,
                () => _reportClose ?? Task.CompletedTask);''','''            var loading = _loading ?? Task.CompletedTask;
            await ResourceCleanup.CompleteAfterAsync(DisposeAndWaitAsync(),
                () => ResourceCleanup.RunAllAsync(() => loading,
                    () => _reportClose ?? Task.CompletedTask));''')
f='projects/Demo.Web.Visualization/WaferMapViewModel.cs'
edit(f,'''public Task CloseAsync() => ResourceCleanup.RunOnceAsync(ref _close, () => ResourceCleanup.RunAllAsync(
            () => ResourceCleanup.Run(Dispose),
            () => _fieldTasks ?? Task.CompletedTask));''','''public Task CloseAsync() => ResourceCleanup.RunOnceAsync(ref _close, () => ResourceCleanup.CompleteAfterAsync(
            DisposeAndWaitAsync(), () => _fieldTasks ?? Task.CompletedTask));''')
f='projects/MmsWebLab/BrowserReportExportService.cs'
edit(f,'        private bool _disposed;','        private readonly SynchronousDisposal _disposal = new SynchronousDisposal();')
edit(f,'if (_disposed)','if (_disposal.IsStarted)',2)
edit(f,'() => ResourceCleanup.Run(Dispose),','() => _disposal.RunAsync(DisposeCore),')
edit(f,'''        public void Dispose()
        {
            if (_disposal.IsStarted)
            {
                return;
            }

            _disposed = true;
            _pending?.Cancel();
        }''','''        public void Dispose() => _disposal.Run(DisposeCore);

        private void DisposeCore() => _pending?.Cancel();''')
for f in ['projects/MmsWebLab/App.xaml.cs','projects/MmsWebLab/AnalysisWorkspaceViewModel.cs']:
 s=(root/f).read_text()
 edit(f,'public Task ShutdownAsync() => _shutdown ??= ShutdownCoreAsync();','public Task ShutdownAsync() => IndependentDemo.Core.ResourceCleanup.RunOnceAsync(ref _shutdown, ShutdownCoreAsync);')
# Preserve synchronous release exceptions and avoid duplicate reports on direct
# shutdown. Existing async task identity is unchanged for normal closes.
# Upstream OpenSilver 3.3.3 ImageManager.ProcessLoadEvent/ProcessErrorEvent
# and ResizeObserver.OnSizeChangedCallback return void. Use the already
# verified synchronous void bridge for these three specific call sites.
f='patch_input_bridge.py'
edit(f,'''Other callbacks retain original return contract.''','''Image load/error and ResizeObserver listeners are also void in 3.3.3.
Other callbacks retain original return contract.''')
edit(f,'''    for before,after in changes:''','''    changes += [
        ('loadCallback(id);', 'loadCallback.withoutReturnValue(id);'),
        ('errorCallback(id);', 'errorCallback.withoutReturnValue(id);'),
        ('onresizeCallback(id, entry.contentRect.width, entry.contentRect.height);',
         'onresizeCallback.withoutReturnValue(id, entry.contentRect.width, entry.contentRect.height);')]
    for before,after in changes:''')
edit(f,"print('VOID_INPUT_BRIDGE_PATCH_APPLIED',flush=True)","print('VOID_INPUT_BRIDGE_PATCH_APPLIED',flush=True)\n    print('VOID_IMAGE_RESIZE_BRIDGE110_PASS',flush=True)")

edit('projects/MmsWebLab.Browser/wwwroot/index.html','109-r2-candidate','110-r2-candidate',3)
edit('verification/build_candidate.sh','CANDIDATE109_BUILD_PASS','CANDIDATE110_BUILD_PASS')
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z: data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
 if v.get('source')!='web':continue
 for ref in v['refs']:
  lines=(root/'projects'/ref['file']).read_text().splitlines()
  if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
  matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  assert len(matches)==1,ref
  ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'109-r2-candidate',b'110-r2-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
 s=p.read_text().replace('/tmp/integration109','/tmp/integration110').replace('/tmp/site109','/tmp/site110').replace('/tmp/mms109.zip','/tmp/mms110.zip').replace('INTEGRATED109_PASS','INTEGRATED110_PASS')
 p.write_text(s)
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH110_PASS',flush=True)
