using System;

namespace IndependentDemo.Core
{
    public static class SyntheticPixel
    {
        // 66차의 독립 이미지 시연과 같은 네 가지 형태를 C#으로 재구성한다.
        // 동일 계측 ID의 썸네일과 확대 이미지에 같은 정규화 좌표/패턴을 사용한다.
        public static uint Seed(Measurement row) => unchecked((uint)row.Id * 2654435761u + 17);
        public static string PatternName(Measurement row) => (row.Id / 2 % 4) switch
        {
            0 => "Vertical line", 1 => "Horizontal line", 2 => "Contact array", _ => "Segmented line"
        };

        public static int Sample(Measurement row, int x, int y, int size)
        {
            uint seed = Seed(row);
            int type = row.Id / 2 % 4;
            double u = (x + 0.5) / size;
            double v = (y + 0.5) / size;
            double pitch = 5 + (seed % 4);
            double phase = ((seed >> 9) & 255) / 255.0 * 0.2;
            double skew = ((int)((seed >> 17) & 255) - 128) / 1280.0;
            double px = (type == 1 ? v + skew * u : u + skew * v) * pitch + phase;
            double py = v * 7;
            double fx = px - Math.Floor(px);
            double fy = py - Math.Floor(py);
            double half = 0.15 + ((seed >> 4) & 15) / 100.0;
            double distance = Math.Abs(fx - 0.5);
            bool feature = distance < half;
            if (type == 2)
            {
                double a = distance / half, b = (fy - 0.5) / 0.28;
                feature = a * a + b * b < 1;
            }
            else if (type == 3)
            {
                double shifted = px - 0.28;
                double sx = Math.Abs(shifted - Math.Floor(shifted) - 0.5);
                feature = v < 0.44 ? feature : v > 0.56 ? sx < half :
                    fx > 0.32 && fx < 0.9;
            }

            // 약한 계측 위치는 일부 ID에만 작은 국소 변형을 준다. 실제 결함 데이터가 아니다.
            double dx = u - (0.3 + (seed & 15) / 40.0), dy = v - 0.5;
            if (row.IsWeakPoint && dx * dx + dy * dy < 0.0025) feature = !feature;
            uint noise = unchecked(seed + (uint)(u * 2048) * 747796405u + (uint)(v * 2048) * 2891336453u);
            noise ^= noise >> 16;
            int edge = (int)Math.Clamp((half - distance) * 220, 0, 40);
            int value = (feature ? 150 + edge : 42 + (int)(v * 35)) + (int)(noise & 31) - 15;
            return Math.Clamp(value, 0, 255);
        }
    }
}
