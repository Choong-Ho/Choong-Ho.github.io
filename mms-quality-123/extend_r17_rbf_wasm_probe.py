from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
s=p.read_text()
s=s.replace('using System;', 'using System;\nusing System.Diagnostics;\nusing System.Linq;\nusing System.Threading;',1)
a='        [JSExport]\n        public static void BeginVisualObservation()'
assert s.count(a)==1
b='''        // Independent probe build only; not a product runtime diagnostic.
        private static (MapPosition Position, double Value)[] ProbeSamples(int count)
        {
            return Enumerable.Range(0, count).Select(i =>
            {
                double x = (i % 16 - 7.5) * .12;
                double y = (i / 16 - 3.5) * .24;
                return (new MapPosition(x,y), 30d + 1.4*x - .8*y + .15*(x*x+y*y) + Math.Exp(-9*(x*x+y*y)));
            }).ToArray();
        }

        [JSExport]
        public static async Task<string> ProbeRbfPreparation(bool candidate, int count)
        {
            if (count != 16 && count != 117 && count != 128) throw new ArgumentOutOfRangeException(nameof(count));
            var samples = ProbeSamples(count);
            await Task.Delay(1);
            long before = GC.GetAllocatedBytesForCurrentThread();
            long start = Stopwatch.GetTimestamp();
            bool usesRbf;
            double rmse;
            double value;
            if (candidate)
            {
                var fit = await SpatialFieldInterpolator.CreateAsync(samples);
                usesRbf = fit.UsesRbf;
                rmse = fit.RbfValidationRmse;
                value = fit.Evaluate(.175,-.325);
            }
            else
            {
                var fit = new LegacySpatialFieldInterpolator(samples);
                usesRbf = fit.UsesRbf;
                rmse = fit.RbfValidationRmse;
                value = fit.Evaluate(.175,-.325);
            }
            double elapsed = Stopwatch.GetElapsedTime(start).TotalMilliseconds;
            long allocated = GC.GetAllocatedBytesForCurrentThread() - before;
            return FormattableString.Invariant($"{elapsed:R}|{allocated}|{usesRbf}|{rmse:R}|{value:R}");
        }

        [JSExport]
        public static async Task<string> ProbeRbfPreparationCancellation(int count)
        {
            var samples = ProbeSamples(count);
            using var cancellation = new CancellationTokenSource();
            cancellation.CancelAfter(1);
            long start = Stopwatch.GetTimestamp();
            try
            {
                await SpatialFieldInterpolator.CreateAsync(samples, cancellation.Token);
                return FormattableString.Invariant($"completed|{Stopwatch.GetElapsedTime(start).TotalMilliseconds:R}");
            }
            catch (OperationCanceledException)
            {
                return FormattableString.Invariant($"cancelled|{Stopwatch.GetElapsedTime(start).TotalMilliseconds:R}");
            }
        }

'''
p.write_text(s.replace(a,b+a))
(root/'projects/MmsWebLab.Browser/LegacySpatialFieldInterpolator.cs').write_bytes((root/'verification/CoreTests/LegacySpatialFieldInterpolator.cs').read_bytes())
