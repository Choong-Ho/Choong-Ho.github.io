using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;

internal static class Lifetime112Tests
{
    private static void Check(bool condition, string label)
    {
        if (!condition) throw new InvalidOperationException("LIFETIME112_" + label);
    }

    private static async Task WaitFault(Task task)
    {
        try { await task.WaitAsync(TimeSpan.FromSeconds(5)); }
        catch (Exception error) when (error is not TimeoutException) { }
    }

    public static async Task RunAsync()
    {
        foreach (bool generic in new[] { false, true })
        {
            var lifetime = new TabLifetime(() => { });
            var operation = new TaskCompletionSource<int>(TaskCreationOptions.RunContinuationsAsynchronously);
            Task job = generic ? lifetime.Run<int>(_ => operation.Task) : lifetime.Run(_ => (Task)operation.Task);
            var close = lifetime.CloseAsync();
            Check(ReferenceEquals(close, lifetime.CloseAsync()) && !close.IsCompleted, "SHARED_CLOSE");
            var oce = new OperationCanceledException("faulted cancellation, not a canceled task");
            var other = new InvalidOperationException("independent fault");
            operation.SetException(new Exception[] { oce, other });
            await WaitFault(job);
            await WaitFault(close);
            Check(job.IsFaulted && job.Exception.Flatten().InnerExceptions.Contains(oce) &&
                job.Exception.Flatten().InnerExceptions.Contains(other), "OPERATION_FAULTS_LOST");
            Check(close.IsFaulted && close.Exception.Flatten().InnerExceptions.Contains(oce) &&
                close.Exception.Flatten().InnerExceptions.Contains(other), "DRAIN_FAULTS_LOST");
        }

        foreach (bool generic in new[] { false, true })
        {
            var lifetime = new TabLifetime(() => { });
            using var cancel = new CancellationTokenSource();
            cancel.Cancel();
            Task job = generic ? lifetime.Run<int>(_ => Task.FromCanceled<int>(cancel.Token)) :
                lifetime.Run(_ => Task.FromCanceled(cancel.Token));
            try { await job; throw new InvalidOperationException("expected cancellation"); }
            catch (OperationCanceledException e) { Check(e.CancellationToken == cancel.Token, "CANCEL_TOKEN"); }
            Check(job.IsCanceled, "CANCEL_STATUS");
            await lifetime.CloseAsync();
        }
        Console.WriteLine("CORE112_TAB_LIFETIME_FAULT_AND_CANCELLATION_PASS");
    }
}
