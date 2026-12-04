using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Threading;

namespace IndependentDemo.Core
{
    // 취소 → 진행 중 작업의 완료 대기 → 소유 리소스 해제 순서로 진행한다. Dispatcher를 동기 차단하지 않는다.
    public sealed class TabLifetime
    {
        private readonly CancellationTokenSource _stop = new CancellationTokenSource();
        private readonly List<Task> _jobs = new List<Task>();
        private readonly Stack<IDisposable> _resources = new Stack<IDisposable>();
        private readonly Action _verifyAccess;
        private Task _close;
        private bool _closing;

        public TabLifetime(Action verifyAccess)
        {
            _verifyAccess = verifyAccess;
        }

        public void Own(IDisposable resource)
        {
            _verifyAccess();
            if (_closing)
            {
                throw new ObjectDisposedException(nameof(TabLifetime));
            }

            _resources.Push(resource ?? throw new ArgumentNullException(nameof(resource)));
        }

        public Task Run(Func<CancellationToken, Task> operation)
        {
            _verifyAccess();
            if (_closing)
            {
                throw new ObjectDisposedException(nameof(TabLifetime));
            }

            // 작업이 즉시 완료되더라도 추적에서 누락되지 않도록 호출 전에 등록한다.
            var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            _jobs.Add(completion.Task);
            _ = ExecuteAsync(operation, completion);
            return completion.Task;
        }

        public CancellationToken Token => _stop.Token;

        public Task<TResult> Run<TResult>(Func<CancellationToken, Task<TResult>> operation)
        {
            _verifyAccess();
            if (_closing)
            {
                throw new ObjectDisposedException(nameof(TabLifetime));
            }

            var completion = new TaskCompletionSource<TResult>(TaskCreationOptions.RunContinuationsAsynchronously);
            _jobs.Add(completion.Task);
            _ = ExecuteResultAsync(operation, completion);
            return completion.Task;
        }

        private async Task ExecuteResultAsync<TResult>(Func<CancellationToken, Task<TResult>> operation, TaskCompletionSource<TResult> completion)
        {
            try
            {
                completion.TrySetResult(await operation(_stop.Token));
            }
            catch (OperationCanceledException)
            {
                completion.TrySetCanceled();
            }
            catch (Exception ex)
            {
                completion.TrySetException(ex);
            }
            finally
            {
                _jobs.Remove(completion.Task);
            }
        }

        private async Task ExecuteAsync(Func<CancellationToken, Task> operation, TaskCompletionSource<bool> completion)
        {
            try
            {
                await operation(_stop.Token);
                completion.TrySetResult(true);
            }
            catch (OperationCanceledException)
            {
                completion.TrySetCanceled();
            }
            catch (Exception ex)
            {
                completion.TrySetException(ex);
            }
            finally
            {
                _jobs.Remove(completion.Task);
            }
        }

        public Task CloseAsync()
        {
            _verifyAccess();
            if (_close != null)
            {
                return _close;
            }

            _closing = true;
            var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            _close = completion.Task;
            _ = FinishAsync(completion);
            return _close;
        }

        private async Task FinishAsync(TaskCompletionSource<bool> completion)
        {
            List<Exception> errors = null;
            var all = Task.WhenAll(_jobs);
            try
            {
                _stop.Cancel();
            }
            catch (Exception ex)
            {
                (errors ?? (errors = new List<Exception>())).Add(ex);
            }

            try
            {
                await all;
            }
            catch (OperationCanceledException)
            {
            }
            catch (Exception ex)
            {
                if (all.Exception != null)
                {
                    (errors ?? (errors = new List<Exception>())).AddRange(all.Exception.InnerExceptions);
                }
                else
                {
                    (errors ?? (errors = new List<Exception>())).Add(ex);
                }
            }

            while (_resources.Count > 0)
            {
                try
                {
                    _resources.Pop().Dispose();
                }
                catch (Exception ex)
                {
                    (errors ?? (errors = new List<Exception>())).Add(ex);
                }
            }

            _stop.Dispose();
            if (errors == null)
            {
                completion.TrySetResult(true);
            }
            else
            {
                completion.TrySetException(errors);
            }
        }
    }
}
