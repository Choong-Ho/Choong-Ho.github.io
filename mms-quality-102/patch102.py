from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def replace(s,old,new):
    assert s.count(old)==1,(old[:160],s.count(old))
    return s.replace(old,new)
def edit(rel,old,new):
    p=projects/rel;p.write_text(replace(p.read_text(),old,new))

# Execute every independent cleanup even if earlier calls throw synchronously.
# Preserve all failures, including cancellation, instead of masking one in finally.
p=projects/'Demo.Web.Core/ResourceCleanup.cs'
p.write_text('''using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace IndependentDemo.Core
{
    public static class ResourceCleanup
    {
        #region Methods
        public static void RunAll(params Action[] actions)
        {
            List<Exception> errors = null;
            foreach (var action in actions)
            {
                try
                {
                    action();
                }
                catch (Exception error)
                {
                    (errors ??= new List<Exception>()).Add(error);
                }
            }
            ThrowIfFailed(errors);
        }

        public static void DisposeAll(IEnumerable<IDisposable> resources)
        {
            List<Exception> errors = null;
            foreach (var resource in resources)
            {
                try
                {
                    resource.Dispose();
                }
                catch (Exception error)
                {
                    (errors ??= new List<Exception>()).Add(error);
                }
            }
            ThrowIfFailed(errors);
        }

        public static Task Run(Action action)
        {
            try
            {
                action();
                return Task.CompletedTask;
            }
            catch (Exception error)
            {
                return Task.FromException(error);
            }
        }

        public static async Task RunAllAsync(params Func<Task>[] actions)
        {
            var tasks = new Task[actions.Length];
            for (int i = 0; i < actions.Length; i++)
            {
                tasks[i] = InvokeAsync(actions[i]);
            }

            try
            {
                await Task.WhenAll(tasks);
            }
            catch
            {
                var errors = new List<Exception>();
                foreach (var task in tasks)
                {
                    if (task.IsFaulted)
                    {
                        errors.AddRange(task.Exception.Flatten().InnerExceptions);
                    }
                    else if (task.IsCanceled)
                    {
                        errors.Add(new TaskCanceledException(task));
                    }
                }
                ThrowIfFailed(errors);
                throw;
            }
        }

        private static async Task InvokeAsync(Func<Task> action) => await action();

        private static void ThrowIfFailed(List<Exception> errors)
        {
            if (errors?.Count > 0)
            {
                throw new AggregateException("One or more owned resources failed to close.", errors);
            }
        }
        #endregion
    }
}
''')
edit('Demo.Web.Core/Demo.Web.Core.csproj','    <Compile Include="AnalysisInput.cs" />','    <Compile Include="AnalysisInput.cs" />\n    <Compile Include="ResourceCleanup.cs" />')
p=projects/'Demo.Web.Foundation/OwnedSubscriptions.cs'
p.write_text('''using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace IndependentDemo.Foundation
{
    // 등록 중에는 소유권만 관리한다. 실제 해제 콜백은 잠금 밖에서 실행한다.
    public sealed class OwnedSubscriptions : IDisposable
    {
        #region Fields
        private readonly object _gate = new object();
        private List<IDisposable> _resources = new List<IDisposable>();
        #endregion

        #region Methods
        public void Add(IDisposable resource)
        {
            ArgumentNullException.ThrowIfNull(resource);
            lock (_gate)
            {
                if (_resources != null)
                {
                    _resources.Add(resource);
                    return;
                }
            }
            // 이미 닫힌 소유자에게 늦게 전달된 자원은 즉시 해제한다.
            resource.Dispose();
        }

        public void Dispose()
        {
            List<IDisposable> resources;
            lock (_gate)
            {
                resources = _resources;
                _resources = null;
            }
            if (resources != null)
            {
                ResourceCleanup.DisposeAll(resources);
            }
        }
        #endregion
    }
}
''')
edit('Demo.Web.Foundation/Demo.Web.Foundation.csproj','    <Compile Include="LifetimeViewModel.cs" />','    <Compile Include="LifetimeViewModel.cs" />\n    <Compile Include="OwnedSubscriptions.cs" />')
rel='Demo.Web.Foundation/LifetimeViewModel.cs'
edit(rel,'using System.Reactive.Disposables;','using IndependentDemo.Core;')
edit(rel,'''        protected CompositeDisposable Subscriptions
        {
            get;
        } = new CompositeDisposable();''','''        protected OwnedSubscriptions Subscriptions
        {
            get;
        } = new OwnedSubscriptions();''')
edit(rel,'''            try
            {
                Subscriptions.Dispose();
            }
            finally
            {
                try
                {
                    DisposeManagedObjects();
                }
                finally
                {
                    ClearPropertyChangedHandlers();
                }
            }''','''            ResourceCleanup.RunAll(Subscriptions.Dispose, DisposeManagedObjects, ClearPropertyChangedHandlers);''')
# Actual Report ownership: synchronous exceptions cannot prevent later
# CloseAsync invocations, and Dispose failure cannot mask drain failure.
rel='MmsWebLab/ReportSession.cs'
edit(rel,'''            try
            {
                Dispose();
            }
            finally
            {
                if (_resourceCloseTask != null)
                {
                    await _resourceCloseTask;
                }
            }''','''            await ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(Dispose),
                () => _resourceCloseTask ?? Task.CompletedTask);''')
edit(rel,'''            _items.Release();
            _bus = null;
            // Dispose 직접 호출도 요청 취소 및 저장소 종료를 시작한다.
            // 정상 탭 제거 경로에서는 CloseAsync가 이 작업의 완료를 기다린다.
            _resourceCloseTask = Task.WhenAll(_maps.CloseAsync(), _store.CloseAsync(), _export.CloseAsync(),
                Map.CloseAsync(), MapB.CloseAsync(), DieMap.CloseAsync(), DieMapB.CloseAsync());''','''            _bus = null;
            // 모든 종료 호출을 독립적으로 시작한다. 한 자원의 동기 예외로
            // 다른 자원의 취소·drain이 생략되거나 앞선 예외가 가려지지 않는다.
            _resourceCloseTask = ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(_items.Release),
                _maps.CloseAsync, _store.CloseAsync, _export.CloseAsync,
                Map.CloseAsync, MapB.CloseAsync, DieMap.CloseAsync, DieMapB.CloseAsync);''')
rel='MmsWebLab/DeferredReportSession.cs'
edit(rel,'        private bool _failed;','        private bool _failed;\n        private bool _closingViaAsync;')
edit(rel,'''                _active = false;
                _pending?.Cancel();
                _closing = CloseCoreAsync();''','''                _active = false;
                _closingViaAsync = true;
                _closing = CloseCoreAsync();''')
edit(rel,'''            try
            {
                Dispose();
            }
            finally
            {
                // 한 종료 경로에서 오류가 발생해도 다른 준비/Report 작업의 종료까지 기다린다.
                await Task.WhenAll(_loading ?? Task.CompletedTask, _reportClose ?? Task.CompletedTask);
            }''','''            await ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(Dispose),
                () => _loading ?? Task.CompletedTask,
                () => _reportClose ?? Task.CompletedTask);''')
edit(rel,'''            _active = false;
            _pending?.Cancel();
            _createReport = null;
            var report = Report;
            if (report != null)
            {
                try
                {
                    Report = null;
                }
                finally
                {
                    _reportClose = report.CloseAsync();
                    // 직접 Dispose를 사용하더라도 종료 작업의 예외를 관찰한다.
                    _ = ObserveCloseAsync(_reportClose);
                }
            }''','''            _active = false;
            _createReport = null;
            var pending = _pending;
            var report = Report;
            ResourceCleanup.RunAll(
                () => pending?.Cancel(),
                () =>
                {
                    if (report == null)
                    {
                        return;
                    }

                    try
                    {
                        Report = null;
                    }
                    finally
                    {
                        _reportClose = ResourceCleanup.RunAllAsync(report.CloseAsync);
                        if (!_closingViaAsync)
                        {
                            _ = ObserveCloseAsync(_reportClose);
                        }
                    }
                });''')
# Even if cancellation callbacks fail, await the work that was running.
rel='MmsWebLab/ReportMapCoordinator.cs'
edit(rel,'''        public Task CloseAsync()
        {
            Dispose();
            return _refresh ?? Task.CompletedTask;
        }''','''        public Task CloseAsync() => ResourceCleanup.RunAllAsync(
            () => ResourceCleanup.Run(Dispose),
            () => _refresh ?? Task.CompletedTask);''')
rel='MmsWebLab/BrowserReportExportService.cs'
edit(rel,'''        public async Task CloseAsync()
        {
            var task = _pendingTask;
            Dispose();
            if (task != null)
            {
                await task;
            }
        }''','''        public Task CloseAsync()
        {
            var task = _pendingTask;
            return ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(Dispose),
                () => task ?? Task.CompletedTask);
        }''')
rel='Demo.Web.Visualization/WaferMapViewModel.cs'
edit(rel,'''        public Task CloseAsync()
        {
            Dispose();
            return _fieldTasks ?? Task.CompletedTask;
        }''','''        public Task CloseAsync() => ResourceCleanup.RunAllAsync(
            () => ResourceCleanup.Run(Dispose),
            () => _fieldTasks ?? Task.CompletedTask);''')
edit(rel,'''        public void Release()
        {
            CancelField();''','''        public void Release()
        {
            var baseSurface = _baseSurface;
            var selectionSurface = _selectionSurface;
            var previewSurface = _previewSurface;
            _baseSurface = _selectionSurface = _previewSurface = null;''')
edit(rel,'''            _baseSurface?.Dispose();
            _baseSurface = null;
            _selectionSurface?.Dispose();
            _selectionSurface = null;
            _previewSurface?.Dispose();
            _previewSurface = null;
            _selectionRaster = null;''','''            _selectionRaster = null;''')
edit(rel,'''            Image = SelectionImage = null;
            OnPropertyChanged(nameof(Image));
            OnPropertyChanged(nameof(SelectionImage));
        }

        protected override void DisposeManagedObjects() => Release();''','''            Image = SelectionImage = null;
            ResourceCleanup.RunAll(
                CancelField,
                () => baseSurface?.Dispose(),
                () => selectionSurface?.Dispose(),
                () => previewSurface?.Dispose(),
                () => OnPropertyChanged(nameof(Image)),
                () => OnPropertyChanged(nameof(SelectionImage)));
        }

        protected override void DisposeManagedObjects() => Release();''')
# Actual workspace shutdown: deactivate all scopes, close all asynchronous
# services, then dispose. The final disposal runs after all pending work.
rel='MmsWebLab/AnalysisWorkspaceViewModel.cs'
edit(rel,'''            _shuttingDown = true;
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
            }''','''            _shuttingDown = true;
            var active = _active;
            _active = null;
            Exception failure = null;
            try
            {
                await ResourceCleanup.RunAllAsync(
                    () => ResourceCleanup.Run(() => active?.SetActive(false)),
                    () => ResourceCleanup.Run(() => PreviewModel.SetActive(false)),
                    Workspace.ShutdownAsync, PreviewModel.CloseAsync);
            }
            catch (Exception error)
            {
                failure = error;
            }

            ResourceCleanup.RunAll(
                Dispose,
                () =>
                {
                    if (failure != null)
                    {
                        System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(failure).Throw();
                    }
                });''')
# Common cleanup is verified against the actual implementation and independent
# fault/cancellation controls, not solely an ordinary happy-path close.
p=root/'verification/CoreTests/CoreTests.csproj';s=p.read_text()
p.write_text(replace(s,'    <Compile Include="../../projects/Demo.Web.Foundation/DisposableCollection.cs" Link="DisposableCollection.cs" />','    <Compile Include="../../projects/Demo.Web.Foundation/DisposableCollection.cs" Link="DisposableCollection.cs" />\n    <Compile Include="../../projects/Demo.Web.Foundation/OwnedSubscriptions.cs" Link="OwnedSubscriptions.cs" />'))
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
needle='        Console.WriteLine("CORE100_PREVIEW_BUDGET_STATE_PASS");'
s=replace(s,needle,needle+'''
        var owned = new IndependentDemo.Foundation.OwnedSubscriptions();
        var one = new DisposeProbe(true);
        var two = new DisposeProbe(false);
        var three = new DisposeProbe(true);
        owned.Add(one);
        owned.Add(two);
        owned.Add(three);
        bool ownershipFailed = false;
        try { owned.Dispose(); }
        catch (AggregateException error) { ownershipFailed = error.InnerExceptions.Count == 2; }
        Assert(ownershipFailed && one.Calls == 1 && two.Calls == 1 && three.Calls == 1,
            "All subscription resources released despite multiple child faults");
        owned.Dispose();
        var late = new DisposeProbe(false);
        owned.Add(late);
        Assert(late.Calls == 1 && two.Calls == 1, "Late resource released and repeated Dispose safe");
        var reentryOwner = new IndependentDemo.Foundation.OwnedSubscriptions();
        var reentryLate = new DisposeProbe(false);
        reentryOwner.Add(new DisposeProbe(false, () => reentryOwner.Add(reentryLate)));
        reentryOwner.Dispose();
        Assert(reentryLate.Calls == 1, "Reentrant late registration is not retained");

        var releaseGate = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        bool asyncStarted = false, finalCalled = false;
        var cleanupClosing = ResourceCleanup.RunAllAsync(
            () => throw new InvalidOperationException("sync close failure"),
            async () =>
            {
                asyncStarted = true;
                await releaseGate.Task;
                throw new ArgumentException("async close failure");
            },
            () => Task.FromCanceled(new CancellationToken(true)),
            () =>
            {
                finalCalled = true;
                return Task.CompletedTask;
            });
        Assert(asyncStarted && finalCalled && !cleanupClosing.IsCompleted, "All close factories invoked and actual drain pending");
        releaseGate.SetResult(true);
        bool retainedFailures = false;
        try { await cleanupClosing.WaitAsync(TimeSpan.FromSeconds(5)); }
        catch (AggregateException error)
        {
            var causes = error.Flatten().InnerExceptions;
            retainedFailures = causes.Count == 3 && causes.Any(e=>e is InvalidOperationException)
                && causes.Any(e=>e is ArgumentException) && causes.Any(e=>e is TaskCanceledException);
        }
        Assert(retainedFailures, "All synchronous, asynchronous and cancellation failures retained");
        int completedCleanup = 0;
        try
        {
            ResourceCleanup.RunAll(() => throw new Exception("first"), () => completedCleanup++,
                () => throw new Exception("last"));
        }
        catch (AggregateException error)
        {
            Assert(error.InnerExceptions.Count == 2 && completedCleanup == 1, "Synchronous cleanup does not mask failures");
        }
        Console.WriteLine("CORE102_OWNED_CLEANUP_PASS");
''')
p.write_text(s)
# The observed navigator clipping is addressed at the native control, not by
# forcing a Playwright click. Keep the original endpoint navigation as fallback.
edit('MmsWebLab/MainPage.xaml','<ComboBox Width="140" AutomationProperties.Name="Report 탭 이동" ItemsSource','<ComboBox Width="140" MaxDropDownHeight="180" AutomationProperties.Name="Report 탭 이동" ItemsSource')
p=projects/'MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('101-candidate','102-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE101_BUILD_PASS','CANDIDATE102_BUILD_PASS'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(projects/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        if ref['file'] in ['Demo.Web.Visualization/WaferMapViewModel.cs','MmsWebLab/ReportMapCoordinator.cs','MmsWebLab/BrowserReportExportService.cs'] and ref['anchor']=='public async Task CloseAsync()':
            ref['anchor']='public Task CloseAsync()'
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
for key,file,anchor in [('web78-tab','Demo.Web.Core/ResourceCleanup.cs','public static async Task RunAllAsync'),('web78-tab','Demo.Web.Foundation/OwnedSubscriptions.cs','public sealed class OwnedSubscriptions')]:
    lines=(projects/file).read_text().splitlines()
    a[key]['refs'].append({'file':file,'line':next(i+1 for i,line in enumerate(lines) if anchor in line),'anchor':anchor})
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'101-candidate',b'102-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration101','/tmp/integration102').replace('/tmp/site101','/tmp/site102').replace('/tmp/mms101.zip','/tmp/mms102.zip').replace('INTEGRATED101_PASS','INTEGRATED102_PASS').replace('HTTP101_INTEGRATED_PASS','HTTP102_INTEGRATED_PASS').replace('files.count()==146','files.count()==148').replace('146 exact sources','148 exact sources'))
for p in projects.rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms102.zip')),(integration,Path('/tmp/integration102.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH102_PASS',flush=True)
