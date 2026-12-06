using System;

namespace IndependentDemo.Core
{
    public static class SyntheticPixel
    {
        public static int Stripe(Measurement row, int x, int size)
        {
            return (int)(64 * Math.Sin((double)x / size * 55 + row.Die * .4));
        }

        public static uint Seed(Measurement row)
        {
            return unchecked((uint)row.Id * 2654435761u + 17);
        }

        public static int Sample(uint seed, int offset, int stripe)
        {
            uint noise = unchecked(seed + (uint)offset * 747796405u);
            noise ^= noise >> 16;
            return Math.Max(0, Math.Min(255, 124 + stripe + (int)(noise & 31)));
        }

        public static int Sample(Measurement row, int x, int y, int size)
        {
            return Sample(Seed(row), y * size + x, Stripe(row, x, size));
        }
    }
}
