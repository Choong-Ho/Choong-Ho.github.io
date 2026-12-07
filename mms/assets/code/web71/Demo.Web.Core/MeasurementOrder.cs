using System;

namespace IndependentDemo.Core
{
    public enum MeasurementSortColumn
    {
        ImageId,
        Lot,
        Job,
        Die,
        CD,
        Group
    }

    // 실제 계측 배열을 변경하지 않는다. 동일 컬럼의 역순은 인덱스만 반대로 읽는다.
    public sealed class MeasurementOrder
    {
        #region Fields
        private readonly Measurement[] _rows;
        private readonly int[] _indices;
        private readonly int[] _positions;
        #endregion

        #region Properties
        public MeasurementSortColumn Column
        {
            get;
        }

        public bool Descending
        {
            get;
        }

        public int Count => _rows.Length;

        public Measurement this[int index] => _rows[_indices == null ? Position(index) : _indices[Position(index)]];
        #endregion

        #region Constructors
        public MeasurementOrder(Measurement[] rows, MeasurementSortColumn column = MeasurementSortColumn.ImageId)
        {
            _rows = rows ?? throw new ArgumentNullException(nameof(rows));
            Column = column;
            // 원래 상세 목록은 ID 순서이며 전체 Report의 계측 ID는 연속이다.
            if (column == MeasurementSortColumn.ImageId)
            {
                return;
            }

            _indices = new int[rows.Length];
            _positions = new int[rows.Length];
            for (int i = 0; i < rows.Length; i++)
            {
                _indices[i] = i;
            }

            Array.Sort(_indices, Compare);
            for (int i = 0; i < rows.Length; i++)
            {
                _positions[_indices[i]] = i;
            }
        }

        private MeasurementOrder(MeasurementOrder source)
        {
            _rows = source._rows;
            _indices = source._indices;
            _positions = source._positions;
            Column = source.Column;
            Descending = !source.Descending;
        }
        #endregion

        #region Methods
        public MeasurementOrder Sort(MeasurementSortColumn column) => Column == column
            ? new MeasurementOrder(this) : new MeasurementOrder(_rows, column);

        internal bool IsFor(Measurement[] rows) => ReferenceEquals(_rows, rows);

        public int IndexOf(Measurement row)
        {
            if (row == null || (uint)row.Id >= (uint)_rows.Length || !ReferenceEquals(_rows[row.Id], row))
            {
                return -1;
            }

            return Position(_positions == null ? row.Id : _positions[row.Id]);
        }

        private int Position(int index)
        {
            if ((uint)index >= (uint)Count)
            {
                throw new ArgumentOutOfRangeException(nameof(index));
            }

            return Descending ? Count - 1 - index : index;
        }

        private int Compare(int left, int right)
        {
            var a = _rows[left];
            var b = _rows[right];
            int comparison;
            switch (Column)
            {
                case MeasurementSortColumn.Lot:
                    comparison = a.Lot.CompareTo(b.Lot);
                    break;
                case MeasurementSortColumn.Job:
                    comparison = a.JobID.CompareTo(b.JobID);
                    break;
                case MeasurementSortColumn.Die:
                    comparison = a.Die.CompareTo(b.Die);
                    break;
                case MeasurementSortColumn.CD:
                    comparison = a.CD.CompareTo(b.CD);
                    break;
                case MeasurementSortColumn.Group:
                    comparison = a.GroupNumber.CompareTo(b.GroupNumber);
                    break;
                default:
                    comparison = a.Id.CompareTo(b.Id);
                    break;
            }

            return comparison != 0 ? comparison : a.Id.CompareTo(b.Id);
        }
        #endregion
    }
}
