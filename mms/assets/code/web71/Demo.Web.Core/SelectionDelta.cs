using System;
using System.Collections.Generic;

namespace IndependentDemo.Core
{
    public sealed class SelectionDelta
    {
        #region Fields
        private readonly int _capacity;
        private IdChanges _added;
        private IdChanges _removed;
        #endregion

        #region Properties
        public IReadOnlyCollection<int> Added => (IReadOnlyCollection<int>)_added ?? Array.Empty<int>();

        public IReadOnlyCollection<int> Removed => (IReadOnlyCollection<int>)_removed ?? Array.Empty<int>();

        public int StorageBytes => (_added?.StorageBytes ?? 0) + (_removed?.StorageBytes ?? 0);

        public bool HasSelectionChanges => _added != null || _removed != null;

        // Explicit whole-Report clear, never a scoped replacement or partial toggle.
        // Removed retains its exact independently owned ID collection.
        public bool ClearedAllSelection
        {
            get;
            internal set;
        }

        public bool FilterChanged
        {
            get;
            internal set;
        }

        public bool ExclusionsChanged
        {
            get;
            internal set;
        }
        #endregion

        #region Constructors
        public SelectionDelta() : this(0)
        {
        }

        internal SelectionDelta(int capacity)
        {
            _capacity = capacity;
        }
        #endregion

        #region Methods
        internal void Add(int id) => (_added ??= new IdChanges(_capacity)).Add(id);

        internal void Remove(int id) => (_removed ??= new IdChanges(_capacity)).Add(id);
        #endregion

        // 변경분의 순서는 업무 계약이 아니다. 각 ID는 한 변경 트랜잭션에서 한 번만 기록된다.
        private sealed class IdChanges : IReadOnlyCollection<int>
        {
            private readonly int _capacity;
            private List<int> _small = new List<int>();
            private MeasurementIdSet _dense;

            public int Count => _dense?.Count ?? _small.Count;

            internal int StorageBytes => _dense?.StorageBytes ?? _small.Capacity * sizeof(int);

            internal IdChanges(int capacity)
            {
                _capacity = capacity;
            }

            internal void Add(int id)
            {
                if (_dense != null)
                {
                    _dense.Add(id);
                    return;
                }

                // 실제 배열 공간의 손익분기점에서 전환한다. 작은 입력의 전체 비트맵 할당은 피한다.
                if (_capacity > 0 && _small.Count >= Math.Max(64, (_capacity + 31) / 32))
                {
                    _dense = new MeasurementIdSet(_capacity);
                    foreach (int previous in _small)
                    {
                        _dense.Add(previous);
                    }
                    _small = null;
                    _dense.Add(id);
                    return;
                }

                _small.Add(id);
            }

            public IEnumerator<int> GetEnumerator()
            {
                if (_dense != null)
                {
                    return _dense.GetEnumerator();
                }
                return _small.GetEnumerator();
            }

            System.Collections.IEnumerator System.Collections.IEnumerable.GetEnumerator() => GetEnumerator();
        }
    }
}
