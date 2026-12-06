using System;
using System.Collections.Generic;
using System.Collections;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 차트 픽셀 버킷과 계측 ID는 UI 비트맵과 분리한다. 준비 완료 시에만 새 인덱스를 게시한다.
    internal sealed class DistributionIndex
    {
        #region Fields
        public const int Width = 920;
        public const int Height = 230;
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

        public double Mean
        {
            get;
            private set;
        }
        #endregion
        #region Methods
        public static DistributionIndex Build(Measurement[] rows)
        {
            var index = new DistributionIndex();
            foreach (var step in index.BuildSteps(rows, rows.Length))
            {
            }
            return index;
        }

        public static Task<DistributionIndex> BuildAsync(Measurement[] rows, CancellationToken token) => BuildAsync(rows, rows.Length, token);

        public static async Task<DistributionIndex> BuildAsync(IEnumerable<Measurement> rows, int count, CancellationToken token)
        {
            token.ThrowIfCancellationRequested();
            var index = new DistributionIndex();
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
            double sum = 0;
            int i = 0;
            foreach (var row in rows)
            {
                if (i >= count)
                {
                    throw new InvalidOperationException("Distribution scope count changed during preparation.");
                }

                int x = (int)Math.Round(36 + (double)i / Math.Max(1, count - 1) * (Width - 55));
                int y = Math.Clamp((int)Math.Round(25 + (36 - row.CD) * 22.5), 0, Height - 1);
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
                inputSlots[i] = slot;
                BinById.Add(row.Id, key);
                sum += row.CD;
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

            Bins = new PackedBins(keys.ToArray(), starts, ids, slots);
            Mean = count == 0 ? 0 : sum / count;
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
            public static PackedBins Empty { get; } = new PackedBins(Array.Empty<int>(),
                new int[1], Array.Empty<int>(), new PagedIdIndex<int>());

            public int Count => _keys.Length;

            public IReadOnlyList<int> Keys => _keys;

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
                // 클릭은 반경 9픽셀 안의 버킷만 조회한다. 동일 거리에서는 먼저 입력된 계측값을 우선한다.
                for (int py = Math.Max(0, (int)Math.Floor(y - 9)); py <= Math.Min(Height - 1, (int)Math.Ceiling(y + 9)); py++)
                {
                    for (int px = Math.Max(0, (int)Math.Floor(x - 9)); px <= Math.Min(Width - 1, (int)Math.Ceiling(x + 9)); px++)
                    {
                        double dx = px - x;
                        double dy = py - y;
                        double distance = dx * dx + dy * dy;
                        if (distance <= best && Bins.TryGetValue(py * Width + px, out var ids)
                            && (distance < best || (match != null && ids[0] < match[0])))
                        {
                            best = distance;
                            match = ids;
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
