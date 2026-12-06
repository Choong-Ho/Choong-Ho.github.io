using System;
using System.Collections.Generic;
using System.Linq;
using IndependentDemo.Core;
using IndependentDemo.Desktop;
using IndependentDemo.Foundation;

internal static class Selection115Tests
{
    private static void Check(bool condition, string name)
    {
        if (!condition)
        {
            throw new InvalidOperationException("SELECTION115_" + name);
        }
    }

    private static Exception[] Capture(Action action)
    {
        try { action(); return Array.Empty<Exception>(); }
        catch (Exception error)
        {
            return error is AggregateException aggregate
                ? aggregate.Flatten().InnerExceptions.ToArray() : new[] { error };
        }
    }

    private sealed class Item : NotifyPropertyChanged
    {
        private int _value;
        public int Value
        {
            get => _value;
            set => SetPropertyChanged(ref _value, value);
        }
    }

    public static void Run()
    {
        bool baseline = Environment.GetEnvironmentVariable("MMS115_BASELINE") == "1";
        var state = new AnalysisState(640);
        var router = new ReportSelectionRouter(state, "r", "wafer", "die", "chart", "detail", "thumb", () => true, _ => _ => true);
        var sequence = new List<string>();
        bool requested = false;
        state.Changed += _ =>
        {
            if (requested) return;
            requested = true;
            router.Route(new SelectionRequest("r", "thumb", new[]{1}, true, 0));
            state.Clear();
            Check(router.CurrentSender == "detail", "OUTER_SENDER");
        };
        state.Changed += delta => sequence.Add($"{router.CurrentSender ?? "-"}:{state.SelectionCount}:{delta.Added.Count}:{delta.Removed.Count}");
        router.Route(new SelectionRequest("r", "detail", new[]{0}, false));
        string order = string.Join(",", sequence);
        Check(order == (baseline ? "thumb:2:1:0,detail:0:0:2,detail:0:1:0" : "detail:1:1:0,thumb:2:1:0,-:0:0:2"), "DELTA_ORDER_" + order);
        Check(router.CurrentSender == null && state.SelectionCount == 0, "FINAL_STATE");

        state = new AnalysisState(640);
        var one = new InvalidOperationException("observer1");
        var two = new InvalidOperationException("observer2");
        int observed = 0;
        bool nested = false;
        state.Changed += delta =>
        {
            if (!nested)
            {
                nested = true;
                state.Select(new[]{1}, true);
            }
            throw one;
        };
        state.Changed += _ => throw two;
        state.Changed += _ => observed++;
        var faults = Capture(() => state.Select(new[]{0}, false));
        Check(faults.Contains(one) && faults.Contains(two) == !baseline, "FAULT_IDENTITY");
        Check(observed == (baseline ? 0 : 2) && state.SelectionCount == 2, "DRAIN_AFTER_FAULT");

        var model = new Item();
        model.PropertyChanged += (_, _) => throw one;
        model.PropertyChanged += (_, _) => throw two;
        int propertyNotified = 0;
        model.PropertyChanged += (_, _) => propertyNotified++;
        var propertyErrors = Capture(() => model.Value = 7);
        Check(propertyErrors.Contains(one) && propertyErrors.Contains(two) == !baseline && model.Value == 7 &&
            propertyNotified == (baseline ? 0 : 1), "PROPERTY_FAULTS");

        var index = new SparseWeakIndex<Item>(640);
        var a = new Item();
        var b = new Item();
        index.Set(0,a);
        index.Set(1,b);
        int visited = 0;
        var visitErrors = Capture(() => index.VisitLive(item =>
        {
            if (ReferenceEquals(item,a)) throw one;
            visited++;
        }));
        Check(visitErrors.Contains(one) && visited == (baseline ? 0 : 1), "WEAK_VISIT");
        GC.KeepAlive(a);
        GC.KeepAlive(b);
        Console.WriteLine($"CORE115_SELECTION_PASS baseline={baseline} order={order} stateObservers={observed} propertyObservers={propertyNotified} weakVisit={visited}");
    }
}
