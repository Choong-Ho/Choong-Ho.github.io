using System;
using System.Collections.ObjectModel;
using IndependentDemo.Core;

namespace IndependentDemo.Foundation
{
    // 소유권 변경과 해제를 하나의 UI-context 작업으로 처리한다.
    // 통지나 자식의 Dispose에서 재진입하더라도 현재 인덱스는 바뀌지 않는다.
    public sealed class DisposableCollection<T> : ObservableCollection<T>, IDisposable where T : class, IDisposable
    {
        #region Fields
        private bool _disposed;
        private bool _mutating;
        #endregion

        #region Methods
        private void Check()
        {
            if (_disposed)
            {
                throw new ObjectDisposedException(GetType().Name);
            }

            if (_mutating)
            {
                throw new InvalidOperationException("Cannot change ownership during an ownership operation.");
            }

            CheckReentrancy();
        }

        private void CheckOwner(T item)
        {
            ArgumentNullException.ThrowIfNull(item);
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
            _mutating = true;
            try
            {
                base.InsertItem(index, item);
            }
            finally
            {
                _mutating = false;
            }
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
            _mutating = true;
            try
            {
                // 이미 해제를 시도한 객체를 소유 목록에 남기지 않는다.
                // 해제와 컬렉션 통지에서 발생한 독립 오류는 함께 전달한다.
                ResourceCleanup.RunAll(previous.Dispose, () => base.SetItem(index, item));
            }
            finally
            {
                _mutating = false;
            }
        }

        protected override void RemoveItem(int index)
        {
            Check();
            var previous = this[index];
            _mutating = true;
            try
            {
                ResourceCleanup.RunAll(previous.Dispose, () => base.RemoveItem(index));
            }
            finally
            {
                _mutating = false;
            }
        }

        protected override void MoveItem(int oldIndex, int newIndex)
        {
            Check();
            // ObservableCollection의 구현은 제거 후 삽입한다.
            // 잘못된 목적 인덱스로 인해 제거만 반영되지 않도록 선검증한다.
            if ((uint)oldIndex >= (uint)Count || (uint)newIndex >= (uint)Count)
            {
                throw new ArgumentOutOfRangeException();
            }

            _mutating = true;
            try
            {
                base.MoveItem(oldIndex, newIndex);
            }
            finally
            {
                _mutating = false;
            }
        }

        protected override void ClearItems()
        {
            Check();
            ClearOwned();
        }

        private void ClearOwned()
        {
            _mutating = true;
            try
            {
                ResourceCleanup.RunAll(
                    () => ResourceCleanup.DisposeAll(this),
                    () => base.ClearItems());
            }
            finally
            {
                _mutating = false;
            }
        }

        public bool OnlyRemove(T item)
        {
            Check();
            int index = -1;
            for (int i = 0; i < Count; i++)
            {
                if (ReferenceEquals(this[i], item))
                {
                    index = i;
                    break;
                }
            }

            if (index < 0)
            {
                return false;
            }

            _mutating = true;
            try
            {
                base.RemoveItem(index);
                return true;
            }
            finally
            {
                _mutating = false;
            }
        }

        public void OnlyClear()
        {
            Check();
            _mutating = true;
            try
            {
                base.ClearItems();
            }
            finally
            {
                _mutating = false;
            }
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            Check();
            _disposed = true;
            ClearOwned();
        }
        #endregion
    }
}
