using System;
using System.Collections;
using IndependentDemo.Core;

namespace IndependentDemo.Imaging
{
    // 정렬된 계측 배열을 그대로 사용한다. UI 리스트의 인덱스 접근 시에만 래퍼를 요청한다.
    public sealed class MeasureDataList : IList
    {
        #region Fields
        private readonly Measurement[] _rows;
        private readonly MeasureDataProvider _provider;
        private readonly MeasurementOrder _order;
        #endregion

        #region Properties
        public int Count => _rows.Length;

        public MeasurementOrder Order => _order;

        public MeasurementSortColumn SortColumn => _order?.Column ?? MeasurementSortColumn.ImageId;

        public bool Descending => _order?.Descending ?? false;

        public bool IsReadOnly => true;

        public bool IsFixedSize => true;

        public bool IsSynchronized => false;

        public object SyncRoot => this;

        public object this[int index]
        {
            get => _provider.Get(_order == null ? _rows[index] : _order[index]);
            set => throw new NotSupportedException();
        }
        #endregion

        #region Constructors
        public MeasureDataList(Measurement[] rows, MeasureDataProvider provider, MeasurementOrder order = null)
        {
            _rows = rows;
            _provider = provider;
            _order = order;
        }
        #endregion

        #region Methods
        public MeasureDataList Sort(MeasurementSortColumn column)
        {
            // 전체 상세 목록에만 사용한다. Job 목록의 정렬 계약은 변경하지 않는다.
            if (_order == null)
            {
                throw new InvalidOperationException("Only the complete detail catalog can change order.");
            }

            var order = _order.Sort(column);
            return new MeasureDataList(_rows, _provider, order);
        }

        public int IndexOf(object value)
        {
            if (!(value is MeasureDataInfo item))
            {
                return -1;
            }

            if (_order != null)
            {
                return _order.IndexOf(item.Data);
            }

            int low = 0;
            int high = Count - 1;
            while (low <= high)
            {
                int middle = low + (high - low) / 2;
                int id = _rows[middle].Id;
                if (id == item.Data.Id)
                {
                    return ReferenceEquals(_rows[middle], item.Data) ? middle : -1;
                }

                if (id < item.Data.Id)
                {
                    low = middle + 1;
                }
                else
                {
                    high = middle - 1;
                }
            }

            return -1;
        }

        public bool Contains(object value) => IndexOf(value) >= 0;

        public IEnumerator GetEnumerator()
        {
            for (int i = 0; i < Count; i++)
            {
                yield return this[i];
            }
        }

        public void CopyTo(Array array, int index)
        {
            for (int i = 0; i < Count; i++)
            {
                array.SetValue(this[i], index + i);
            }
        }

        public int Add(object value) => throw new NotSupportedException();

        public void Clear() => throw new NotSupportedException();

        public void Insert(int index, object value) => throw new NotSupportedException();

        public void Remove(object value) => throw new NotSupportedException();

        public void RemoveAt(int index) => throw new NotSupportedException();
        #endregion
    }
}
