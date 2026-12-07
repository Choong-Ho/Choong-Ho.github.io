using System;
using System.Collections.Generic;
using IndependentDemo.Core;
using MathNet.Numerics.Statistics;

namespace MmsWebLab
{
    // Job과 데이터 처리 그룹의 복합 키를 보존한다. 분석 범위에 포함된 ID만
    // 연속 배열에 한 번 저장하고, 선택 변경은 역색인을 통해 해당 그룹에 반영한다.
    internal sealed class GroupComparisonIndex
    {
        internal readonly record struct Key(int Job, int Group) : IComparable<Key>
        {
            public int CompareTo(Key other)
            {
                int job = Job.CompareTo(other.Job);
                return job != 0 ? job : Group.CompareTo(other.Group);
            }
        }

        internal readonly record struct Statistics(Key Key, int Count, double Mean,
            double Minimum, double Maximum, double ThreeSigma);

        private Statistics[] _groups = Array.Empty<Statistics>();
        private int[] _starts = new int[1];
        private int[] _ids = Array.Empty<int>();
        // 슬롯과 그룹 내부 순번을 같은 역색인에 둔다. 별도의 계측 ID 배열을
        // 생성하지 않고 다중 시리즈의 X 위치를 계산할 수 있다.
        internal readonly record struct MemberLocation(int Slot, int Ordinal);
        private readonly PagedIdIndex<MemberLocation> _locationById = new PagedIdIndex<MemberLocation>();
        public int Count => _groups.Length;
        public int StoredIds => _ids.Length;
        public Statistics this[int slot] => _groups[slot];
        public bool TryGetLocation(int id, out MemberLocation location) => _locationById.TryGetValue(id, out location);
        public bool TryGetSlot(int id, out int slot)
        {
            bool found = TryGetLocation(id, out var location);
            slot = location.Slot;
            return found;
        }
        public ArraySegment<int> Ids(int slot) => new ArraySegment<int>(_ids, _starts[slot], _groups[slot].Count);

        // Builder는 준비 단계의 임시 객체다. 정렬·역색인 확정 후에는 원본 행이나
        // 그룹별 임시 목록을 보유하지 않는다. 기존 ID 수집 배열과 함께 순회한다.
        internal sealed class Builder
        {
            private readonly Dictionary<Key, int> _slots = new Dictionary<Key, int>();
            private readonly List<Key> _keys = new List<Key>();
            private readonly List<RunningStatistics> _statistics = new List<RunningStatistics>();
            public int Add(Measurement row)
            {
                var key = new Key(row.JobID, row.GroupNumber);
                if (!_slots.TryGetValue(key, out int slot))
                {
                    slot = _keys.Count;
                    _slots.Add(key, slot);
                    _keys.Add(key);
                    _statistics.Add(new RunningStatistics());
                }
                _statistics[slot].Push(row.CD);
                return slot;
            }

            public IEnumerable<int> Complete(GroupComparisonIndex target, int[] ids, int[] sourceSlots)
            {
                var order = new int[_keys.Count];
                for (int i = 0; i < order.Length; i++) order[i] = i;
                Array.Sort(order, (a, b) => _keys[a].CompareTo(_keys[b]));
                var groups = new Statistics[order.Length];
                var starts = new int[order.Length + 1];
                var cursor = new int[order.Length];
                var remap = new int[order.Length];
                for (int slot = 0; slot < order.Length; slot++)
                {
                    int source = order[slot];
                    var stat = _statistics[source];
                    int count = checked((int)stat.Count);
                    groups[slot] = new Statistics(_keys[source], count, stat.Mean,
                        stat.Minimum, stat.Maximum, count > 1 ? 3 * stat.PopulationStandardDeviation : 0);
                    starts[slot + 1] = starts[slot] + count;
                    cursor[slot] = starts[slot];
                    remap[source] = slot;
                }
                var packed = new int[ids.Length];
                for (int i = 0; i < ids.Length; i++)
                {
                    int slot = remap[sourceSlots[i]];
                    // 다음 준비 단계도 동일한 정렬 슬롯을 사용한다. 임시 입력 배열을 재사용한다.
                    sourceSlots[i] = slot;
                    int position = cursor[slot]++;
                    packed[position] = ids[i];
                    target._locationById.Add(ids[i], new MemberLocation(slot, position - starts[slot]));
                    if ((i & 511) == 511) yield return i;
                }
                target._groups = groups;
                target._starts = starts;
                target._ids = packed;
            }
        }
    }

    // 카테고리의 좌표를 축 라벨, 렌더링, 입력 모두 같은 경계로 해석한다.
    internal readonly struct GroupComparisonLayout
    {
        public const int Left = 36, Right = 905, Top = 25, Bottom = 225;
        private readonly GroupComparisonIndex _index;
        public GroupComparisonLayout(GroupComparisonIndex index) => _index = index;
        public static int Boundary(int index, int count) => Left + (Right - Left) * index / count;
        public int SlotLeft(int slot) => Boundary(slot, _index.Count);
        public int SlotRight(int slot) => Boundary(slot + 1, _index.Count);
        public int Center(int slot) => (SlotLeft(slot) + SlotRight(slot)) / 2;
        public int[] Hit(double x, double y, double endX, double endY)
        {
            double left = Math.Min(x, endX), right = Math.Max(x, endX);
            if (Math.Max(y, endY) < Top || Math.Min(y, endY) >= Bottom) return Array.Empty<int>();
            var ids = new List<int>();
            for (int slot = 0; slot < _index.Count; slot++)
            {
                if (right < SlotLeft(slot) || left >= SlotRight(slot)) continue;
                ids.AddRange(_index.Ids(slot));
            }
            return ids.ToArray();
        }
    }
}
