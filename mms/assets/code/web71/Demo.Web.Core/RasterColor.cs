using System;
using System.Runtime.CompilerServices;

namespace IndependentDemo.Core
{
    // 픽셀 버퍼는 RGBA 바이트 순서(정수 표현은 little-endian ABGR)를 사용한다.
    public static class RasterColor
    {
        public static bool IsValidRange(double minimum, double maximum) =>
            double.IsFinite(minimum) && double.IsFinite(maximum) && minimum < maximum && double.IsFinite(maximum - minimum);

        public static int FromRgb(uint rgb) => Rgba((rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255);

        // t is normalized by the caller. The legend uses the same transfer functions as the raster.
        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        public static int Heat(double t) => Rgba((uint)(50 + 200 * t),
            (uint)(180 + 40 * Math.Sin(t * Math.PI) - 90 * t), (uint)(125 * (1 - t)));

        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        public static int Cdu(double t, bool blue) => Rgba(
            blue ? (byte)(20 + 190 * t) : (byte)(35 + 210 * t),
            blue ? (byte)(30 + 185 * t) : (byte)(150 + 45 * Math.Sin(t * Math.PI)),
            blue ? (byte)(110 + 145 * t) : (byte)(220 - 165 * t));

        public static int Rgba(uint red, uint green, uint blue, uint alpha = 255)
            => unchecked((int)(alpha << 24 | blue << 16 | green << 8 | red));
    }
}
