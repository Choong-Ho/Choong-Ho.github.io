using System;
using System.Collections.Generic;
using System.Collections;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;
using MathNet.Numerics.Statistics;

namespace MmsWebLab
{
    // 차트 픽셀 버킷과 계측 ID는 UI 비트맵과 분리한다. 준비 완료 시에만 새 인덱스를 게시한다.
    internal sealed class DistributionIndex
    {
        #region Fields
        public const int Width = 920;
        public const int Height = 230;
        private readonly IReadOnlyList<Measurement> _catalog;
        private readonly PagedIdIndex<Measurement> _standaloneRows;
        #endregion

        #region Properties
        public PackedBins Bins
        {
            get;
            private set;
        } = PackedBins.Empty;

        public PagedIdIndex<int> BinById
        {
            get;
        } = new PagedIdIndex<int>();

        public double Mean => Summary.Mean;
        // 숫자 집계는 픽셀 좌표와 분리한다. 준비 시 한 번 계산하고 모드 전환에서는 재사용한다.
        public readonly record struct SummaryValues(int Count, double Mean, double Min,
            double Q1, double Median, double Q3, double Max, double ThreeSigma,
            double TrendStart, double TrendEnd, double TrendSlope, double RSquared);

        public SummaryValues Summary
        {
            get;
            private set;
        }
        public HistogramIndex Histogram
        {
            get;
        } = new HistogramIndex();
        public GroupComparisonIndex Groups
        {
            get;
        } = new GroupComparisonIndex();
        public GroupSeriesIndex GroupSeries
        {
            get;
        } = new GroupSeriesIndex();
        private double[] _columnMeans = Array.Empty<double>();
        public double ColumnMean(int x) => _columnMeans.Length == Width ? _columnMeans[x] : double.NaN;
        public static int PixelX(int order, int count) =>
            (int)Math.Round(36 + (double)order / Math.Max(1, count - 1) * (Width - 55));
        public static int PixelY(double cd) =>
            Math.Clamp((int)Math.Round(25 + (36 - cd) * 22.5), 0, Height - 1);
        #endregion

        #region Constructors
        public DistributionIndex(IReadOnlyList<Measurement> catalog = null)
        {
            _catalog = catalog;
            if (catalog == null) _standaloneRows = new PagedIdIndex<Measurement>();
        }
        #endregion

        #region Methods
        internal Measurement MeasurementAt(int id)
        {
            var row = _catalog == null ? _standaloneRows[id] : _catalog[id];
            if (row.Id != id) throw new InvalidOperationException("Measurement catalog ID mismatch.");
            return row;
        }

        public static DistributionIndex Build(Measurement[] rows)
        {
            var index = new DistributionIndex();
            foreach (var step in index.BuildSteps(rows, rows.Length))
            {
            }
            return index;
        }

        public static Task<DistributionIndex> BuildAsync(Measurement[] rows, CancellationToken token) => BuildAsync(rows, rows.Length, token);

        public static async Task<DistributionIndex> BuildAsync(IEnumerable<Measurement> rows, int count, CancellationToken token,
            IReadOnlyList<Measurement> catalog = null)
        {
            token.ThrowIfCancellationRequested();
            var index = new DistributionIndex(catalog);
            var budget = Stopwatch.StartNew();
            foreach (var step in index.BuildSteps(rows, count))
            {
                token.ThrowIfCancellationRequested();
                if (budget.ElapsedMilliseconds >= 4)
                {
                    await Task.Delay(1, token);
                    budget.Restart();
                }
            }
            token.ThrowIfCancellationRequested();
            return index;
        }

        // 한 번의 원본 열거로 ID와 버킷 슬롯을 수집하고, 두 번째 배열 순회로
        // 각 픽셀의 ID를 연속 저장한다. 준비 도중에도 기존 게시 인덱스는 유지된다.
        private IEnumerable<int> BuildSteps(IEnumerable<Measurement> rows, int count)
        {
            if (count < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(count));
            }

            var slots = new PagedIdIndex<int>();
            var keys = new List<int>();
            var counts = new List<int>();
            var inputIds = new int[count];
            var inputSlots = new int[count];
            var groupSlots = new int[count];
            var groupBuilder = new GroupComparisonIndex.Builder();
            // Math.NET의 안정적인 누적 통계와 정확한 R8 사분위수. 임시 원시값 배열은
            // 인덱스 작성 중에만 소유하며 ID 배열을 재정렬하지 않는다.
            var statistics = new RunningStatistics();
            var samples = new double[count];
            var columnSums = new double[Width];
            var columnCounts = new int[Width];
            double center = (count - 1) / 2d;
            double cross = 0;
            int i = 0;
            foreach (var row in rows)
            {
                if (i >= count)
                {
                    throw new InvalidOperationException("Distribution scope count changed during preparation.");
                }

                int x = PixelX(i, count);
                int y = PixelY(row.CD);
                columnSums[x] += row.CD;
                columnCounts[x]++;
                samples[i] = row.CD;
                statistics.Push(row.CD);
                // X는 현재 분석 범위 내 순서(0..n-1). 중심화한 최소제곱의 충분통계.
                cross += (i - center) * row.CD;
                int key = y * Width + x;
                if (!slots.TryGetValue(key, out int slot))
                {
                    slot = keys.Count;
                    slots.Add(key, slot);
                    keys.Add(key);
                    counts.Add(0);
                }

                counts[slot]++;
                inputIds[i] = row.Id;
                // Production Report supplies its catalog; only the standalone
                // builder needs an ID lookup for non-contiguous input arrays.
                _standaloneRows?.Add(row.Id, row);
                groupSlots[i] = groupBuilder.Add(row);
                inputSlots[i] = slot;
                BinById.Add(row.Id, key);
                if ((++i & 511) == 0)
                {
                    yield return i;
                }
            }

            if (i != count)
            {
                throw new InvalidOperationException("Distribution scope count changed during preparation.");
            }

            var starts = new int[keys.Count + 1];
            var cursor = new int[keys.Count];
            for (int slot = 0; slot < keys.Count; slot++)
            {
                cursor[slot] = starts[slot];
                starts[slot + 1] = starts[slot] + counts[slot];
                if ((slot & 511) == 511)
                {
                    yield return slot;
                }
            }

            var ids = new int[count];
            for (i = 0; i < count; i++)
            {
                ids[cursor[inputSlots[i]]++] = inputIds[i];
                if ((i & 511) == 511)
                {
                    yield return i;
                }
            }

            // samples는 아직 입력 순서 그대로다. 사분위수의 in-place 재정렬 전에
            // 기존 임시 inputSlots를 재사용하여 CD 구간의 ID 역색인을 준비한다.
            foreach (var step in Histogram.BuildSteps(samples, inputIds, inputSlots,
                count == 0 ? 0 : statistics.Minimum, count == 0 ? 0 : statistics.Maximum))
                yield return step;
            foreach (var step in groupBuilder.Complete(Groups, inputIds, groupSlots))
                yield return step;
            foreach (var step in GroupSeries.BuildSteps(Groups, BinById, groupSlots, samples))
                yield return step;
            _columnMeans = columnSums;
            for (int x = 0; x < Width; x++)
                _columnMeans[x] = columnCounts[x] == 0 ? double.NaN : columnSums[x] / columnCounts[x];
            if (count == 1)
            {
                double value = samples[0];
                Summary = new SummaryValues(1, value, value, value, value, value, value, 0,
                    value, value, 0, 0);
            }
            else if (count > 1)
            {
                // 각 선택 연산은 원시 CD 임시 배열만 변경한다. async 준비 루프에서
                // 사분위수 사이에 취소와 UI 실행 기회를 제공한다.
                double q1 = ArrayStatistics.QuantileInplace(samples, .25);
                yield return count;
                double median = ArrayStatistics.QuantileInplace(samples, .5);
                yield return count;
                double q3 = ArrayStatistics.QuantileInplace(samples, .75);
                double sxx = count * ((double)count * count - 1) / 12d;
                double syy = statistics.PopulationVariance * count;
                double slope = count > 1 ? cross / sxx : 0;
                double r2 = sxx > 0 && syy > 0 ? Math.Clamp(cross * cross / (sxx * syy), 0, 1) : 0;
                Summary = new SummaryValues(count, statistics.Mean, statistics.Minimum,
                    q1, median, q3, statistics.Maximum, 3 * statistics.PopulationStandardDeviation,
                    statistics.Mean - slope * center, statistics.Mean + slope * center, slope, r2);
            }
            Bins = new PackedBins(keys.ToArray(), starts, ids, slots);
        }

        // 실제 저장 배열은 하나씩 소유하고 조회는 복사 없이 읽기 전용 구간으로 반환한다.
        internal sealed class PackedBins : IEnumerable<KeyValuePair<int, IReadOnlyList<int>>>
        {
            #region Fields
            private readonly int[] _keys;
            private readonly int[] _starts;
            private readonly int[] _ids;
            private readonly PagedIdIndex<int> _slots;
            #endregion

            #region Properties
            public static PackedBins Empty
            {
                get;
            } = new PackedBins(Array.Empty<int>(),
                new int[1], Array.Empty<int>(), new PagedIdIndex<int>());

            public int Count => _keys.Length;

            public IReadOnlyList<int> Keys => _keys;
            internal ReadOnlySpan<int> PixelKeys => _keys;

            public int StoredIds => _ids.Length;

            public int ArrayBytes => checked((_keys.Length + _starts.Length + _ids.Length + _slots.AllocatedSlots) * sizeof(int));
            #endregion

            #region Constructors
            internal PackedBins(int[] keys, int[] starts, int[] ids, PagedIdIndex<int> slots)
            {
                _keys = keys;
                _starts = starts;
                _ids = ids;
                _slots = slots;
            }
            #endregion

            #region Methods
            public bool TryGetSlot(int key, out int slot) => _slots.TryGetValue(key, out slot);

            public bool TryGetValue(int key, out IReadOnlyList<int> ids)
            {
                if (TryGetSlot(key, out int slot))
                {
                    ids = GetIds(slot);
                    return true;
                }
                ids = null;
                return false;
            }

            public ArraySegment<int> GetIds(int slot) =>
                new ArraySegment<int>(_ids, _starts[slot], _starts[slot + 1] - _starts[slot]);

            public IEnumerator<KeyValuePair<int, IReadOnlyList<int>>> GetEnumerator()
            {
                for (int i = 0; i < _keys.Length; i++)
                {
                    yield return new KeyValuePair<int, IReadOnlyList<int>>(_keys[i], GetIds(i));
                }
            }

            IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
            #endregion
        }

        public int[] Hit(double x, double y, double endX, double endY)
        {
            if (Math.Abs(x - endX) + Math.Abs(y - endY) < 5)
            {
                double best = 81;
                IReadOnlyList<int> match = null;
                int bestSlot = int.MaxValue;
                // 정확히 반경 9인 점도 포함하고, 동거리에서는 실제 입력 순서를 보존한다.
                for (int py = Math.Max(0, (int)Math.Floor(y - 9)); py <= Math.Min(Height - 1, (int)Math.Ceiling(y + 9)); py++)
                {
                    for (int px = Math.Max(0, (int)Math.Floor(x - 9)); px <= Math.Min(Width - 1, (int)Math.Ceiling(x + 9)); px++)
                    {
                        double dx = px - x;
                        double dy = py - y;
                        double distance = dx * dx + dy * dy;
                        if (distance <= best && Bins.TryGetSlot(py * Width + px, out int slot)
                            && (distance < best || slot < bestSlot))
                        {
                            best = distance;
                            bestSlot = slot;
                            match = Bins.GetIds(slot);
                        }
                    }
                }
                if (match == null)
                {
                    return Array.Empty<int>();
                }

                var hit = new int[match.Count];
                for (int i = 0; i < hit.Length; i++)
                {
                    hit[i] = match[i];
                }
                return hit;
            }

            int left = Math.Max(0, (int)Math.Ceiling(Math.Min(x, endX)));
            int right = Math.Min(Width - 1, (int)Math.Floor(Math.Max(x, endX)));
            int top = Math.Max(0, (int)Math.Ceiling(Math.Min(y, endY)));
            int bottom = Math.Min(Height - 1, (int)Math.Floor(Math.Max(y, endY)));
            if (left > right || top > bottom)
            {
                return Array.Empty<int>();
            }
            var result = new List<int>();
            // 넓은 영역은 희소 버킷 순회, 작은 영역은 좌표 범위 직접 조회가 더 저렴하다.
            if ((long)(right - left + 1) * (bottom - top + 1) >= Bins.Count)
            {
                foreach (var pair in Bins)
                {
                    int px = pair.Key % Width;
                    int py = pair.Key / Width;
                    if (px >= left && px <= right && py >= top && py <= bottom)
                    {
                        result.AddRange(pair.Value);
                    }
                }
            }
            else
            {
                for (int py = top; py <= bottom; py++)
                {
                    for (int px = left; px <= right; px++)
                    {
                        if (Bins.TryGetValue(py * Width + px, out var ids))
                        {
                            result.AddRange(ids);
                        }
                    }
                }
            }
            return result.ToArray();
        }
        #endregion
    }
}
