using System;
using System.Collections.ObjectModel;

namespace IndependentDemo.Foundation
{
    // 한 컬렉션이 하위 객체의 수명을 소유한다. 해제 중에는 소유 목록을 변경하지 않는다.
    public sealed class DisposableCollection<T> : ObservableCollection<T>, IDisposable
        where T : class, IDisposable
    {
        #region Fields
        private bool _disposed;
        #endregion

        #region Methods
        private void Check()
        {
            if (_disposed)
            {
                throw new ObjectDisposedException(GetType().Name);
            }
        }

        private void CheckOwner(T item)
        {
            if (item == null)
            {
                throw new ArgumentNullException(nameof(item));
            }

            // 등록할 때 소유권을 검사한다. 해제할 때 다시 전체 목록을 검색하지 않는다.
            for (int i = 0; i < Count; i++)
            {
                if (ReferenceEquals(this[i], item))
                {
                    throw new ArgumentException("One collection owner per child.", nameof(item));
                }
            }
        }

        protected override void InsertItem(int index, T item)
        {
            Check();
            CheckOwner(item);
            base.InsertItem(index, item);
        }

        protected override void SetItem(int index, T item)
        {
            Check();
            var previous = this[index];
            if (ReferenceEquals(previous, item))
            {
                return;
            }

            CheckOwner(item);
            CheckReentrancy();
            previous.Dispose();
            base.SetItem(index, item);
        }

        protected override void RemoveItem(int index)
        {
            Check();
            CheckReentrancy();
            this[index].Dispose();
            base.RemoveItem(index);
        }

        protected override void ClearItems()
        {
            Check();
            CheckReentrancy();

            for (int i = 0; i < Count; i++)
            {
                this[i].Dispose();
            }

            base.ClearItems();
        }

        public bool OnlyRemove(T item)
        {
            Check();
            int index = IndexOf(item);
            if (index < 0)
            {
                return false;
            }

            base.RemoveItem(index);
            return true;
        }

        public void OnlyClear()
        {
            Check();
            base.ClearItems();
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            Clear();
            _disposed = true;
        }
        #endregion
    }
}
