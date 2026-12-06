using System;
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

        // Dispatch each independent subscriber even when another subscriber fails.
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

        // UI-context callers only. Publish the shared task before invoking any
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

        // A direct Dispose can reenter CloseAsync before it has finished
        // registering the resource drains. Wait for that synchronous owner,
        // then start the remaining drain even when disposal failed.
        public static async Task CompleteAfterAsync(Task first, Func<Task> next)
        {
            try { await first; }
            catch (Exception) { /* AwaitAllAsync below reports the original fault. */ }
            await AwaitAllAsync(new[] { first, InvokeAsync(next) });
        }

        public static async Task RunAllAsync(params Func<Task>[] actions)
        {
            var tasks = new Task[actions.Length];
            for (int i = 0; i < actions.Length; i++)
            {
                tasks[i] = InvokeAsync(actions[i]);
            }

            await AwaitAllAsync(tasks);
        }

        public static async Task AwaitAllAsync(IEnumerable<Task> pending)
        {
            var tasks = System.Linq.Enumerable.ToArray(pending);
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

        private static Task InvokeAsync(Func<Task> action)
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
        }

        // 통지의 단일 오류는 원래 계약과 스택을 유지한다.
        public static void RethrowFailures(List<Exception> errors)
        {
            if (errors?.Count == 1)
            {
                System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(errors[0]).Throw();
            }
            ThrowIfFailed(errors);
        }

        private static void ThrowIfFailed(List<Exception> errors)
        {
            if (errors?.Count > 0)
            {
                // The same owned exception may be visible through direct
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
                throw new AggregateException("One or more owned resources failed to close.", leaves);
            }
        }
        #endregion
    }

    /// <summary>
    /// Owns one synchronous disposal and publishes its completion before
    /// any user/resource callback. A reentrant asynchronous close can drain
    /// the same operation without blocking its current call stack.
    /// </summary>
    public sealed class SynchronousDisposal
    {
        private TaskCompletionSource<bool> _completion;

        public bool IsStarted => System.Threading.Volatile.Read(ref _completion) != null;

        public void Run(Action action)
        {
            if (IsStarted) return;
            var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            if (System.Threading.Interlocked.CompareExchange(ref _completion, completion, null) != null) return;
            try
            {
                action();
                completion.TrySetResult(true);
            }
            catch (Exception error)
            {
                completion.TrySetException(error);
                // Direct IDisposable callers receive the original exception.
                // Observe the task even if no async close is ever requested.
                _ = completion.Task.Exception;
                throw;
            }
        }

        public Task RunAsync(Action action)
        {
            try { Run(action); }
            catch (Exception) { /* The shared completion contains this exact fault. */ }
            return System.Threading.Volatile.Read(ref _completion).Task;
        }
    }

}
