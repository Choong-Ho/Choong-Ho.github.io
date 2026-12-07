using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;
using MathNet.Numerics.LinearAlgebra;
using MathNet.Numerics.Statistics;

namespace MmsWebLab
{
    internal enum SpatialSeriesMode { Distance, Angle }

    // The demo wafer map uses radius-normalized coordinates (+Y down on screen).
    // The reference axis is +Y and angles increase toward +X. At the center,
    // distance is zero but angle is undefined; never fabricate an angle there.
    internal readonly record struct WaferPolar(double Distance, double Angle)
    {
        public static WaferPolar FromPosition(MapPosition p)
        {
            if (!double.IsFinite(p.X) || !double.IsFinite(p.Y))
                return new WaferPolar(double.NaN, double.NaN);
            double radius = Math.Sqrt(p.X * p.X + p.Y * p.Y);
            if (radius == 0) return new WaferPolar(0, double.NaN);
            double angle = Math.Atan2(p.X, p.Y) * (180 / Math.PI);
            if (angle < 0) angle += 360;
            return new WaferPolar(radius, angle >= 360 ? 0 : angle);
        }
    }

    // On-demand projection over the existing immutable measurement catalog and
    // group membership. No measurement objects or additional raw CD arrays.
    // Only the requested spatial axis is retained by the plot.
    internal sealed class SpatialGroupSeriesIndex
    {
        #region Fields
        private const ushort Missing = ushort.MaxValue;
        private const int Width = DistributionIndex.Width, Height = DistributionIndex.Height;
        private DistributionIndex _source;
        private GroupComparisonIndex _groups;
        private readonly ushort[][] _xByOrdinal;
        private readonly GroupSeriesIndex.Column[][] _columns;
        private readonly SpatialTrend[][] _trends;
        private DistributionIndex.PackedBins _bins = DistributionIndex.PackedBins.Empty;
        #endregion

        #region Properties
        public SpatialSeriesMode Mode
        {
            get;
        }
        public double AxisMaximum => Mode == SpatialSeriesMode.Distance ? 1 : 360;
        public int Count => _bins.Count;
        public int UndefinedCount
        {
            get;
            private set;
        }
        public IReadOnlyList<int> Keys => _bins.Keys;
        public ReadOnlySpan<int> PixelKeys => _bins.PixelKeys;
        public IReadOnlyList<OrdinalAxisTick> AxisTicks
        {
            get;
        }
        public ReadOnlySpan<GroupSeriesIndex.Column> ColumnSpan(int slot) => _columns[slot];
        public SpatialTrend TrendAt(int slot, int degree) => _trends[slot][degree - 1];
        public bool HasTrend(int degree, int focusSlot)
        {
            if (focusSlot >= 0) return TrendAt(focusSlot, degree).Degree != 0;
            for (int slot = 0; slot < _trends.Length; slot++)
                if (TrendAt(slot, degree).Degree != 0) return true;
            return false;
        }
        #endregion

        #region Constructors
        private SpatialGroupSeriesIndex(DistributionIndex source, SpatialSeriesMode mode)
        {
            _source = source;
            _groups = source.Groups;
            VisualLifetimeProbe.Track("SpatialGroupSeriesIndex", this);
            Mode = mode;
            _xByOrdinal = new ushort[_groups.Count][];
            _columns = new GroupSeriesIndex.Column[_groups.Count][];
            _trends = new SpatialTrend[_groups.Count][];
            var ticks = new OrdinalAxisTick[5];
            for (int i = 0; i < ticks.Length; i++)
            {
                double value = AxisMaximum * i / 4;
                string label = Mode == SpatialSeriesMode.Distance ? value.ToString("0.##") : value.ToString("0") + "°";
                ticks[i] = new OrdinalAxisTick(i, PixelX(value), label);
            }
            AxisTicks = _groups.Count == 0 ? Array.Empty<OrdinalAxisTick>() : ticks;
        }
        #endregion

        #region Methods
        public int PixelX(double value) => (int)Math.Round(36 + value / AxisMaximum * (Width - 55));
        public double ValueAtPixel(int pixel) => (pixel - 36) * AxisMaximum / (Width - 55);

        internal double Project(MapPosition position)
        {
            var polar = WaferPolar.FromPosition(position);
            return Mode == SpatialSeriesMode.Distance ? polar.Distance : polar.Angle;
        }

        public static SpatialGroupSeriesIndex Build(DistributionIndex source, SpatialSeriesMode mode)
        {
            var result = new SpatialGroupSeriesIndex(source, mode);
            foreach (var step in result.BuildSteps()) { }
            return result;
        }

        public static async Task<SpatialGroupSeriesIndex> BuildAsync(DistributionIndex source, SpatialSeriesMode mode,
            CancellationToken token)
        {
            token.ThrowIfCancellationRequested();
            var result = new SpatialGroupSeriesIndex(source, mode);
            try
            {
                var budget = Stopwatch.StartNew();
                foreach (var step in result.BuildSteps())
                {
                    token.ThrowIfCancellationRequested();
                    if (budget.ElapsedMilliseconds >= 4)
                    {
                        await Task.Delay(1, token);
                        budget.Restart();
                    }
                }
                token.ThrowIfCancellationRequested();
                return result;
            }
            catch
            {
                result.Release();
                throw;
            }
        }

        // The plot owns a completed projection exclusively. Release large
        // payloads even if a completed async continuation is temporarily rooted.
        internal void Release()
        {
            _bins = DistributionIndex.PackedBins.Empty;
            Array.Clear(_xByOrdinal, 0, _xByOrdinal.Length);
            Array.Clear(_columns, 0, _columns.Length);
            Array.Clear(_trends, 0, _trends.Length);
            _source = null;
            _groups = null;
        }

        private struct Aggregate
        {
            public int Count;
            public double Sum;
            public void Add(double value) { Count++; Sum += value; }
        }

        private IEnumerable<int> BuildSteps()
        {
            var slots = new PagedIdIndex<int>();
            var keys = new List<int>();
            var counts = new List<int>();
            // Geometry depends only on the synthetic die/site, not on the raw CD or seed.
            var coordinates = new double[20 * 16];
            var coordinateKnown = new bool[coordinates.Length];
            var coordinatePixels = new ushort[coordinates.Length];
            var inputSlots = new int[_groups.StoredIds];
            int processed = 0;
            for (int group = 0; group < _groups.Count; group++)
            {
                var ids = _groups.Ids(group);
                var xs = _xByOrdinal[group] = new ushort[ids.Count];
                var aggregates = new Dictionary<double, Aggregate>();
                var raw = new RunningStatistics();
                for (int ordinal = 0; ordinal < ids.Count; ordinal++)
                {
                    var row = _source.MeasurementAt(ids[ordinal]);
                    int site = row.Die * 16 + row.Y * 4 + row.X;
                    if (!coordinateKnown[site])
                    {
                        double projected = Project(MapCoordinates.Defect(row, false));
                        coordinates[site] = projected;
                        coordinatePixels[site] = double.IsFinite(projected) && projected >= 0 && projected <= AxisMaximum
                            ? (ushort)PixelX(projected) : Missing;
                        coordinateKnown[site] = true;
                    }
                    double value = coordinates[site];
                    // Out-of-domain or undefined locations are explicitly counted,
                    // not clamped to a fictitious valid position.
                    if (coordinatePixels[site] == Missing)
                    {
                        xs[ordinal] = Missing;
                        inputSlots[processed] = -1;
                        UndefinedCount++;
                    }
                    else
                    {
                        int x = coordinatePixels[site];
                        xs[ordinal] = (ushort)x;
                        int key = DistributionIndex.PixelY(row.CD) * Width + x;
                        if (!slots.TryGetValue(key, out int slot))
                        {
                            slot = keys.Count;
                            slots.Add(key, slot);
                            keys.Add(key);
                            counts.Add(0);
                        }
                        counts[slot]++;
                        inputSlots[processed] = slot;
                        aggregates.TryGetValue(value, out var aggregate);
                        aggregate.Add(row.CD);
                        aggregates[value] = aggregate;
                        raw.Push(row.CD);
                    }
                    if ((++processed & 511) == 0) yield return processed;
                }

                var ordered = new List<KeyValuePair<double, Aggregate>>(aggregates);
                ordered.Sort((a, b) => a.Key.CompareTo(b.Key));
                var columns = new List<GroupSeriesIndex.Column>();
                foreach (var item in ordered)
                {
                    int x = PixelX(item.Key);
                    int last = columns.Count - 1;
                    var a = item.Value;
                    if (last >= 0 && columns[last].X == x)
                    {
                        var c = columns[last];
                        columns[last] = new GroupSeriesIndex.Column(x, c.Count + a.Count, c.Sum + a.Sum);
                    }
                    else columns.Add(new GroupSeriesIndex.Column(x, a.Count, a.Sum));
                }
                _columns[group] = columns.ToArray();
                _trends[group] = new SpatialTrend[3];
                for (int degree = 1; degree <= 3; degree++)
                    _trends[group][degree - 1] = Fit(ordered, raw, degree);
                yield return processed;
            }

            var starts = new int[keys.Count + 1];
            var cursor = new int[keys.Count];
            for (int slot = 0; slot < keys.Count; slot++)
            {
                cursor[slot] = starts[slot];
                starts[slot + 1] = starts[slot] + counts[slot];
                if ((slot & 511) == 511) yield return slot;
            }
            var packedIds = new int[starts[^1]];
            processed = 0;
            for (int group = 0; group < _groups.Count; group++)
            {
                var ids = _groups.Ids(group);
                for (int ordinal = 0; ordinal < ids.Count; ordinal++)
                {
                    int slot = inputSlots[processed];
                    if (slot >= 0) packedIds[cursor[slot]++] = ids[ordinal];
                    if ((++processed & 511) == 0) yield return processed;
                }
            }
            _bins = new DistributionIndex.PackedBins(keys.ToArray(), starts, packedIds, slots);
        }

        // Weighted least squares at distinct physical X values is exactly the
        // raw-sample least-squares problem for coefficients. R² uses raw sample
        // variance, not variance of the averaged columns. Normalize the domain
        // and reject deficient rank; do not render a meaningless polynomial.
        private static SpatialTrend Fit(List<KeyValuePair<double, Aggregate>> ordered,
            RunningStatistics raw, int degree)
        {
            if (ordered.Count <= degree) return default;
            double minimum = ordered[0].Key, maximum = ordered[^1].Key;
            if (!(maximum > minimum)) return default;
            int n = ordered.Count;
            var design = Matrix<double>.Build.Dense(n, degree + 1);
            var target = Vector<double>.Build.Dense(n);
            for (int i = 0; i < n; i++)
            {
                var item = ordered[i];
                double weight = Math.Sqrt(item.Value.Count);
                double t = 2 * (item.Key - minimum) / (maximum - minimum) - 1;
                double power = weight;
                for (int j = 0; j <= degree; j++) { design[i, j] = power; power *= t; }
                target[i] = (item.Value.Sum / item.Value.Count - raw.Mean) * weight;
            }
            var qr = design.QR();
            double largest = 0;
            for (int j = 0; j <= degree; j++) largest = Math.Max(largest, Math.Abs(qr.R[j, j]));
            for (int j = 0; j <= degree; j++)
                if (Math.Abs(qr.R[j, j]) <= largest * 1e-10) return default;
            var coefficients = qr.Solve(target).ToArray();
            foreach (double coefficient in coefficients)
                if (!double.IsFinite(coefficient)) return default;
            double explained = 0;
            for (int i = 0; i < n; i++)
            {
                var item = ordered[i];
                double t = 2 * (item.Key - minimum) / (maximum - minimum) - 1;
                double fitted = SpatialTrend.EvaluatePolynomial(coefficients, t);
                explained += 2 * fitted * (item.Value.Sum - item.Value.Count * raw.Mean) - item.Value.Count * fitted * fitted;
            }
            double total = raw.PopulationVariance * raw.Count;
            double r2 = total > 0 ? Math.Clamp(explained / total, 0, 1) : 0;
            coefficients[0] += raw.Mean;
            return new SpatialTrend(degree, minimum, maximum, coefficients, r2);
        }

        public bool TryGetPixelSlotFromSource(int source, GroupComparisonIndex.MemberLocation member, out int key, out int slot)
        {
            int x = _xByOrdinal[member.Slot][member.Ordinal];
            key = slot = 0;
            if (x == Missing) return false;
            key = source / Width * Width + x;
            return _bins.TryGetSlot(key, out slot);
        }

        public bool TryGetPixelSlot(int id, out int key, out int slot)
        {
            key = slot = 0;
            return _groups.TryGetLocation(id, out var member) && _source.BinById.TryGetValue(id, out int source) &&
                TryGetPixelSlotFromSource(source, member, out key, out slot);
        }

        public IEnumerable<int> VisibleKeys(int focusSlot)
        {
            if (focusSlot < 0)
            {
                foreach (int key in _bins.Keys) yield return key;
                yield break;
            }
            var ids = _groups.Ids(focusSlot);
            for (int i = 0; i < ids.Count; i++)
                if (TryGetPixelSlotFromSource(_source.BinById[ids[i]], new GroupComparisonIndex.MemberLocation(focusSlot, i), out int key, out _))
                    yield return key;
        }

        private bool Includes(int id, int focusSlot, IReadOnlyList<bool> visibleGroups) =>
            (focusSlot < 0 && visibleGroups == null) || (_groups.TryGetSlot(id, out int group) &&
                (focusSlot < 0 || group == focusSlot) && (visibleGroups == null || visibleGroups[group]));

        private void Collect(int slot, int focusSlot, IReadOnlyList<bool> visibleGroups, List<int> result)
        {
            foreach (int id in _bins.GetIds(slot)) if (Includes(id, focusSlot, visibleGroups)) result.Add(id);
        }

        public int[] Hit(double x, double y, double endX, double endY, int focusSlot = -1, IReadOnlyList<bool> visibleGroups = null)
        {
            if (Count == 0 || focusSlot >= _groups.Count) return Array.Empty<int>();
            var result = new List<int>();
            if (Math.Abs(x - endX) + Math.Abs(y - endY) < 5)
            {
                double best = 81;
                int bestSlot = int.MaxValue;
                for (int py = Math.Max(0, (int)Math.Floor(y - 9)); py <= Math.Min(Height - 1, (int)Math.Ceiling(y + 9)); py++)
                for (int px = Math.Max(0, (int)Math.Floor(x - 9)); px <= Math.Min(Width - 1, (int)Math.Ceiling(x + 9)); px++)
                {
                    double dx = px - x, dy = py - y, distance = dx * dx + dy * dy;
                    if (distance > best || !_bins.TryGetSlot(py * Width + px, out int slot) ||
                        (distance == best && slot >= bestSlot)) continue;
                    bool visible = focusSlot < 0 && visibleGroups == null;
                    if (!visible)
                        foreach (int id in _bins.GetIds(slot))
                            if (Includes(id, focusSlot, visibleGroups)) { visible = true; break; }
                    if (visible) { best = distance; bestSlot = slot; }
                }
                if (bestSlot != int.MaxValue) Collect(bestSlot, focusSlot, visibleGroups, result);
                return result.ToArray();
            }
            int left = Math.Max(0, (int)Math.Ceiling(Math.Min(x, endX)));
            int right = Math.Min(Width - 1, (int)Math.Floor(Math.Max(x, endX)));
            int top = Math.Max(0, (int)Math.Ceiling(Math.Min(y, endY)));
            int bottom = Math.Min(Height - 1, (int)Math.Floor(Math.Max(y, endY)));
            if (left > right || top > bottom) return Array.Empty<int>();
            if ((long)(right - left + 1) * (bottom - top + 1) >= Count)
            {
                for (int slot = 0; slot < Count; slot++)
                {
                    int key = _bins.Keys[slot];
                    int px = key % Width, py = key / Width;
                    if (px >= left && px <= right && py >= top && py <= bottom) Collect(slot, focusSlot, visibleGroups, result);
                }
            }
            else
            {
                for (int py = top; py <= bottom; py++)
                for (int px = left; px <= right; px++)
                    if (_bins.TryGetSlot(py * Width + px, out int slot)) Collect(slot, focusSlot, visibleGroups, result);
            }
            return result.ToArray();
        }
        #endregion
    }

    internal readonly record struct SpatialTrend(int Degree, double Minimum, double Maximum,
        double[] Coefficients, double RSquared)
    {
        public double Slope => Degree == 1 ? 2 * Coefficients[1] / (Maximum - Minimum) : 0;
        public double Evaluate(double x) => EvaluatePolynomial(Coefficients, 2 * (x - Minimum) / (Maximum - Minimum) - 1);
        internal static double EvaluatePolynomial(double[] coefficients, double t)
        {
            double value = 0;
            for (int i = coefficients.Length - 1; i >= 0; i--) value = value * t + coefficients[i];
            return value;
        }
    }
}
