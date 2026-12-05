from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
def edit(file,old,new):
 p=root/file
 s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==1,(file,old[:120],s.count(old))
 p.write_text(s.replace(old,new),encoding='utf-8')
testfile='verification/CoreTests/RefreshAndSelectionTests.cs'
test=Path(__file__).with_name('reentrant-tests.txt').read_text()
if '--baseline-nested' in sys.argv:
 edit(testfile,'        var state = new AnalysisState(1000);', '''        var nestedTasks108 = ResourceCleanup.RunAllAsync(
            () => Task.WhenAll(Task.FromException(new InvalidOperationException("nested-alpha")),
                Task.FromException(new ArgumentException("nested-beta"))),
            () => Task.FromException(new InvalidOperationException("separate-gamma")));
        bool nestedFaults108 = false;
        try { await nestedTasks108; }
        catch (AggregateException nestedError108)
        {
            nestedFaults108 = nestedError108.Flatten().InnerExceptions.Select(x => x.Message)
                .OrderBy(x => x).SequenceEqual(new[] { "nested-alpha", "nested-beta", "separate-gamma" });
        }
        Assert(nestedFaults108, "CORE108_EXPECTED_NESTED_BASELINE_FAILURE: nested WhenAll faults must not be lost");
        Console.WriteLine("CORE108_NESTED_RESOURCE_FAULTS_PASS");
        var state = new AnalysisState(1000);''')
 sys.exit(0)
edit(testfile,'        var state = new AnalysisState(1000);',test+'\n        var state = new AnalysisState(1000);')
if '--baseline' in sys.argv:
 sys.exit(0)
edit(testfile,'        Console.WriteLine("CORE108_REENTRANT_CLOSE_PASS");', '''        Console.WriteLine("CORE108_REENTRANT_CLOSE_PASS");
        // Verify the reusable operation gate independently of the Report owner.
        Task slot108 = null, inner108 = null;
        int invoke108 = 0;
        var gate108 = Gate();
        Task original108 = ResourceCleanup.RunOnceAsync(ref slot108, async () =>
        {
            invoke108++;
            inner108 = ResourceCleanup.RunOnceAsync(ref slot108, () => throw new Exception("duplicate invocation"));
            await gate108.Task;
            throw new AggregateException(new InvalidOperationException("first"), new ArgumentException("second"));
        });
        Assert(ReferenceEquals(original108, inner108) && invoke108 == 1 && !original108.IsCompleted,
            "The close gate must publish before executing the operation");
        gate108.TrySetResult(true);
        bool aggregate108 = false;
        try { await original108.WaitAsync(TimeSpan.FromSeconds(5)); }
        catch (AggregateException gateError108)
        {
            aggregate108 = gateError108.Flatten().InnerExceptions.Select(x => x.Message).OrderBy(x => x).SequenceEqual(new[] { "first", "second" });
        }
        Assert(aggregate108 && ReferenceEquals(original108, ResourceCleanup.RunOnceAsync(ref slot108, () => Task.CompletedTask)),
            "The gate must preserve every failure and remain idempotent");
        Task canceled108 = null;
        using var source108 = new CancellationTokenSource();
        source108.Cancel();
        var cancellation108 = ResourceCleanup.RunOnceAsync(ref canceled108, () => Task.FromCanceled(source108.Token));
        bool token108 = false;
        try { await cancellation108; }
        catch (OperationCanceledException cancelError108) { token108 = cancelError108.CancellationToken == source108.Token; }
        Assert(cancellation108.IsCanceled && token108, "Cancellation status and token must be preserved");
        Task synchronous108 = null;
        var immediate108 = ResourceCleanup.RunOnceAsync(ref synchronous108, () => throw new InvalidOperationException("synchronous failure"));
        bool syncFault108 = false;
        try { await immediate108; }
        catch (InvalidOperationException syncError108) { syncFault108 = syncError108.Message == "synchronous failure"; }
        Assert(syncFault108 && immediate108.IsFaulted, "Synchronous invocation failure must become the shared faulted task");
        Task multiple108 = null;
        Task multiFault108 = ResourceCleanup.RunOnceAsync(ref multiple108, () => Task.WhenAll(
            Task.FromException(new InvalidOperationException("alpha")),
            Task.FromException(new ArgumentException("beta"))));
        try { await multiFault108; } catch (Exception) { }
        Assert(multiFault108.IsFaulted && multiFault108.Exception.Flatten().InnerExceptions
            .Select(x => x.Message).OrderBy(x => x).SequenceEqual(new[] { "alpha", "beta" }),
            "Shared close must preserve all faults of an actual WhenAll task");
        Task faultedCancellationSlot108 = null;
        Task faultedCancellation108 = ResourceCleanup.RunOnceAsync(ref faultedCancellationSlot108,
            () => Task.FromException(new OperationCanceledException(source108.Token)));
        try { await faultedCancellation108; } catch (OperationCanceledException) { }
        Assert(faultedCancellation108.IsFaulted && !faultedCancellation108.IsCanceled,
            "Faulted operation containing OCE must not be reclassified as canceled");
        Console.WriteLine("CORE108_MULTIPLE_TASK_FAULTS_PASS");
        var nestedTasks108 = ResourceCleanup.RunAllAsync(
            () => Task.WhenAll(Task.FromException(new InvalidOperationException("nested-alpha")),
                Task.FromException(new ArgumentException("nested-beta"))),
            () => Task.FromException(new InvalidOperationException("separate-gamma")));
        bool nestedFaults108 = false;
        try { await nestedTasks108; }
        catch (AggregateException nestedError108)
        {
            nestedFaults108 = nestedError108.Flatten().InnerExceptions.Select(x => x.Message)
                .OrderBy(x => x).SequenceEqual(new[] { "nested-alpha", "nested-beta", "separate-gamma" });
        }
        Assert(nestedFaults108, "CORE108_EXPECTED_NESTED_BASELINE_FAILURE: nested WhenAll faults must not be lost");
        Console.WriteLine("CORE108_NESTED_RESOURCE_FAULTS_PASS");
        Console.WriteLine("CORE108_SHARED_GATE_PASS");
''')
edit('projects/Demo.Web.Core/ResourceCleanup.cs','        public static async Task RunAllAsync(params Func<Task>[] actions)', '''        // UI-context callers only. Publish the shared task before invoking any
        // cancellation, disposal, or notification callback that may reenter.
        public static Task RunOnceAsync(ref Task slot, Func<Task> action)
        {
            if (slot != null) return slot;
            var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            slot = completion.Task;
            _ = CompleteOnceAsync(action, completion);
            return completion.Task;
        }

        private static async Task CompleteOnceAsync(Func<Task> action, TaskCompletionSource<bool> completion)
        {
            Task operation = null;
            try
            {
                operation = action();
                await operation;
                completion.TrySetResult(true);
            }
            catch (Exception error)
            {
                // Await alone exposes only one fault from a multi-fault Task.
                if (operation?.IsFaulted == true)
                    completion.TrySetException(operation.Exception.InnerExceptions);
                else if (error is OperationCanceledException canceled)
                    completion.TrySetCanceled(canceled.CancellationToken);
                else
                    completion.TrySetException(error);
            }
        }

        public static async Task RunAllAsync(params Func<Task>[] actions)''')
edit('projects/Demo.Web.Core/ResourceCleanup.cs','        private static async Task InvokeAsync(Func<Task> action) => await action();', '''        private static Task InvokeAsync(Func<Task> action)
        {
            try
            {
                return action() ?? Task.FromException(new InvalidOperationException("A resource close returned no task."));
            }
            catch (OperationCanceledException error)
            {
                var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
                completion.TrySetCanceled(error.CancellationToken);
                return completion.Task;
            }
            catch (Exception error)
            {
                return Task.FromException(error);
            }
        }''')
edit('projects/Demo.Web.Core/ReportRefreshOwner.cs','''            return _close = ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(Stop),
                () => pending);''','''            return ResourceCleanup.RunOnceAsync(ref _close, () => ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(Stop),
                () => pending));''')
edit('projects/MmsWebLab/ReportSession.cs','return _closeTask = CloseCoreAsync();','return ResourceCleanup.RunOnceAsync(ref _closeTask, CloseCoreAsync);')
edit('projects/MmsWebLab/DeferredReportSession.cs','_closing = CloseCoreAsync();','return ResourceCleanup.RunOnceAsync(ref _closing, CloseCoreAsync);')
edit('projects/Demo.Web.Imaging/ThumbnailImageStore.cs','return _closeTask = CloseCoreAsync();','return ResourceCleanup.RunOnceAsync(ref _closeTask, CloseCoreAsync);')
edit('projects/MmsWebLab/BrowserReportExportService.cs','        private bool _disposed;','        private bool _disposed;\n        private Task _close;')
edit('projects/MmsWebLab/BrowserReportExportService.cs','''            return ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(Dispose),
                () => task ?? Task.CompletedTask);''','''            return ResourceCleanup.RunOnceAsync(ref _close, () => ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(Dispose),
                () => task ?? Task.CompletedTask));''')
edit('projects/Demo.Web.Visualization/WaferMapViewModel.cs','        private Task _fieldTasks;','        private Task _fieldTasks;\n        private Task _close;')
edit('projects/Demo.Web.Visualization/WaferMapViewModel.cs','''        public Task CloseAsync() => ResourceCleanup.RunAllAsync(
            () => ResourceCleanup.Run(Dispose),
            () => _fieldTasks ?? Task.CompletedTask);''','''        public Task CloseAsync() => ResourceCleanup.RunOnceAsync(ref _close, () => ResourceCleanup.RunAllAsync(
            () => ResourceCleanup.Run(Dispose),
            () => _fieldTasks ?? Task.CompletedTask));''')
edit('verification/build_candidate.sh','CANDIDATE107_BUILD_PASS','CANDIDATE108_BUILD_PASS')
p=root/'projects/MmsWebLab.Browser/wwwroot/index.html'
s=p.read_text(); assert s.count('107-r2-candidate')==3
p.write_text(s.replace('107-r2-candidate','108-r3-candidate'))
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
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'107-r2-candidate',b'108-r3-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
 s=p.read_text().replace('/tmp/integration107','/tmp/integration108').replace('/tmp/site107','/tmp/site108').replace('/tmp/mms107.zip','/tmp/mms108.zip').replace('INTEGRATED107_PASS','INTEGRATED108_PASS')
 p.write_text(s)
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms108.zip')),(integration,Path('/tmp/integration108.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH108_PASS',flush=True)
