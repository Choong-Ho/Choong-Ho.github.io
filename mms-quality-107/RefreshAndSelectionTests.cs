using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;
using IndependentDemo.Desktop;

internal static class RefreshAndSelectionTests
{
    private static void Assert(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }

    private static TaskCompletionSource<bool> Gate() =>
        new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);

    public static async Task RunAsync()
    {
        var faults = new List<Exception>();
        int calls = 0, notifications = 0;
        bool failNotify = true, failPrepare = false, failCompletion = false;
        var owner = new ReportRefreshOwner(token =>
        {
            calls++;
            if (failPrepare) throw new InvalidOperationException("prepare");
            return Task.CompletedTask;
        }, () =>
        {
            notifications++;
            if (failNotify || (failCompletion && calls == 3))
                throw new InvalidOperationException("notify");
        }, faults.Add);

        owner.Invalidate();
        Assert(owner.HasFailed && owner.IsDirty && calls == 0, "Initial notification exception must not start refresh");
        owner.Retry();
        Assert(owner.HasFailed && calls == 0 && faults.Count == 2, "Retry notification exception remains observed");
        failNotify = false;
        owner.Retry();
        await owner.Pending.WaitAsync(TimeSpan.FromSeconds(5));
        Assert(owner.IsReady && calls == 1, "Retry after notification recovery");
        failPrepare = true;
        owner.Invalidate();
        await owner.Pending.WaitAsync(TimeSpan.FromSeconds(5));
        Assert(owner.HasFailed && owner.IsDirty && calls == 2 && faults.Count == 3, "Preparation failure reported once and does not loop");
        failPrepare = false;
        failCompletion = true;
        owner.Retry();
        await owner.Pending.WaitAsync(TimeSpan.FromSeconds(5));
        Assert(owner.HasFailed && owner.IsDirty && calls == 3 && faults.Count == 4, "Completion notification failure remains retryable");
        failCompletion = false;
        owner.Retry();
        await owner.Pending.WaitAsync(TimeSpan.FromSeconds(5));
        Assert(owner.IsReady && calls == 4, "Completion notification retry recovers");
        owner.Fail(new InvalidOperationException("selection apply"));
        Assert(owner.HasFailed && owner.IsDirty && faults.Count == 5, "Incremental apply failure has same retry contract");
        await owner.CloseAsync();
        int finalNotifications = notifications;
        owner.Invalidate();
        owner.Retry();
        Assert(owner.IsClosed && !owner.IsReady && notifications == finalNotifications, "Closed owner ignores requests");

        var firstStarted = Gate();
        var firstRelease = Gate();
        var secondStarted = Gate();
        var secondRelease = Gate();
        CancellationToken firstToken = default, secondToken = default;
        int generation = 0;
        var coalesced = new ReportRefreshOwner(async token =>
        {
            int next = ++generation;
            if (next == 1)
            {
                firstToken = token;
                firstStarted.TrySetResult(true);
                await firstRelease.Task;
            }
            else
            {
                secondToken = token;
                secondStarted.TrySetResult(true);
                await secondRelease.Task;
            }
        }, () => { }, e => throw new InvalidOperationException("Unexpected refresh failure", e));
        coalesced.Invalidate();
        await firstStarted.Task.WaitAsync(TimeSpan.FromSeconds(5));
        coalesced.Invalidate();
        coalesced.Invalidate();
        coalesced.SetActive(false);
        Assert(firstToken.IsCancellationRequested && generation == 1, "Invalidate and inactive cancel existing owner");
        Task first = coalesced.Pending;
        firstRelease.TrySetResult(true);
        await first.WaitAsync(TimeSpan.FromSeconds(5));
        Assert(coalesced.IsDirty && generation == 1, "Inactive report must not refresh");
        coalesced.SetActive(true);
        await secondStarted.Task.WaitAsync(TimeSpan.FromSeconds(5));
        Assert(generation == 2 && !secondToken.IsCancellationRequested, "Coalesced latest request starts once");
        coalesced.Stop(); // synchronous resource-owner disposal
        Task closing = coalesced.CloseAsync();
        Assert(secondToken.IsCancellationRequested && !closing.IsCompleted, "Close cancels and drains actual owner");
        Assert(ReferenceEquals(closing, coalesced.CloseAsync()), "Idempotent close task");
        secondRelease.TrySetResult(true);
        await closing.WaitAsync(TimeSpan.FromSeconds(5));
        Assert(coalesced.IsClosed && generation == 2, "No refresh restarted after close");
        var sinkFailure = new ReportRefreshOwner(_ => Task.CompletedTask,
            () => throw new InvalidOperationException("notification"),
            _ => throw new ArgumentException("error sink"));
        sinkFailure.Invalidate();
        Assert(sinkFailure.HasFailed && sinkFailure.LastError is AggregateException error &&
            error.InnerExceptions.Count == 2, "A failing error observer cannot erase the original failure");
        await sinkFailure.CloseAsync();
        Console.WriteLine("CORE107_REFRESH_FAILURE_CANCELLATION_DRAIN_PASS");

        var state = new AnalysisState(1000);
        bool ready = false;
        var router = new ReportSelectionRouter(state, "r", "wafer", "die", "chart", "detail", "thumb",
            () => ready, job => id => state.DetailRows[id].JobID == job);
        Assert(!router.Route(new SelectionRequest("other", "detail", new[] { 0 }, false)), "Foreign report rejected");
        Assert(!router.Route(new SelectionRequest("r", "unknown", new[] { 0 }, false)), "Unknown module rejected");
        Assert(!router.Route(new SelectionRequest("r", "wafer", new[] { 0 }, false)), "Not-ready map rejected");
        Assert(!router.Route(new SelectionRequest("r", "thumb", Array.Empty<int>(), false, entireReport: true)), "Only detail can select report");
        string sender = null;
        state.Changed += _ => sender = router.CurrentSender;
        Assert(router.Route(new SelectionRequest("r", "detail", new[] { 0, 1 }, false)) &&
            state.SelectionCount == 2 && sender == "detail" && router.CurrentSender == null, "Scoped selection sender and cleanup");
        ready = true;
        state.Filter(1, null);
        var lotA = 0; // selected before changing filter
        var outside = state.DetailRows.First(x => x.Lot == 0 && x.Id != lotA).Id;
        var lotB = state.DetailRows.First(x => x.Lot == 1 && x.Id != 1).Id;
        router.Route(new SelectionRequest("r", "wafer", new[] { outside, lotB }, false));
        Assert(state.IsSelected(lotB) && state.IsSelected(lotA) && !state.IsSelected(outside)
            && !state.IsSelected(1), "Wafer replaces only current Lot; out-of-scope existing selection preserved");
        var id = state.DetailRows.First(x => x.Lot == 1 && x.Die == 0).Id;
        var other = state.DetailRows.First(x => x.Lot == 1 && x.Die != 0 && x.Id != lotB).Id;
        router.Route(new SelectionRequest("r", "die", new[] { id, other }, false));
        Assert(state.IsSelected(id) && !state.IsSelected(other) && state.IsSelected(lotB)
            && state.IsSelected(lotA), "Die scope respects default die and preserves other scopes");
        state.Filter(null, null);
        state.Clear();
        int jobId = state.DetailRows[id].JobID;
        int foreignJob = state.DetailRows.First(x => x.JobID != jobId).Id;
        router.Route(new SelectionRequest("r", "thumb", new[] { id, foreignJob }, false, jobId));
        Assert(state.IsSelected(id) && !state.IsSelected(foreignJob), "Thumbnail Job scope");
        bool nesting = false, restored = false;
        state.Changed += _ =>
        {
            if (nesting || router.CurrentSender != "detail") return;
            nesting = true;
            router.Route(new SelectionRequest("r", "thumb", new[] { foreignJob }, true,
                state.DetailRows[foreignJob].JobID));
            restored = router.CurrentSender == "detail";
        };
        router.Route(new SelectionRequest("r", "detail", new[] { 4 }, false));
        Assert(restored && router.CurrentSender == null, "Nested synchronous publication restores outer sender");
        Action<SelectionDelta> broken = _ => throw new ArgumentException("subscriber");
        state.Changed += broken;
        bool observed = false;
        try { router.Route(new SelectionRequest("r", "detail", new[] { 5 }, false)); }
        catch (ArgumentException e) { observed = e.Message == "subscriber"; }
        Assert(observed && router.CurrentSender == null, "Sender cleared after actual subscriber exception");
        state.Changed -= broken;
        Console.WriteLine("CORE107_REPORT_SCOPE_AND_NESTED_SENDER_PASS");
    }
}
