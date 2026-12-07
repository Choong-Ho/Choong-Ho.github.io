using System;
using System.Collections.Generic;

namespace IndependentDemo.Core
{
    // 캐시는 관리 객체의 참조만 유지한다. 제거가 연관 세션이나 ViewModel의 종료를 의미하지 않는다.
    public sealed class ViewCache<TKey, TView> where TView : class
    {
        private sealed class Entry
        {
            public TView View;
            public LinkedListNode<TKey> Node;
            public long Weight;
        }

        #region Fields
        private readonly Dictionary<TKey, Entry> _index = new Dictionary<TKey, Entry>();
        private readonly LinkedList<TKey> _recency = new LinkedList<TKey>();
        private readonly int _capacity;
        private readonly long _maximumWeight;
        private readonly Func<TKey, TView, long> _weight;
        #endregion

        #region Properties
        public int Count => _index.Count;

        public long Weight
        {
            get;
            private set;
        }
        #endregion

        #region Constructors
        public ViewCache(int capacity, long maximumWeight = long.MaxValue, Func<TKey, TView, long> weight = null)
        {
            if (capacity < 1 || maximumWeight < 1)
            {
                throw new ArgumentOutOfRangeException(capacity < 1 ? nameof(capacity) : nameof(maximumWeight));
            }
            _capacity = capacity;
            _maximumWeight = maximumWeight;
            _weight = weight;
        }
        #endregion

        #region Methods
        public bool TryGet(TKey key, out TView view) => TryGet(key, out view, out _);

        public bool TryGet(TKey key, out TView view, out long weight)
        {
            if (_index.TryGetValue(key, out var hit))
            {
                _recency.Remove(hit.Node);
                _recency.AddFirst(hit.Node);
                view = hit.View;
                weight = hit.Weight;
                return true;
            }
            view = null;
            weight = 0;
            return false;
        }

        public TView GetOrCreate(TKey key, Func<TView> create)
        {
            return TryGet(key, out var cached) ? cached : Add(key, create());
        }

        public TView GetOrAdd(TKey key, TView view)
        {
            return TryGet(key, out var cached) ? cached : Add(key, view);
        }

        public TView GetOrAdd(TKey key, TView view, long weight)
        {
            if (weight < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(weight));
            }

            return TryGet(key, out var cached) ? cached : Add(key, view, weight);
        }

        private TView Add(TKey key, TView view)
        {
            if (view == null)
            {
                throw new ArgumentNullException(nameof(view));
            }
            return Add(key, view, Math.Max(0, _weight?.Invoke(key, view) ?? 0));
        }

        private TView Add(TKey key, TView view, long weight)
        {
            if (view == null)
            {
                throw new ArgumentNullException(nameof(view));
            }
            if (weight > _maximumWeight)
            {
                // 캐시 예산을 넘는 단일 이미지는 현재 소비자만 소유한다.
                return view;
            }
            while (_index.Count >= _capacity || Weight > _maximumWeight - weight)
            {
                Remove(_recency.Last.Value);
            }
            _index.Add(key, new Entry { View = view, Node = _recency.AddFirst(key), Weight = weight });
            Weight += weight;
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
            Weight -= hit.Weight;
            return true;
        }

        public void Clear()
        {
            _index.Clear();
            _recency.Clear();
            Weight = 0;
        }
        #endregion
    }
}
