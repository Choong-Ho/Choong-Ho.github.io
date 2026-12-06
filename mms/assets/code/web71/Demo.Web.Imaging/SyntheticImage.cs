using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    internal static class SyntheticImage
    {
        public static async Task<BitmapSource> CreateAsync(Measurement row, int size, CancellationToken token)
        {
            // 단일 스레드 WASM에서 긴 픽셀 계산을 입력 처리와 교대로 실행한다.
            // 실제 worker 사용이 아니며 UI 객체는 소유 스레드에서만 생성·갱신한다.
            if (size > 128)
            {
                await Task.Delay(1, token);
            }

            token.ThrowIfCancellationRequested();
            var pixels = new int[size * size];
            var stripes = new int[size];
            for (int x = 0; x < size; x++)
            {
                stripes[x] = SyntheticPixel.Stripe(row, x, size);
            }

            uint seed = SyntheticPixel.Seed(row);
            long slice = Stopwatch.GetTimestamp();
            for (int y = 0; y < size; y++)
            {
                token.ThrowIfCancellationRequested();
                int offset = y * size;
                for (int x = 0; x < size; x++)
                {
                    int value = SyntheticPixel.Sample(seed, offset + x, stripes[x]);
                    pixels[offset + x] = unchecked((int)(0xff000000u | (uint)(value * 0x010101)));
                }

                if (Stopwatch.GetElapsedTime(slice).TotalMilliseconds >= 4)
                {
                    await Task.Delay(1, token);
                    slice = Stopwatch.GetTimestamp();
                }
            }

            token.ThrowIfCancellationRequested();
            return RasterSurface.CreateImage(pixels, size, size);
        }
    }
}
