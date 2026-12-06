using System;
using System.Collections;
using System.Collections.Generic;
using System.Numerics;

namespace IndependentDemo.Core
{
    public sealed class PagedIdIndex<T> : IEnumerable<KeyValuePair<int, T>>
    {
        #region Fields
        private const int PageShift = 8;
        private const int PageSize = 1 << PageShift;

        private sealed class Page
        {
            internal readonly T[] Values = new T[PageSize];
            internal readonly ulong[] Present = new ulong[PageSize / 64];
        }

        private readonly Dictionary<int, Page> _pages = new Dictionary<int, Page>();
        #endregion

        #region Properties
        public int Count
        {
            get;
            private set;
        }

        public int AllocatedSlots => checked(_pages.Count * PageSize);

        public T this[int id] => TryGetValue(id, out var value)
            ? value : throw new KeyNotFoundException();
        #endregion

        #region Methods
        public void Add(int id, T value)
        {
            if (id < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(id));
            }

            int pageIndex = id >> PageShift;
            int offset = id & (PageSize - 1);
            if (!_pages.TryGetValue(pageIndex, out var page))
            {
                page = new Page();
                _pages.Add(pageIndex, page);
            }
            int word = offset >> 6;
            ulong bit = 1UL << (offset & 63);
            if ((page.Present[word] & bit) != 0)
            {
                throw new ArgumentException("Duplicate ID.", nameof(id));
            }
            page.Values[offset] = value;
            page.Present[word] |= bit;
            Count++;
        }

        public bool TryGetValue(int id, out T value)
        {
            if (id >= 0 && _pages.TryGetValue(id >> PageShift, out var page))
            {
                int offset = id & (PageSize - 1);
                if ((page.Present[offset >> 6] & (1UL << (offset & 63))) != 0)
                {
                    value = page.Values[offset];
                    return true;
                }
            }

            value = default;
            return false;
        }

        public void Clear()
        {
            _pages.Clear();
            Count = 0;
        }

        public IEnumerator<KeyValuePair<int, T>> GetEnumerator()
        {
            foreach (var pair in _pages)
            {
                for (int word = 0; word < pair.Value.Present.Length; word++)
                {
                    ulong present = pair.Value.Present[word];
                    while (present != 0)
                    {
                        int bit = BitOperations.TrailingZeroCount(present);
                        int offset = word * 64 + bit;
                        yield return new KeyValuePair<int, T>((pair.Key << PageShift) + offset, pair.Value.Values[offset]);
                        present &= present - 1;
                    }
                }
            }
        }

        IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
        #endregion
    }
}
