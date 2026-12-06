from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
baseline='--baseline' in sys.argv
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:150],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
def region(file,start,end,new):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(start)==1 and s.count(end)==1,(file,start,end)
 a=s.index(start);b=s.index(end,a);p.write_text(s[:a]+new+s[b:],encoding='utf-8')
if not baseline:
 f='projects/Demo.Web.Core/TabLifetime.cs'
 region(f,'        private async Task ExecuteResultAsync<TResult>','        public Task CloseAsync()', '''        private async Task ExecuteResultAsync<TResult>(Func<CancellationToken, Task<TResult>> operation, TaskCompletionSource<TResult> completion, Action<Task<TResult>> registered)
        {
            Task<TResult> task = null;
            try
            {
                // The owner may publish the already tracked task and register
                // its first consumer before any operation callback is invoked.
                registered?.Invoke(completion.Task);
                task = operation(_stop.Token);
                completion.TrySetResult(await task);
            }
            catch (Exception error)
            {
                CompleteFailure(completion, task, error);
            }
            finally
            {
                _jobs.Remove(completion.Task);
            }
        }

        private async Task ExecuteAsync(Func<CancellationToken, Task> operation, TaskCompletionSource<bool> completion)
        {
            Task task = null;
            try
            {
                task = operation(_stop.Token);
                await task;
                completion.TrySetResult(true);
            }
            catch (Exception error)
            {
                CompleteFailure(completion, task, error);
            }
            finally
            {
                _jobs.Remove(completion.Task);
            }
        }

        private static void CompleteFailure<TResult>(TaskCompletionSource<TResult> completion, Task task, Exception error)
        {
            // Await may expose only one exception, including a faulted OCE.
            if (task?.IsFaulted == true)
                completion.TrySetException(task.Exception.InnerExceptions);
            else if (error is OperationCanceledException canceled)
                completion.TrySetCanceled(canceled.CancellationToken);
            else
                completion.TrySetException(error);
        }

''')
 edit(f,'''            catch (OperationCanceledException)
            {
            }
            catch (Exception ex)''','''            catch (OperationCanceledException) when (all.IsCanceled)
            {
                // Actual cooperative cancellation is expected during close.
            }
            catch (Exception ex)''')
 edit(f,'''            _stop.Dispose();
            if (errors == null)''','''            try { _stop.Dispose(); }
            catch (Exception ex) { (errors ??= new List<Exception>()).Add(ex); }
            if (errors == null)''')
 edit(f,'public Task<TResult> Run<TResult>(Func<CancellationToken, Task<TResult>> operation)','public Task<TResult> Run<TResult>(Func<CancellationToken, Task<TResult>> operation, Action<Task<TResult>> registered = null)')
 edit(f,'_ = ExecuteResultAsync(operation, completion);','_ = ExecuteResultAsync(operation, completion, registered);')
 f='projects/Demo.Web.Imaging/ThumbnailImageStore.cs'
 edit(f,'using System.Threading;','using System.Runtime.ExceptionServices;\nusing System.Threading;')
 edit(f,'''                    _pending.Remove(item.Key);
                    item.Request.Stop.Cancel();
                }
            }
            ModeChanged?.Invoke();
            NotifyChanged();''','''                    _pending.Remove(item.Key);
                }
            }
            // A failing cancellation callback cannot prevent other requests
            // from being canceled or the view from receiving its mode change.
            var actions = new List<Action>();
            if (cancelled != null)
            {
                foreach (var item in cancelled)
                {
                    actions.Add(item.Request.Stop.Cancel);
                }
            }
            actions.Add(() => ModeChanged?.Invoke());
            actions.Add(NotifyChanged);
            ResourceCleanup.RunAll(actions.ToArray());''')
 edit(f,'''                pending.Task = _lifetime.Run<ImageFetchResult>(_ => LoadAsync(row, size, http, delay, pending.Stop.Token));
            }
            else
            {
                Hits++;
            }''','''                // Publish the already tracked load and its first consumer
                // without allocating a second start gate or delaying the load.
                Task<ImageFetchResult> first = null;
                var load = _lifetime.Run<ImageFetchResult>(
                    _ => LoadAsync(row, size, http, delay, pending.Stop.Token),
                    shared =>
                    {
                        pending.Task = shared;
                        first = _lifetime.Run<ImageFetchResult>(_ => ReadPendingAsync(key, pending, token));
                    });
                if (first != null)
                {
                    return first;
                }

                // Registration itself failed before the first consumer owned
                // the request. No load has been started in that case.
                _pending.Remove(key);
                pending.Stop.Dispose();
                return load;
            }
            else
            {
                Hits++;
            }''')
 region(f,'            pending.Readers++;\n','        private async Task<ImageFetchResult> LoadAsync', '''            pending.Readers++;
            ImageFetchResult result = default;
            Exception failure = null;
            try
            {
                result = await pending.Task.WaitAsync(token);
                token.ThrowIfCancellationRequested();
                pending.Stop.Token.ThrowIfCancellationRequested();
                if (!key.Original && _active && !_closed && result.Status == ImageFetchStatus.Loaded)
                {
                    _cache.GetOrAdd((key.Id, key.Size, key.Http), result.Image, result.EstimatedDecodedBytes);
                }
            }
            catch (Exception error)
            {
                failure = pending.Task.IsFaulted ? pending.Task.Exception : error;
            }

            if (--pending.Readers == 0)
            {
                if (_pending.TryGetValue(key, out var current) && ReferenceEquals(current, pending))
                {
                    _pending.Remove(key);
                }

                // Even if cancellation throws, wait for the shared load and
                // release its CTS. Keep the original read failure as well.
                try
                {
                    if (pending.Task.IsCompleted)
                    {
                        await FinishAsync(pending);
                    }
                    else
                    {
                        await ResourceCleanup.CompleteAfterAsync(
                            ResourceCleanup.Run(pending.Stop.Cancel),
                            () => FinishAsync(pending));
                    }
                }
                catch (Exception error)
                {
                    failure = CombineFailures(failure, error);
                }
            }

            try { NotifyChanged(); }
            catch (Exception error) { failure = CombineFailures(failure, error); }
            if (failure != null)
                ExceptionDispatchInfo.Capture(failure).Throw();
            return result;
        }

        private static Exception CombineFailures(Exception first, Exception second)
        {
            if (first == null) return second;
            // Keep independent faults without duplicating the same leaf seen
            // by both a consumer and its shared load.
            try
            {
                ResourceCleanup.RunAll(() => throw first, () => throw second);
            }
            catch (AggregateException error)
            {
                return error;
            }
            return first;
        }

        private static async Task FinishAsync(Pending pending)
        {
            try
            {
                await pending.Task;
            }
            catch (OperationCanceledException) when (pending.Task.IsCanceled)
            {
            }
            catch (Exception) when (pending.Task.IsFaulted)
            {
                throw pending.Task.Exception;
            }
            finally
            {
                pending.Stop.Dispose();
            }
        }

''')
 f='projects/MmsWebLab/OwnedChildWindow.cs'
 edit(f,'using System.Windows;','using System.Windows;\nusing IndependentDemo.Core;')
 region(f,'            if (_disposed || _window != null)','            _window = window;', '''            if (_disposed || _window != null)
            {
                ResourceCleanup.RunAll(
                    () => throw new InvalidOperationException("Window owner is unavailable."),
                    () => detach?.Invoke(), () => ClearWindow(window), model.Dispose);
                return;
            }

''')
 edit(f,'''            catch
            {
                Release(false);
                throw;
            }''','''            catch (Exception error)
            {
                try { Release(false); }
                catch (Exception cleanup) { throw new AggregateException(error, cleanup); }
                throw;
            }''')
 region(f,'            try\n            {\n                detach?.Invoke();','        public void Dispose()', '''            ResourceCleanup.RunAll(
                () =>
                {
                    detach?.Invoke();
                    if (completed && !_disposed) callback?.Invoke();
                },
                () => ClearWindow(window),
                model.Dispose);
        }

        private static void ClearWindow(ChildWindow window) =>
            ResourceCleanup.RunAll(() => window.DataContext = null, () => window.Content = null);

''')
 edit(f,'''            try
            {
                Close();
            }
            finally
            {
                Release(false);
            }''','''            ResourceCleanup.RunAll(Close, () => Release(false));''')
 f='projects/MmsWebLab/CommonDialogService.cs'
 edit(f,'''            catch
            {
                model.Dispose();
                throw;
            }''','''            catch (Exception error)
            {
                try { model.Dispose(); }
                catch (Exception cleanup) { throw new AggregateException(error, cleanup); }
                throw;
            }''')
 f='projects/MmsWebLab/OriginalImageService.cs'
 edit(f,'using System.Collections.Generic;','using System;\nusing System.Collections.Generic;')
 edit(f,'''            catch
            {
                model.Dispose();
                throw;
            }''','''            catch (Exception error)
            {
                try { model.Dispose(); }
                catch (Exception cleanup) { throw new AggregateException(error, cleanup); }
                throw;
            }''')
 edit('projects/MmsWebLab.Browser/wwwroot/index.html','111-r1-candidate','112-r2-candidate',3)
 edit('verification/build_candidate.sh','CANDIDATE111_BUILD_PASS','CANDIDATE112R2_BUILD_PASS')
# The same regression is compiled against baseline and candidate, not a mock of the lifetime.
f='verification/CoreTests/Program.cs'
edit(f,'        await RefreshAndSelectionTests.RunAsync();','        await RefreshAndSelectionTests.RunAsync();\n        await Lifetime112Tests.RunAsync();')
(root/'verification/CoreTests/Lifetime112Tests.cs').write_text(Path(__file__).with_name('Lifetime112Tests.cs').read_text(),encoding='utf-8')
if '--probe' in sys.argv:
 f='projects/MmsWebLab/ReportLifetimeDiagnostics.cs'
 edit(f,'        public static int RetainedRasterBytes()',Path(__file__).with_name('probe.txt').read_text()+'\n        public static int RetainedRasterBytes()')
 f='projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
 edit(f,'        [JSExport]\n        public static int RetainedRasterBytes()', '''        [JSExport]
        public static Task<string> ProbeOwnedResources112() =>
            ReportLifetimeDiagnostics.ProbeOwnedResources112();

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
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'111-r1-candidate',b'112-r2-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED111_PASS','INTEGRATED112_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH112_PASS',flush=True)
