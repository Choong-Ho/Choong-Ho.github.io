using System;

namespace MmsWebLab
{
    // 2px 셀로 화면 점유만 기록한다. 라벨 후보마다 전체 점과 기존 라벨을 다시 순회하지 않는다.
    internal sealed class MapLabelLayout
    {
        #region Fields
        private const int Cell = 2;
        private byte[] _cells = Array.Empty<byte>();
        private int _side;
        private double _size;
        #endregion

        #region Methods
        public void Reset(double size)
        {
            _size = size;
            _side = Math.Max(1, (int)Math.Ceiling(size / Cell));
            int count = _side * _side;
            if (_cells.Length < count)
            {
                _cells = new byte[count];
            }
            else
            {
                Array.Clear(_cells, 0, count);
            }
        }

        public void MarkPoint(double x, double y, double radius)
        {
            if (x + radius <= 0 || y + radius <= 0 || x - radius >= _size || y - radius >= _size)
            {
                return;
            }

            Occupy(Math.Max(0, x - radius), Math.Max(0, y - radius),
                Math.Min(_size, x + radius), Math.Min(_size, y + radius), 1);
        }

        public bool TryPlace(double x, double y, double width, double height,
            double offset, bool pointLabel, out double left, out double top)
        {
            // 개요 수치는 측정점과 다른 정보 계층이다. 개요에서는 불투명한 작은 배지로
            // Die 평균을 표시하고 확대된 계측점 모드에서만 점과의 충돌을 엄격히 피한다.
            if (!pointLabel && TryReserve(x - width / 2, y + offset, width, height, false, out left, out top))
            {
                return true;
            }

            double gap = pointLabel ? Math.Max(3, offset) : 2;
            return TryReserve(x - width / 2, y - height - gap, width, height, pointLabel, out left, out top)
                || TryReserve(x - width / 2, y + gap, width, height, pointLabel, out left, out top)
                || TryReserve(x + gap, y - height / 2, width, height, pointLabel, out left, out top)
                || TryReserve(x - width - gap, y - height / 2, width, height, pointLabel, out left, out top)
                || TryReserve(x + gap, y + gap, width, height, pointLabel, out left, out top)
                || TryReserve(x - width - gap, y + gap, width, height, pointLabel, out left, out top)
                || TryReserve(x + gap, y - height - gap, width, height, pointLabel, out left, out top)
                || TryReserve(x - width - gap, y - height - gap, width, height, pointLabel, out left, out top);
        }

        private bool TryReserve(double x, double y, double width, double height, bool avoidPoints,
            out double left, out double top)
        {
            left = x;
            top = y;
            if (x < 0 || y < 0 || x + width > _size || y + height > _size)
            {
                return false;
            }

            byte mask = avoidPoints ? (byte)3 : (byte)2;
            int firstX = First(x), lastX = Last(x + width);
            int firstY = First(y), lastY = Last(y + height);
            for (int row = firstY; row <= lastY; row++)
            {
                for (int column = firstX; column <= lastX; column++)
                {
                    if ((_cells[row * _side + column] & mask) != 0)
                    {
                        return false;
                    }
                }
            }

            Occupy(x, y, x + width, y + height, 2);
            return true;
        }

        private void Occupy(double left, double top, double right, double bottom, byte mask)
        {
            int firstX = First(left), lastX = Last(right);
            int firstY = First(top), lastY = Last(bottom);
            for (int row = firstY; row <= lastY; row++)
            {
                for (int column = firstX; column <= lastX; column++)
                {
                    _cells[row * _side + column] |= mask;
                }
            }
        }

        private int First(double value) => Math.Max(0, Math.Min(_side - 1, (int)Math.Floor(value / Cell)));

        private int Last(double value) => Math.Max(0, Math.Min(_side - 1, (int)Math.Ceiling(value / Cell) - 1));
        #endregion
    }
}
