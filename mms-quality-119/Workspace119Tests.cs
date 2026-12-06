using System;
using System.Collections.Generic;
using System.Collections.Specialized;
using System.ComponentModel;
using System.Linq;
using System.Threading.Tasks;
using IndependentDemo.Core;

internal static class Workspace119Tests
{
    private sealed class Session : ITabSession
    {
        public string Title => "probe";
        public bool IsPinned => false;
        public int Closed { get; private set; }
        public Func<Task> Closing { get; set; } = () => Task.CompletedTask;

        public Task CloseAsync()
        {
            Closed++;
            return Closing();
        }
    }

    private static void Check(bool condition, string label)
    {
        if (!condition)
        {
            throw new InvalidOperationException("WORKSPACE119_" + label);
        }
    }

    private static async Task<Exception[]> Capture(Func<Task> action)
    {
        try
        {
            await action();
            return Array.Empty<Exception>();
        }
        catch (Exception error)
        {
            return error is AggregateException aggregate
                ? aggregate.Flatten().InnerExceptions.ToArray()
                : new[] { error };
        }
    }

    public static async Task RunAsync()
    {
        bool baseline = Environment.GetEnvironmentVariable("MMS119_BASELINE") == "1";
        var ws = new TabWorkspace<Session>(() => { });
        var session = new Session();
        var property = new InvalidOperationException("property119");
        var collection = new InvalidOperationException("collection119");
        var selection = new InvalidOperationException("selection119");
        var release = new InvalidOperationException("release119");
        int properties = 0, collections = 0, selected = 0, released = 0;
        var pn = (INotifyPropertyChanged)ws.Items;
        var cn = (INotifyCollectionChanged)ws.Items;
        PropertyChangedEventHandler badProperty = (_, _) => throw property;
        PropertyChangedEventHandler goodProperty = (_, _) => properties++;
        NotifyCollectionChangedEventHandler badCollection = (_, _) => throw collection;
        NotifyCollectionChangedEventHandler goodCollection = (_, _) => collections++;
        pn.PropertyChanged += badProperty;
        pn.PropertyChanged += goodProperty;
        cn.CollectionChanged += badCollection;
        cn.CollectionChanged += goodCollection;
        Action badSelection = () => throw selection;
        ws.SelectionChanged += badSelection;
        ws.SelectionChanged += () => selected++;
        var errors = await Capture(() => { ws.Open("one", () => session); return Task.CompletedTask; });
        Check(errors.Contains(property) && errors.Contains(collection) == !baseline && errors.Contains(selection) == !baseline, "OPEN_FAULTS");
        Check(ws.Items.Count == 1 && ReferenceEquals(ws.Items[0].Session, session), "OPEN_COMMIT");
        Check((ws.Selected != null) == !baseline && properties == (baseline ? 0 : 2) &&
            collections == (baseline ? 0 : 1) && selected == (baseline ? 0 : 1), "OPEN_NOTICES");
        pn.PropertyChanged -= badProperty;
        cn.CollectionChanged -= badCollection;
        ws.SelectionChanged -= badSelection;
        ws.Select("one");
        Check(ReferenceEquals(ws.Selected.Session, session) && selected == (baseline ? 1 : 2), "RETRY_SELECTION");
        ws.Releasing += _ => throw release;
        ws.Releasing += _ => released++;
        pn.PropertyChanged += badProperty;
        cn.CollectionChanged += badCollection;
        errors = await Capture(() => ws.CloseAsync("one"));
        Check(errors.Contains(release) && errors.Contains(property) == !baseline && errors.Contains(collection) == !baseline, "REMOVE_FAULTS");
        Check(session.Closed == 1 && ws.Items.Count == 0 && ws.Selected == null &&
            released == (baseline ? 0 : 1), "REMOVE_OWNERSHIP");
        pn.PropertyChanged -= badProperty;
        cn.CollectionChanged -= badCollection;
        await ws.ShutdownAsync();

        var batch = new TabWorkspace<Session>(() => { });
        var first = new Session();
        var last = new Session();
        var intruder = new Session();
        first.Closing = () =>
        {
            batch.Open("intruder", () => intruder);
            return Task.CompletedTask;
        };
        batch.Open("first", () => first);
        batch.Open("last", () => last);
        errors = await Capture(batch.CloseAllAsync);
        Check(first.Closed == 1 && last.Closed == 1, "BATCH_ORIGINAL_DRAIN");
        Check(batch.Items.Count == (baseline ? 1 : 0) && errors.Any(e => e is InvalidOperationException) == !baseline, "BATCH_REENTRY");
        await batch.ShutdownAsync();

        var closing = new TabWorkspace<Session>(() => { });
        var gate = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var child = new Session { Closing = () => gate.Task };
        closing.Open("pending", () => child);
        var one = closing.ShutdownAsync();
        var two = closing.ShutdownAsync();
        Check(!one.IsCompleted && !two.IsCompleted && ReferenceEquals(one,two) == !baseline, "SHARED_SHUTDOWN");
        gate.SetResult(true);
        await Task.WhenAll(one,two);
        Check(child.Closed == 1, "SHUTDOWN_ONCE");
        Console.WriteLine($"CORE119_WORKSPACE_PASS baseline={baseline} selection={selected} released={released} shared={ReferenceEquals(one,two)}");
    }
}
