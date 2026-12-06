using System;
using System.Threading;
using System.Threading.Tasks;

namespace IndependentDemo.Core
{
    /// <summary>
    /// One refresh owner on the report's UI context. Invalidations coalesce,
    /// stale preparation is cancelled, and close drains the last owned request.
    /// Notification failures are recoverable, not unobserved fire-and-forget faults.
    /// The caller serializes all operations on its UI context.
    /// </summary>
    public sealed class ReportRefreshOwner
    {
        #region Fields
        private readonly Func<CancellationToken, Task> _prepare;
        private readonly Action<Exception> _reportError;
        private Action _notify;
        private CancellationTokenSource _request;
        private Task _pending;
        private Task _close;
        private bool _active = true;
        private bool _notifying;
        private readonly SynchronousDisposal _stop = new SynchronousDisposal();

        #endregion

        #region Constructors
        public ReportRefreshOwner(Func<CancellationToken, Task> prepare,
            Action notify, Action<Exception> reportError)
        {
            _prepare = prepare ?? throw new ArgumentNullException(nameof(prepare));
            _notify = notify ?? throw new ArgumentNullException(nameof(notify));
            _reportError = reportError ?? throw new ArgumentNullException(nameof(reportError));
        }

        #endregion

        #region Properties
        public bool IsClosed
        {
            get;
            private set;
        }
        public bool IsDirty
        {
            get;
            private set;
        }
        public bool HasFailed
        {
            get;
            private set;
        }
        public Exception LastError
        {
            get;
            private set;
        }
        public bool IsReady => !IsClosed && !IsDirty && !HasFailed;
        public Task Pending => _pending ?? Task.CompletedTask;

        #endregion

        #region Methods
        public void Invalidate()
        {
            if (IsClosed) return;
            IsDirty = true;
            HasFailed = false;
            LastError = null;
            Cancel();
            Notify();
            Start();
        }

        public void Fail(Exception error)
        {
            if (IsClosed) return;
            RecordFailure(error);
            Cancel();
            Notify();
        }

        public void SetActive(bool active)
        {
            if (IsClosed || _active == active) return;
            _active = active;
            if (!active) Cancel();
            else Start();
        }

        public void Retry()
        {
            if (IsClosed || !HasFailed) return;
            HasFailed = false;
            LastError = null;
            Notify();
            Start();
        }

        private void RecordFailure(Exception error)
        {
            IsDirty = true;
            HasFailed = true;
            LastError = error;
            try { _reportError(error); }
            catch (Exception observerError)
            {
                // Preserve the original failure even when the diagnostic sink fails.
                LastError = new AggregateException(error, observerError);
            }
        }

        private void Cancel()
        {
            try { _request?.Cancel(); }
            catch (Exception error) { RecordFailure(error); }
        }

        private void Notify()
        {
            if (IsClosed || _notifying) return;
            _notifying = true;
            try { _notify(); }
            catch (Exception error) { RecordFailure(error); }
            finally { _notifying = false; }
        }

        private void Start()
        {
            if (IsClosed || !_active || !IsDirty || HasFailed || _notifying || _request != null)
                return;

            var request = _request = new CancellationTokenSource();
            // Reserve the drain handle before executing the asynchronous owner.
            // Even synchronous completion or a reentrant notification cannot
            // overwrite a newer request's pending task.
            var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            _pending = completion.Task;
            _ = RunAsync(request, completion);
        }

        private async Task RunAsync(CancellationTokenSource request, TaskCompletionSource<bool> completion)
        {
            try
            {
                await Task.Delay(1, request.Token);
                await _prepare(request.Token);
                request.Token.ThrowIfCancellationRequested();
                IsDirty = false;
            }
            catch (OperationCanceledException) when (request.IsCancellationRequested)
            {
                // Newest state will be picked up after the previous owner exits.
            }
            catch (Exception error)
            {
                RecordFailure(error);
            }
            finally
            {
                _request = null;
                request.Dispose();
                try
                {
                    Notify();
                    Start();
                }
                finally
                {
                    if (ReferenceEquals(_pending, completion.Task)) _pending = null;
                    completion.TrySetResult(true);
                }
            }
        }

        // Existing OwnedSubscriptions invokes synchronous Dispose first.
        // CloseAsync then drains the same preparation even if cancellation threw.
        public void Stop() => _stop.Run(StopCore);

        private void StopCore()
        {
            IsClosed = true;
            _active = false;
            _notify = null;
            _request?.Cancel();
        }

        public Task CloseAsync()
        {
            if (_close != null) return _close;
            var pending = Pending;
            return ResourceCleanup.RunOnceAsync(ref _close, () => ResourceCleanup.RunAllAsync(
                () => _stop.RunAsync(StopCore),
                () => pending));
        }
        #endregion
    }
}
