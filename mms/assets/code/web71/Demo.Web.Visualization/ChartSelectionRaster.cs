using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 렌더링 참조 개수의 단위는 ID가 아니라 서로 다른 점유 중심 픽셀이다.
    internal static class ChartSelectionRaster
    {
        internal static readonly int Color = RasterColor.FromRgb(0x7c3aedu);
        // 25회 이하의 작은 영역 갱신과 세 번의 선형 버퍼 순회 사이의 분기점.
        // 결과를 바꾸지 않는 비용 기준이며 두 경로는 같은 coverage를 만든다.
        internal const int DenseThreshold = 16384;

        public static void Paint(int[] pixels, byte[] coverage, int width, int height, int key, int delta)
        {
            int cx = key % width, cy = key / width;
            int left = Math.Max(0, cx - 2), right = Math.Min(width - 1, cx + 2);
            int bottom = Math.Min(height - 1, cy + 2);
            for (int y = Math.Max(0, cy - 2); y <= bottom; y++)
            {
                int offset = y * width + left, end = y * width + right;
                for (; offset <= end; offset++)
                {
                    int count = coverage[offset] + delta;
                    if ((uint)count > 25) throw new InvalidOperationException("Chart selection coverage is out of sync.");
                    coverage[offset] = (byte)count;
                    pixels[offset] = count == 0 ? 0 : Color;
                }
            }
        }

        public static void Rebuild(int[] pixels, byte[] coverage, int width, int height,
            ReadOnlySpan<int> keys, ReadOnlySpan<int> counts)
        {
            Array.Clear(pixels, 0, pixels.Length);
            Array.Clear(coverage, 0, coverage.Length);
            int occupied = 0;
            for (int slot = 0; slot < counts.Length; slot++)
                if (counts[slot] > 0) occupied++;
            if (occupied < DenseThreshold)
            {
                for (int slot = 0; slot < counts.Length; slot++)
                    if (counts[slot] > 0) Paint(pixels, coverage, width, height, keys[slot], 1);
                return;
            }

            // 기존 출력 픽셀 버퍼를 임시 0/1 중심점으로 재사용한다. 별도 전체 크기 배열 없음.
            for (int slot = 0; slot < counts.Length; slot++)
                if (counts[slot] > 0) pixels[keys[slot]] = 1;
            for (int y = 0; y < height; y++)
            {
                int row = y * width, sum = 0;
                for (int x = 0; x < Math.Min(3, width); x++) sum += pixels[row + x];
                for (int x = 0; x < width; x++)
                {
                    coverage[row + x] = (byte)sum;
                    if (x >= 2) sum -= pixels[row + x - 2];
                    if (x + 3 < width) sum += pixels[row + x + 3];
                }
            }
            // 수직 sliding window. 각 열은 수평 결과를 읽기만 한다.
            for (int x = 0; x < width; x++)
            {
                int sum = 0;
                for (int y = 0; y < Math.Min(3, height); y++) sum += coverage[y * width + x];
                for (int y = 0, offset = x; y < height; y++, offset += width)
                {
                    pixels[offset] = sum;
                    if (y >= 2) sum -= coverage[offset - 2 * width];
                    if (y + 3 < height) sum += coverage[offset + 3 * width];
                }
            }
            for (int i = 0; i < pixels.Length; i++)
            {
                int count = pixels[i];
                coverage[i] = (byte)count;
                pixels[i] = count == 0 ? 0 : Color;
            }
        }
    }

    // 집중 그룹의 선택 픽셀만 보유한다. 큰 단일 그룹에서 Dictionary가 전체 배열보다
    // 커지는 경우에는 기존 밀집 표현으로 제한한다. 업무 선택의 권위는 Report에 있다.
    internal sealed class FocusedPixelCounts
    {
        private readonly Dictionary<int, int> _sparse;
        private readonly int[] _dense;

        public FocusedPixelCounts(int totalSlots, int memberCount)
        {
            if ((long)memberCount * 32 < (long)totalSlots * sizeof(int))
                _sparse = new Dictionary<int, int>();
            else _dense = new int[totalSlots];
        }

        internal bool IsSparse => _sparse != null;
        internal int StoredEntries => _sparse?.Count ?? _dense.Length;
        public void Clear()
        {
            if (_sparse != null) _sparse.Clear();
            else Array.Clear(_dense, 0, _dense.Length);
        }

        public void Change(int slot, int direction, out int oldCount, out int count)
        {
            if (_sparse != null) _sparse.TryGetValue(slot, out oldCount);
            else oldCount = _dense[slot];
            count = oldCount + direction;
            if (count < 0) throw new InvalidOperationException("Focused selection is out of sync.");
            if (_sparse != null)
            {
                if (count == 0) _sparse.Remove(slot);
                else _sparse[slot] = count;
            }
            else _dense[slot] = count;
        }

        public void Render(int[] pixels, byte[] coverage, int width, int height, ReadOnlySpan<int> keys)
        {
            if (_dense != null)
            {
                ChartSelectionRaster.Rebuild(pixels, coverage, width, height, keys, _dense);
                return;
            }
            Array.Clear(pixels, 0, pixels.Length);
            Array.Clear(coverage, 0, coverage.Length);
            foreach (var pair in _sparse)
                ChartSelectionRaster.Paint(pixels, coverage, width, height, keys[pair.Key], 1);
        }
    }
}
