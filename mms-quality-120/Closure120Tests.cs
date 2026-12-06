using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;
using MmsWebLab;

internal static class Closure120Tests
{
    private sealed class Session : ITabSession
    {
        public string Title => "sample";
        public bool IsPinned => false;

        public Task CloseAsync() => Task.CompletedTask;
    }

    private static void Check(bool condition, string name)
    {
        if (!condition)
        {
            throw new InvalidOperationException("CLOSURE120_" + name);
        }
    }

    public static async Task RunAsync()
    {
        var ws = new TabWorkspace<Session>(() => { }, 2);
        Check(ws.TryCheckOpen("one", out var reason) && reason == null, "ADMIT_FIRST");
        ws.AddDeferred("one", "one", false, () => new Session());
        ws.AddDeferred("two", "two", false, () => new Session());
        Check(!ws.TryCheckOpen("three", out reason) && reason.Contains("2"), "NORMAL_CAPACITY");
        Check(ws.TryCheckOpen("one", out reason), "EXISTING_KEY_AT_CAPACITY");
        Check(ws.Items.Count == 2 && ws.Selected == null && ws.Items.All(x => !x.IsRealized), "NO_REALIZATION_ON_CHECK");
        await ws.CloseAsync("two");
        Check(ws.TryCheckOpen("three", out reason), "CAPACITY_RECOVERED");
        await ws.ShutdownAsync();
        Check(!ws.TryCheckOpen("one", out reason), "SHUTDOWN_DENIED");

        var state = new AnalysisState(100000);
        int checks = 0;
        var random = new Random(120);
        foreach (bool die in new[] { false, true })
        {
            var rows = state.DetailRows.Where(r => r.Lot == 0 && (!die || r.Die == 0)).ToArray();
            var map = await MapSampleBuilder.BuildAsync(rows, die, CancellationToken.None);
            int bound = die ? 64 : 320;
            Check(map.Samples.Length <= bound && map.Regions.Length <= (die ? 16 : 20), "SAMPLE_BOUND");
            for (int i = 0; i < 1000; i++)
            {
                double x = random.NextDouble()*2.4-1.2;
                double y = random.NextDouble()*2.4-1.2;
                var expected = map.Samples.Select(s => (S:s,D:(s.Position.X-x)*(s.Position.X-x)+(s.Position.Y-y)*(s.Position.Y-y)))
                    .Where(s => s.D < 0.012).OrderBy(s => s.D).FirstOrDefault().S;
                Check(ReferenceEquals(expected, MapHitTest.FindNearestSample(map.Samples,x,y)), "POINT_ORACLE");
                var region = map.Regions.FirstOrDefault(r => Math.Abs(r.Position.X-x)<=MapCoordinates.CellSize(die)/2 &&
                    Math.Abs(r.Position.Y-y)<=MapCoordinates.CellSize(die)/2);
                Check(ReferenceEquals(region, MapHitTest.FindRegion(map.Regions,MapCoordinates.CellSize(die),x,y)), "REGION_ORACLE");
                var closest = map.Regions.OrderBy(r => (r.Position.X-x)*(r.Position.X-x)+(r.Position.Y-y)*(r.Position.Y-y)).FirstOrDefault();
                Check(ReferenceEquals(closest, MapHitTest.FindNearestRegion(map.Regions,x,y)), "FOCUS_ORACLE");
                checks += 3;
            }

            var samples = map.Samples.Select(s => (s.Position,s.Average)).ToArray();
            foreach (int size in new[] { 48, 128 })
            {
                var field = await CduField.CreateAsync(samples, die, size, CancellationToken.None);
                var sync = CduField.Create(rows, die, size);
                var pixels = new int[size*size];
                var reference = new int[pixels.Length];
                foreach (string palette in new[] {"Thermal","Blue"})
                {
                    field.ColorizeTo(pixels,25,37,palette);
                    sync.ColorizeTo(reference,25,37,palette);
                    Check(pixels.SequenceEqual(reference), "CDU_PIXEL_EQUIVALENCE");
                    checks += pixels.Length;
                }
            }
            Console.WriteLine($"CLOSURE120_GEOMETRY die={die} rows={rows.Length} samples={map.Samples.Length} regions={map.Regions.Length}");
        }

        var preview = await CduField.CreatePreviewAsync(640,95,48,CancellationToken.None);
        var expectedPreview = CduField.Create(Enumerable.Range(0,640).Where(id => id%2==0).Select(id => new Measurement(id,95)),false,48);
        var a = new int[48*48];
        var b = new int[a.Length];
        preview.ColorizeTo(a,25,37);
        expectedPreview.ColorizeTo(b,25,37);
        Check(a.SequenceEqual(b), "PREVIEW_EQUIVALENCE");
        using var cancelled = new CancellationTokenSource();
        cancelled.Cancel();
        try
        {
            await CduField.CreatePreviewAsync(640,95,128,cancelled.Token);
            throw new InvalidOperationException("CLOSURE120_CANCEL_NOT_OBSERVED");
        }
        catch (OperationCanceledException)
        {
        }
        Console.WriteLine($"CORE120_CLOSURE_PASS comparisons={checks+a.Length}");
    }
}
