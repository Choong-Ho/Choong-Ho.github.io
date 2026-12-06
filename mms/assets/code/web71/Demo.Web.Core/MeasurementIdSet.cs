using System;
using System.Collections;
using System.Collections.Generic;
using System.Numerics;

namespace IndependentDemo.Core
{
    // 계측 카탈로그의 고정 ID 범위에 대한 집합이다. 전체 선택의 공간 비용을 제한한다.
    internal sealed class MeasurementIdSet : IReadOnlySet<int>
    {
        #region Fields
        private readonly int _capacity;
        private ulong[] _words;
        #endregion

        #region Properties
        public int Count
        {
            get;
            private set;
        }

        internal int StorageBytes => (_words?.Length ?? 0) * sizeof(ulong);
        #endregion

        #region Constructors
        public MeasurementIdSet(int capacity)
        {
            if (capacity < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(capacity));
            }
            _capacity = capacity;
        }
        #endregion

        #region Methods
        public bool Contains(int id) => (uint)id < (uint)_capacity &&
            _words != null && (_words[id >> 6] & (1UL << (id & 63))) != 0;

        internal bool Add(int id)
        {
            if ((uint)id >= (uint)_capacity)
            {
                throw new ArgumentOutOfRangeException(nameof(id));
            }

            _words ??= new ulong[_capacity / 64 + (_capacity % 64 == 0 ? 0 : 1)];
            int index = id >> 6;
            ulong mask = 1UL << (id & 63);
            if ((_words[index] & mask) != 0)
            {
                return false;
            }
            _words[index] |= mask;
            Count++;
            return true;
        }

        internal bool Remove(int id)
        {
            if (!Contains(id))
            {
                return false;
            }
            _words[id >> 6] &= ~(1UL << (id & 63));
            Count--;
            return true;
        }

        internal void Clear()
        {
            if (Count != 0)
            {
                Array.Clear(_words, 0, _words.Length);
                Count = 0;
            }
        }

        internal MeasurementIdSet Snapshot()
        {
            var snapshot = new MeasurementIdSet(_capacity);
            if (_words != null)
            {
                snapshot._words = (ulong[])_words.Clone();
                snapshot.Count = Count;
            }
            return snapshot;
        }

        public IEnumerator<int> GetEnumerator()
        {
            if (Count == 0)
            {
                yield break;
            }
            for (int i = 0; i < _words.Length; i++)
            {
                ulong word = _words[i];
                while (word != 0)
                {
                    int bit = BitOperations.TrailingZeroCount(word);
                    yield return i * 64 + bit;
                    word &= word - 1;
                }
            }
        }

        IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();

        // 일반적인 외부 집합과의 관계 검사는 중복 입력도 집합으로 취급한다.
        // 실제 분석 경로의 Contains/열거는 변환 없이 위의 고정 비트 배열만 사용한다.
        public bool IsSubsetOf(IEnumerable<int> other) => new HashSet<int>(other).IsSupersetOf(this);
        public bool IsProperSubsetOf(IEnumerable<int> other) => new HashSet<int>(other).IsProperSupersetOf(this);
        public bool IsSupersetOf(IEnumerable<int> other)
        {
            if (other == null) throw new ArgumentNullException(nameof(other));
            foreach (int id in other)
            {
                if (!Contains(id)) return false;
            }
            return true;
        }
        public bool IsProperSupersetOf(IEnumerable<int> other)
        {
            var set = new HashSet<int>(other);
            return Count > set.Count && IsSupersetOf(set);
        }
        public bool Overlaps(IEnumerable<int> other)
        {
            if (other == null) throw new ArgumentNullException(nameof(other));
            foreach (int id in other)
            {
                if (Contains(id)) return true;
            }
            return false;
        }
        public bool SetEquals(IEnumerable<int> other)
        {
            var set = new HashSet<int>(other);
            return Count == set.Count && IsSupersetOf(set);
        }
        #endregion
    }
}
