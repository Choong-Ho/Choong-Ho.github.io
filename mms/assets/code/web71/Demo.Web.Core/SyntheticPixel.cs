using System;

namespace IndependentDemo.Core
{
    public static class SyntheticPixel
    {
        public static int Sample(Measurement row, int x, int y, int size)
        {
            uint seed = unchecked((uint)row.Id * 2654435761u + 17);
            uint noise = unchecked(seed + (uint)(y * size + x) * 747796405u);
            noise ^= noise >> 16;
            int stripe = (int)(64 * Math.Sin((double)x / size * 55 + row.Die * .4));
            return Math.Max(0, Math.Min(255, 124 + stripe + (int)(noise & 31)));
        }
    }
}
