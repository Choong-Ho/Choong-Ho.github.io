using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Input;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;

namespace MmsWebLab
{
    internal static class SyntheticImage
    {
        public static WriteableBitmap Create(Measurement row, int size)
        {
            var bitmap = new WriteableBitmap(size, size);
            var pixels = bitmap.Pixels;
            for (int y = 0; y < size; y++)
            {
                for (int x = 0; x < size; x++)
                {
                    int value = SyntheticPixel.Sample(row, x, y, size);
                    pixels[y * size + x] = unchecked((int)(0xff000000u | (uint)(value * 0x010101)));
                }
            }

            bitmap.Invalidate();
            return bitmap;
        }
    }
}
