using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 그룹별 순번을 공통 X축에 놓는다. 원시 Y와 그룹의 연속 ID 배열은
    // 기존 인덱스를 공유하고, 추가로 보유하는 것은 점유 픽셀과 희소 X 집계뿐이다.
    public sealed record OrdinalAxisTick(int Ordinal, int Pixel, string ValueLabel = null)
    {
        public string Label => ValueLabel ?? Ordinal.ToString("N0");
    }

    internal sealed class GroupSeriesIndex
    {
        internal readonly record struct Column(int X, int Count, double Sum)
        {
            public double Mean => Sum / Count;
        }
        private GroupComparisonIndex _groups;
        private PagedIdIndex<int> _sourceBins;
        private readonly PagedIdIndex<int> _slots = new PagedIdIndex<int>();
        private int[] _keys = Array.Empty<int>();
        private Column[][] _columns = Array.Empty<Column[]>();
        internal readonly record struct Trend(double Start, double End, double Slope, double RSquared);
        private Trend[] _trends = Array.Empty<Trend>();
        private PolynomialTrend[] _quadratic = Array.Empty<PolynomialTrend>();
        private PolynomialTrend[] _cubic = Array.Empty<PolynomialTrend>();

        // Discrete orthogonal basis on the symmetric normalized ordinal domain.
        // Only six accumulated moments per group; no second copy of raw samples.
        internal readonly record struct PolynomialTrend(int Degree, double Mean, double Linear,
            double Quadratic, double Cubic, double MeanSquare, double CubicRatio, double RSquared)
        {
            public double Evaluate(double t) => Mean + Linear * t +
                Quadratic * (t*t - MeanSquare) + Cubic * (t*t*t - CubicRatio*t);
        }

        private struct Moments
        {
            private double _s2, _s4, _s6, _v1, _v2, _v3;

            public void Add(double t, double residual)
            {
                double t2 = t*t;
                _s2 += t2; _s4 += t2*t2; _s6 += t2*t2*t2;
                _v1 += t*residual; _v2 += t2*residual; _v3 += t2*t*residual;
            }

            public PolynomialTrend Fit(int degree, int count, double mean, double yy)
            {
                if (count <= degree || _s2 <= 0) return default;
                double m2 = _s2 / count;
                double norm2 = _s4 - _s2*m2;
                double ratio = _s4 / _s2;
                double norm3 = _s6 - _s4*ratio;
                if (norm2 <= 1e-12 || (degree == 3 && norm3 <= 1e-12)) return default;
                double c1 = _v1 / _s2, c2 = _v2 / norm2;
                double v3 = _v3 - ratio*_v1;
                double c3 = degree == 3 ? v3 / norm3 : 0;
                double explained = c1*_v1 + c2*_v2 + c3*v3;
                double r2 = yy > 0 ? Math.Clamp(explained/yy, 0, 1) : 0;
                return new PolynomialTrend(degree, mean, c1, c2, c3, m2, ratio, r2);
            }
        }

        public PolynomialTrend PolynomialAt(int slot, int degree) =>
            degree == 2 ? _quadratic[slot] : _cubic[slot];
        public Trend TrendAt(int slot) => _trends[slot];
        public bool HasTrend => MaximumCount > 1;
        public int MaximumCount
        {
            get;
            private set;
        }
        public IReadOnlyList<OrdinalAxisTick> AxisTicks
        {
            get;
            private set;
        } = Array.Empty<OrdinalAxisTick>();

        public static OrdinalAxisTick[] CreateTicks(int count)
        {
            if (count <= 0) return Array.Empty<OrdinalAxisTick>();
            int ticks = Math.Min(count, 5);
            var result = new OrdinalAxisTick[ticks];
            for (int i = 0; i < ticks; i++)
            {
                int ordinal = (int)Math.Round((double)i * (count - 1) / Math.Max(1, ticks - 1));
                result[i] = new OrdinalAxisTick(ordinal + 1, DistributionIndex.PixelX(ordinal, count));
            }
            return result;
        }
        public int Count => _keys.Length;
        public IReadOnlyList<int> Keys => _keys;
        internal ReadOnlySpan<int> PixelKeys => _keys;
        public IReadOnlyList<Column> Columns(int slot) => _columns[slot];
        internal ReadOnlySpan<Column> ColumnSpan(int slot) => _columns[slot];
        public int PixelX(int ordinal) => DistributionIndex.PixelX(ordinal, MaximumCount);

        // Job/Group 키로 색을 결정하므로 제외/복원 후에도 남은 그룹의 색이 바뀌지 않는다.
        private static readonly uint[] Palette = {
            0x1d4ed8u,0x0f766eu,0xb45309u,0xb91c1cu,0x4338cau,0x047857u,
            0x0369a1u,0xa21cafu,0x9a3412u,0x4d7c0fu,0xbe185du,0x334155u,
            0x2563ebu,0x0d9488u,0x92400eu,0x991b1bu,0x6366f1u,0x15803du,
            0x0891b2u,0x86198fu,0xc2410cu,0x365314u,0x9d174du,0x475569u,
            0x1e40afu,0x115e59u,0xca8a04u,0xdc2626u,0x3730a3u,0x166534u,
            0x155e75u,0xc026d3u,0x7c2d12u,0x65a30du,0xdb2777u,0x64748bu };
        public static uint SeriesColor(GroupComparisonIndex.Key key)
        {
            long ordinal = ((long)key.Job - 1) * 3 + key.Group - 1;
            return Palette[(int)((ordinal % Palette.Length + Palette.Length) % Palette.Length)];
        }

        public IEnumerable<int> BuildSteps(GroupComparisonIndex groups, PagedIdIndex<int> sourceBins,
            int[] groupSlots, double[] samples)
        {
            _groups = groups;
            _sourceBins = sourceBins;
            var columns = new List<Column>[groups.Count];
            for (int slot = 0; slot < groups.Count; slot++)
            {
                MaximumCount = Math.Max(MaximumCount, groups[slot].Count);
                columns[slot] = new List<Column>();
            }
            AxisTicks = CreateTicks(MaximumCount);
            var centeredXY = new double[groups.Count];
            var moments = new Moments[groups.Count];
            var keys = new List<int>();
            var ordinals = new int[groups.Count];
            for (int i = 0; i < samples.Length; i++)
            {
                int groupSlot = groupSlots[i];
                int ordinal = ordinals[groupSlot]++;
                var statistics = groups[groupSlot];
                double sample = samples[i];
                double centered = ordinal - (statistics.Count - 1) * .5;
                double residual = sample - statistics.Mean;
                centeredXY[groupSlot] += centered * residual;
                if (statistics.Count > 2)
                    moments[groupSlot].Add(2 * centered / (statistics.Count - 1), residual);
                int x = PixelX(ordinal);
                int key = DistributionIndex.PixelY(sample) * DistributionIndex.Width + x;
                if (!_slots.TryGetValue(key, out _))
                {
                    _slots.Add(key, keys.Count);
                    keys.Add(key);
                }
                var series = columns[groupSlot];
                int last = series.Count - 1;
                if (last >= 0 && series[last].X == x)
                {
                    var c = series[last];
                    series[last] = new Column(x, c.Count + 1, c.Sum + samples[i]);
                }
                else series.Add(new Column(x, 1, samples[i]));
                if ((i & 511) == 511) yield return i;
            }
            _keys = keys.ToArray();
            _columns = new Column[groups.Count][];
            _trends = new Trend[groups.Count];
            _quadratic = new PolynomialTrend[groups.Count];
            _cubic = new PolynomialTrend[groups.Count];
            for (int slot = 0; slot < groups.Count; slot++)
            {
                _columns[slot] = columns[slot].ToArray();
                var group = groups[slot];
                double n = group.Count;
                double xx = n * (n * n - 1) / 12;
                double yy = n * Math.Pow(group.ThreeSigma / 3, 2);
                double slope = xx > 0 ? centeredXY[slot] / xx : 0;
                double half = slope * (n - 1) * .5;
                double r2 = xx > 0 && yy > 0 ? Math.Clamp(slope * centeredXY[slot] / yy, 0, 1) : 0;
                _trends[slot] = new Trend(group.Mean - half, group.Mean + half, slope, r2);
                _quadratic[slot] = moments[slot].Fit(2, group.Count, group.Mean, yy);
                _cubic[slot] = moments[slot].Fit(3, group.Count, group.Mean, yy);
            }
        }

        public bool TryGetPixelSlot(int id, out int key, out int slot)
        {
            key = slot = 0;
            if (_groups == null || !_groups.TryGetLocation(id, out var member) ||
                !_sourceBins.TryGetValue(id, out int source)) return false;
            return TryGetPixelSlotFromSource(source, member.Ordinal, out key, out slot);
        }

        // 선택 경로가 이미 확인한 그룹 순번과 원래 픽셀을 전달한다.
        // ID 역색인을 다시 조회하거나 새로운 ID별 매핑을 보유하지 않는다.
        public bool TryGetPixelSlotFromSource(int source, int ordinal, out int key, out int slot)
        {
            key = source / DistributionIndex.Width * DistributionIndex.Width + PixelX(ordinal);
            return _slots.TryGetValue(key, out slot);
        }

        internal bool TryGetOrdinalPixelSlot(int id, int ordinal, out int key, out int slot)
        {
            key = slot = 0;
            return _sourceBins.TryGetValue(id, out int source) &&
                TryGetPixelSlotFromSource(source, ordinal, out key, out slot);
        }

        public IEnumerable<int> VisibleKeys(int focusSlot)
        {
            if (focusSlot < 0)
            {
                foreach (int key in _keys) yield return key;
                yield break;
            }
            if (_groups == null || focusSlot >= _groups.Count) yield break;
            var ids = _groups.Ids(focusSlot);
            for (int ordinal = 0; ordinal < ids.Count; ordinal++)
                yield return _sourceBins[ids[ordinal]] / DistributionIndex.Width * DistributionIndex.Width + PixelX(ordinal);
        }

        public int[] Hit(double x, double y, double endX, double endY, int focusSlot = -1, IReadOnlyList<bool> visibleGroups = null)
        {
            const int width = DistributionIndex.Width, height = DistributionIndex.Height;
            if (Count == 0 || focusSlot >= _groups.Count) return Array.Empty<int>();
            if (Math.Abs(x - endX) + Math.Abs(y - endY) < 5)
            {
                double best = 81;
                int bestSlot = int.MaxValue;
                if (focusSlot >= 0 || visibleGroups != null)
                {
                    int firstGroup = focusSlot >= 0 ? focusSlot : 0;
                    int lastGroup = focusSlot >= 0 ? focusSlot + 1 : _groups.Count;
                    for (int group = firstGroup; group < lastGroup; group++)
                    {
                        if (visibleGroups != null && !visibleGroups[group]) continue;
                        var ids = _groups.Ids(group);
                    int first = LowerBound(ids.Count, (int)Math.Floor(x - 9));
                    int end = LowerBound(ids.Count, (int)Math.Ceiling(x + 9) + 1);
                    for (int i = first; i < end; i++)
                    {
                        if (!TryGetOrdinalPixelSlot(ids[i], i, out int candidateKey, out int slot)) continue;
                        double dx = candidateKey % width - x, dy = candidateKey / width - y, distance = dx*dx + dy*dy;
                        if (distance <= best && (distance < best || slot < bestSlot))
                        { best = distance; bestSlot = slot; }
                    }
                    }
                }
                else
                for (int py = Math.Max(0, (int)Math.Floor(y - 9)); py <= Math.Min(height - 1, (int)Math.Ceiling(y + 9)); py++)
                for (int px = Math.Max(0, (int)Math.Floor(x - 9)); px <= Math.Min(width - 1, (int)Math.Ceiling(x + 9)); px++)
                {
                    double dx = px - x, dy = py - y, distance = dx * dx + dy * dy;
                    if (distance <= best && _slots.TryGetValue(py * width + px, out int slot) &&
                        (distance < best || slot < bestSlot))
                    {
                        best = distance;
                        bestSlot = slot;
                    }
                }
                if (bestSlot == int.MaxValue) return Array.Empty<int>();
                int key = _keys[bestSlot];
                return CollectIds(key % width, key % width, key / width, key / width, focusSlot, visibleGroups);
            }
            int left = Math.Max(0, (int)Math.Ceiling(Math.Min(x, endX)));
            int right = Math.Min(width - 1, (int)Math.Floor(Math.Max(x, endX)));
            int top = Math.Max(0, (int)Math.Ceiling(Math.Min(y, endY)));
            int bottom = Math.Min(height - 1, (int)Math.Floor(Math.Max(y, endY)));
            return left <= right && top <= bottom ? CollectIds(left, right, top, bottom, focusSlot, visibleGroups) : Array.Empty<int>();
        }

        // X는 각 그룹에서 단조 증가한다. 좁은 선택에서는 이분 탐색으로
        // 해당 순번 범위만 읽고, 겹친 점도 원래 ID를 전부 반환한다.
        private int LowerBound(int count, int x)
        {
            int lo = 0, hi = count;
            while (lo < hi)
            {
                int mid = lo + (hi - lo) / 2;
                if (PixelX(mid) < x) lo = mid + 1;
                else hi = mid;
            }
            return lo;
        }

        private int[] CollectIds(int left, int right, int top, int bottom, int focusSlot, IReadOnlyList<bool> visibleGroups)
        {
            var result = new List<int>();
            int startSlot = focusSlot < 0 ? 0 : focusSlot;
            int endSlot = focusSlot < 0 ? _groups.Count : focusSlot + 1;
            for (int slot = startSlot; slot < endSlot; slot++)
            {
                if (visibleGroups != null && !visibleGroups[slot]) continue;
                var ids = _groups.Ids(slot);
                int first = LowerBound(ids.Count, left), end = LowerBound(ids.Count, right + 1);
                for (int i = first; i < end; i++)
                {
                    int id = ids[i], py = _sourceBins[id] / DistributionIndex.Width;
                    if (py >= top && py <= bottom) result.Add(id);
                }
            }
            return result.ToArray();
        }
    }
}
