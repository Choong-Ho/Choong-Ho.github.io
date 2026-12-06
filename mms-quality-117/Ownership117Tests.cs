using System;
using System.Collections.Generic;
using System.Linq;
using IndependentDemo.Core;
using IndependentDemo.Desktop;
using IndependentDemo.Foundation;

internal static class Ownership117Tests
{
    private static void Check(bool value, string label)
    {
        if (!value)
        {
            throw new InvalidOperationException("OWNERSHIP117_" + label);
        }
    }

    private sealed class Child : IDisposable
    {
        private readonly Action _release;

        public Child(Action release = null)
        {
            _release = release;
        }

        public int Calls { get; private set; }

        public void Dispose()
        {
            Calls++;
            _release?.Invoke();
        }
    }

    private static Exception[] Capture(Action action)
    {
        try
        {
            action();
            return Array.Empty<Exception>();
        }
        catch (Exception error)
        {
            return error is AggregateException aggregate
                ? aggregate.Flatten().InnerExceptions.ToArray()
                : new[] { error };
        }
    }

    public static void Run()
    {
        bool baseline = Environment.GetEnvironmentVariable("MMS117_BASELINE") == "1";
        var releaseError = new InvalidOperationException("child release");
        var noticeError = new InvalidOperationException("collection notice");
        var collection = new DisposableCollection<Child>();
        var first = new Child(() => throw releaseError);
        var next = new Child();
        collection.Add(first);
        collection.Add(next);
        System.Collections.Specialized.NotifyCollectionChangedEventHandler notice = (_, _) => throw noticeError;
        collection.CollectionChanged += notice;
        var errors = Capture(() => collection.RemoveAt(0));
        Check(errors.Contains(releaseError) && errors.Contains(noticeError) == !baseline, "REMOVE_FAULTS");
        Check(first.Calls == 1 && next.Calls == 0 && collection.Count == (baseline ? 2 : 1), "REMOVE_MEMBERSHIP");
        // Cleanup test resources without invoking the deliberately faulting observer again on disposal.
        collection.CollectionChanged -= notice;
        collection.OnlyClear();
        collection.Dispose();
        next.Dispose();

        collection = new DisposableCollection<Child>();
        var tail = new Child();
        first = new Child(() => collection.RemoveAt(1));
        collection.Add(first);
        collection.Add(tail);
        errors = Capture(() => collection.RemoveAt(0));
        Check(first.Calls == 1 && tail.Calls == (baseline ? 1 : 0), "REENTRY_OTHER_CHILD");
        Check(collection.Count == (baseline ? 0 : 1), "REENTRY_MEMBERSHIP");
        Check(errors.Any(e => e is InvalidOperationException) == !baseline, "REENTRY_REJECTION");
        collection.Dispose();
        Check(tail.Calls == 1, "REENTRY_FINAL_RELEASE");

        collection = new DisposableCollection<Child>();
        first = new Child(() => throw releaseError);
        next = new Child();
        collection.Add(first);
        collection.CollectionChanged += notice;
        errors = Capture(() => collection[0] = next);
        Check(errors.Contains(releaseError) && errors.Contains(noticeError) == !baseline, "REPLACE_FAULTS");
        Check(ReferenceEquals(collection[0], baseline ? first : next), "REPLACE_OWNERSHIP");
        collection.CollectionChanged -= notice;
        collection.OnlyClear();
        collection.Dispose();
        next.Dispose();

        collection = new DisposableCollection<Child>();
        first = new Child();
        next = new Child();
        collection.Add(first);
        collection.Add(next);
        errors = Capture(() => collection.Move(0, 2));
        Check(errors.Any(e => e is ArgumentOutOfRangeException), "INVALID_MOVE_REJECT");
        Check(collection.Count == (baseline ? 1 : 2), "INVALID_MOVE_MEMBERSHIP");
        collection.Dispose();
        if (baseline)
        {
            first.Dispose();
        }
        Check(first.Calls == 1 && next.Calls == 1, "INVALID_MOVE_RELEASE");

        // Actual ReactiveUI typed channels: reentry, foreign-type synchronous
        // dispatch, unsubscribing and multiple independent exceptions.
        var bus = new ReportMessageBus();
        var order = new List<string>();
        var one = new InvalidOperationException("message one");
        var two = new InvalidOperationException("message two");
        IDisposable removed = null;
        using var a = bus.Subscribe<int>(n =>
        {
            order.Add("a" + n);
            if (n == 1)
            {
                removed.Dispose();
                bus.SendMessage(2);
                bus.SendMessage("nested");
                throw one;
            }
            if (n == 2)
            {
                throw two;
            }
        });
        removed = bus.Subscribe<int>(n => order.Add("removed" + n));
        using var b = bus.Subscribe<int>(n => order.Add("b" + n));
        using var cross = bus.Subscribe<string>(s => order.Add(s));
        errors = Capture(() => bus.SendMessage(1));
        Check(errors.Contains(one) && errors.Contains(two), "BUS_FAULTS");
        Check(string.Join(",",order) == "a1,nested,b1,a2,b2", "BUS_ORDER_" + string.Join(",",order));
        bus.SendMessage(3);
        Check(order[^1] == "b3", "BUS_RECOVER");

        var closedBus = new ReportMessageBus();
        var owner = (object)closedBus as IDisposable;
        int firstCalls = 0, tailCalls = 0;
        using var closeFirst = closedBus.Subscribe<int>(n =>
        {
            firstCalls++;
            if (n == 1)
            {
                closedBus.SendMessage(2);
                owner?.Dispose();
                throw one;
            }
        });
        using var closeTail = closedBus.Subscribe<int>(_ => tailCalls++);
        errors = Capture(() => closedBus.SendMessage(1));
        Check(errors.Contains(one), "BUS_CLOSE_FAULT");
        Check(firstCalls == (baseline ? 2 : 1) && tailCalls == (baseline ? 2 : 0), "BUS_CLOSE_QUEUE");
        if (!baseline)
        {
            Check(Capture(() => closedBus.SendMessage(3)).Single() is ObjectDisposedException, "BUS_CLOSED_SEND");
            Check(Capture(() => closedBus.Subscribe<int>(_ => { })).Single() is ObjectDisposedException, "BUS_CLOSED_SUBSCRIBE");
            owner.Dispose();
            ((IDisposable)(object)bus).Dispose();
        }

#if MMS117_CANDIDATE
        var state = new AnalysisState(640);
        bool closed = false;
        var router = new ReportSelectionRouter(state, "r", "wafer", "die", "chart", "detail", "thumb",
            () => true, _ => _ => true, () => closed);
        state.Changed += _ =>
        {
            router.Route(new SelectionRequest("r", "detail", new[]{1}, true));
            closed = true;
        };
        router.Route(new SelectionRequest("r", "detail", new[]{0}, false));
        Check(state.SelectionCount == 1 && state.IsSelected(0) && !state.IsSelected(1), "ROUTER_CLOSE_DEFERRED");
#endif
        Console.WriteLine($"CORE117_OWNERSHIP_PASS baseline={baseline} closeFirst={firstCalls} closeTail={tailCalls}");
    }
}
