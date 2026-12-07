using System;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 선택 표시의 중첩을 참조 개수로 유지한다. 해제 시 다른 선택의 픽셀은 보존한다.
    internal sealed class MapSelectionRaster
    {
        #region Fields
        private static readonly int Color = RasterColor.FromRgb(0x7c3aedu);
        private readonly int _size;
        private readonly ushort[] _coverage;
        #endregion

        #region Properties
        public int RetainedBytes => _coverage.Length * sizeof(ushort);
        #endregion

        #region Constructors
        public MapSelectionRaster(int size)
        {
            _size = size;
            _coverage = new ushort[size * size];
        }
        #endregion

        #region Methods
        public void Clear(int[] pixels)
        {
            Array.Clear(_coverage, 0, _coverage.Length);
            Array.Clear(pixels, 0, pixels.Length);
        }

        public bool Ring(int[] pixels, int x, int y, int direction)
        {
            bool changed = false;
            for (int dy = -5; dy <= 5; dy++)
            {
                for (int dx = -5; dx <= 5; dx++)
                {
                    int distance = dx * dx + dy * dy;
                    if (distance >= 9 && distance <= 25 && (uint)(x + dx) < (uint)_size && (uint)(y + dy) < (uint)_size)
                    {
                        changed |= Change(pixels, (y + dy) * _size + x + dx, direction);
                    }
                }
            }

            return changed;
        }

        public bool Border(int[] pixels, int x, int y, int half, int direction)
        {
            int left = Math.Max(0, x - half);
            int right = Math.Min(_size - 1, x + half);
            int top = Math.Max(0, y - half);
            int bottom = Math.Min(_size - 1, y + half);
            bool changed = false;
            for (int i = left; i <= right; i++)
            {
                changed |= Change(pixels, top * _size + i, direction);
                if (top != bottom)
                {
                    changed |= Change(pixels, bottom * _size + i, direction);
                }
            }

            for (int i = top + 1; i < bottom; i++)
            {
                changed |= Change(pixels, i * _size + left, direction);
                if (left != right)
                {
                    changed |= Change(pixels, i * _size + right, direction);
                }
            }

            return changed;
        }

        private bool Change(int[] pixels, int index, int direction)
        {
            int oldCount = _coverage[index];
            int count = oldCount + direction;
            if (count < 0 || count > ushort.MaxValue)
            {
                throw new InvalidOperationException("Map selection coverage is out of sync.");
            }

            _coverage[index] = (ushort)count;
            if ((oldCount == 0) == (count == 0))
            {
                return false;
            }

            pixels[index] = count == 0 ? 0 : Color;
            return true;
        }
        #endregion
    }
}
