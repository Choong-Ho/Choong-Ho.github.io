namespace IndependentDemo.Core
{
    // 픽셀 버퍼는 RGBA 바이트 순서(정수 표현은 little-endian ABGR)를 사용한다.
    public static class RasterColor
    {
        public static int FromRgb(uint rgb) => Rgba((rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255);

        public static int Rgba(uint red, uint green, uint blue, uint alpha = 255)
            => unchecked((int)(alpha << 24 | blue << 16 | green << 8 | red));
    }
}
