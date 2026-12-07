using System;

namespace IndependentDemo.Core
{
    // UI 기술과 독립적인 좌표 계산. 선택한 영역의 중심과 일반 확대의 고정점을 구분한다.
    public static class MapCamera
    {
        public const double MinimumScale = 1;
        public const double MaximumScale = 8;

        #region Methods
        public static double ClampOffset(double size, double scale, double offset) =>
            Math.Max(size * (1 - scale), Math.Min(0, offset));

        public static (double Scale, double X, double Y) Zoom(double size, double scale,
            double x, double y, double multiplier, double anchorX, double anchorY, bool centerRegion)
        {
            double next = Math.Max(MinimumScale, Math.Min(MaximumScale, scale * multiplier));
            double targetX = centerRegion ? size / 2 : anchorX;
            double targetY = centerRegion ? size / 2 : anchorY;
            return (next,
                ClampOffset(size, next, targetX - (anchorX - x) * next / scale),
                ClampOffset(size, next, targetY - (anchorY - y) * next / scale));
        }

        public static double ClampPoint(double size, double value) => Math.Max(0, Math.Min(size, value));
        #endregion
    }
}
