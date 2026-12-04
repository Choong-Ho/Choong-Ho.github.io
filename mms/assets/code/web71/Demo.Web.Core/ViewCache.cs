using System;
using System.Collections.Generic;

namespace IndependentDemo.Core
{
    // 캐시는 관리 객체의 참조만 유지한다. 제거가 연관 세션이나 ViewModel의 종료를 의미하지 않는다.
    public sealed class ViewCache<TKey, TView>
        where TView : class
    {
        private sealed class Entry
        {
            public TView View;
            public LinkedListNode<TKey> Node;
        }

        private readonly Dictionary<TKey, Entry> _index = new Dictionary<TKey, Entry>();
        private readonly LinkedList<TKey> _recency = new LinkedList<TKey>();
        private readonly int _capacity;

        public ViewCache(int capacity)
        {
            if (capacity < 1)
            {
                throw new ArgumentOutOfRangeException(nameof(capacity));
            }

            _capacity = capacity;
        }

        public int Count => _index.Count;

        public bool TryGet(TKey key, out TView view)
        {
            if (_index.TryGetValue(key, out var hit))
            {
                _recency.Remove(hit.Node);
                _recency.AddFirst(hit.Node);
                view = hit.View;
                return true;
            }

            view = null;
            return false;
        }

        public TView GetOrCreate(TKey key, Func<TView> create)
        {
            if (TryGet(key, out var cached))
            {
                return cached;
            }

            var view = create() ?? throw new InvalidOperationException("View factory returned null.");
            _index.Add(key, new Entry { View = view, Node = _recency.AddFirst(key) });
            if (_index.Count > _capacity)
            {
                Remove(_recency.Last.Value);
            }

            return view;
        }

        public TView GetOrAdd(TKey key, TView view)
        {
            if (TryGet(key, out var cached))
            {
                return cached;
            }

            if (view == null)
            {
                throw new ArgumentNullException(nameof(view));
            }

            _index.Add(key, new Entry { View = view, Node = _recency.AddFirst(key) });
            if (_index.Count > _capacity)
            {
                Remove(_recency.Last.Value);
            }

            return view;
        }

        public bool Remove(TKey key)
        {
            if (!_index.TryGetValue(key, out var hit))
            {
                return false;
            }

            _index.Remove(key);
            _recency.Remove(hit.Node);
            return true;
        }

        public void Clear()
        {
            _index.Clear();
            _recency.Clear();
        }
    }
}
