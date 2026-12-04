using System;
using System.Collections.Generic;
using System.Linq;

namespace MmsWebLab
{
    // 화면에 부착된 View는 캐시에서 퇴출하지 않는다. 비활성 맵만 LRU 순서로 해제한다.
    internal sealed class PreviewMapCache : IDisposable
    {
#region Fields
        private readonly Dictionary<string, Entry> _entries = new Dictionary<string, Entry>();
        private readonly LinkedList<string> _recency = new LinkedList<string>();
        private readonly int _capacity;
        private bool _disposed;
#endregion
        private sealed class Entry
        {
            public WaferMapViewModel Map;
            public LinkedListNode<string> Node;
            public int Readers;
        }

#region Properties
        public int Count => _entries.Count;

        public int Created { get; private set; }

        public IEnumerable<WaferMapViewModel> Maps => _entries.Values.Select(entry => entry.Map);
#endregion
#region Constructors
        public PreviewMapCache(int capacity)
        {
            _capacity = capacity;
        }
#endregion
#region Methods
        public WaferMapViewModel Acquire(string key, Func<WaferMapViewModel> factory)
        {
            if (_disposed)
            {
                throw new ObjectDisposedException(nameof(PreviewMapCache));
            }

            if (!_entries.TryGetValue(key, out var entry))
            {
                entry = new Entry
                {
                    Map = factory(),
                    Node = _recency.AddFirst(key)
                };
                _entries.Add(key, entry);
                Created++;
            }
            else
            {
                _recency.Remove(entry.Node);
                _recency.AddFirst(entry.Node);
            }

            entry.Readers++;
            Trim();
            return entry.Map;
        }

        public void Release(string key)
        {
            if (_entries.TryGetValue(key, out var entry))
            {
                if (entry.Readers > 0)
                {
                    entry.Readers--;
                }

                Trim();
            }
        }

        private void Trim()
        {
            var node = _recency.Last;
            while (_entries.Count > _capacity && node != null)
            {
                var previous = node.Previous;
                var entry = _entries[node.Value];
                if (entry.Readers == 0)
                {
                    _entries.Remove(node.Value);
                    _recency.Remove(node);
                    entry.Map.Dispose();
                }

                node = previous;
            }
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            foreach (var entry in _entries.Values)
            {
                entry.Map.Dispose();
            }

            _entries.Clear();
            _recency.Clear();
        }
#endregion
    }
}
