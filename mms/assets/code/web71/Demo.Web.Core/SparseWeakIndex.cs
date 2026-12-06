using System;
using System.Collections.Generic;

namespace IndependentDemo.Core
{
    // 전체 데이터 크기가 아니라 실제 접근한 페이지에만 약한 참조 슬롯을 할당한다.
    public sealed class SparseWeakIndex<T> where T : class
    {
        #region Fields
        private const int PageSize = 256;
        private readonly int _count;
        private readonly WeakReference<T>[][] _pages;
        #endregion

        #region Properties
        public int AllocatedSlots
        {
            get;
            private set;
        }
        #endregion

        #region Constructors
        public SparseWeakIndex(int count)
        {
            if (count < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(count));
            }
            _count = count;
            _pages = new WeakReference<T>[count / PageSize + (count % PageSize == 0 ? 0 : 1)][];
        }
        #endregion

        #region Methods
        public bool TryGet(int id, out T item)
        {
            item = null;
            if ((uint)id >= (uint)_count)
            {
                return false;
            }
            return _pages[id / PageSize]?[id % PageSize]?.TryGetTarget(out item) == true;
        }

        public void Set(int id, T item)
        {
            if ((uint)id >= (uint)_count)
            {
                throw new ArgumentOutOfRangeException(nameof(id));
            }
            if (item == null)
            {
                throw new ArgumentNullException(nameof(item));
            }

            int pageIndex = id / PageSize;
            var page = _pages[pageIndex];
            if (page == null)
            {
                page = new WeakReference<T>[Math.Min(PageSize, _count - pageIndex * PageSize)];
                _pages[pageIndex] = page;
                AllocatedSlots += page.Length;
            }
            int offset = id % PageSize;
            var reference = page[offset];
            if (reference == null)
            {
                page[offset] = new WeakReference<T>(item);
            }
            else
            {
                reference.SetTarget(item);
            }
        }

        public void VisitLive(Action<T> action)
        {
            List<Exception> errors = null;
            foreach (var page in _pages)
            {
                if (page == null)
                {
                    continue;
                }
                foreach (var reference in page)
                {
                    if (reference?.TryGetTarget(out var item) == true)
                    {
                        try
                        {
                            action(item);
                        }
                        catch (Exception error)
                        {
                            (errors ??= new List<Exception>()).Add(error);
                        }
                    }
                }
            }

            ResourceCleanup.RethrowFailures(errors);
        }
        #endregion
    }
}
