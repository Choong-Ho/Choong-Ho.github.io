using System;
using System.Threading.Tasks;
using IndependentDemo.Core;

var workspace = new TabWorkspace<ITabSession>(() => { }, 8);
int constructed = 0;
int closed = 0;
int selectionEvents = 0;
workspace.SelectionChanged += () => selectionEvents++;
ITabSession Create(string title)
{
    constructed++;
    return new Session(title, () => closed++);
}
void Assert(bool condition, string name)
{
    if (!condition) throw new InvalidOperationException(name);
    Console.WriteLine("PASS " + name);
}
var a = workspace.AddDeferred("a", "A", false, () => Create("A"));
Assert(workspace.Selected == null && a.Session == null && constructed == 0 && selectionEvents == 0, "first add is metadata only");
var b = workspace.AddDeferred("b", "B", false, () => Create("B"));
workspace.Select("a");
var first = a.Session;
Assert(workspace.Selected == a && constructed == 1 && selectionEvents == 1 && b.Session == null, "explicit first select realizes exactly one session");
var c = workspace.AddDeferred("c", "C", false, () => Create("C"));
Assert(workspace.Selected == a && constructed == 1 && selectionEvents == 1, "add preserves active session");
workspace.Move("c", 0);
Assert(workspace.Selected == a && constructed == 1, "reorder does not activate");
await workspace.CloseAsync("c");
Assert(closed == 0 && constructed == 1, "unopened removal does not construct or dispose a session");
workspace.Select("b");
workspace.Select("a");
Assert(constructed == 2 && ReferenceEquals(first, a.Session), "reselection reuses session");
var d = workspace.AddDeferred("d", "D", false, () => Create("D"));
await workspace.CloseAsync("a");
Assert(workspace.Selected == b && d.Session == null && closed == 1, "selected close chooses only a realized survivor");
await workspace.CloseAsync("b");
Assert(workspace.Selected == null && constructed == 2 && closed == 2, "closing last active session does not open pending report");
await workspace.CloseAllAsync();
Assert(workspace.Items.Count == 0 && constructed == 2 && closed == 2, "close all releases deferred factories without invoking them");
var explicitOpen = workspace.Open("preview", () => Create("Preview"));
Assert(workspace.Selected == explicitOpen && constructed == 3, "explicit preview open preserves original navigation");
workspace.Open("preview", () => throw new Exception("unexpected duplicate"));
Assert(constructed == 3, "preview key reuse");
await workspace.CloseAllAsync();
Assert(closed == 3, "realized sessions close exactly once");

sealed class Session : ITabSession
{
    private readonly Action _close;
    public string Title { get; }
    public bool IsPinned => false;
    public Session(string title, Action close)
    {
        Title = title;
        _close = close;
    }
    public Task CloseAsync()
    {
        _close();
        return Task.CompletedTask;
    }
}
