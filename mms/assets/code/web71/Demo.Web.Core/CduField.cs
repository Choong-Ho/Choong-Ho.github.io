using System;
using System.Collections.Generic;
using System.Linq;

namespace IndependentDemo.Core
{
    // 원본의 RBF/PWL 알고리즘과는 별개인 합성 IDW 구현.
    // 수치 필드는 표시 색상이나 화면 크기와 무관하다.
    public sealed class CduField
    {
        private readonly float[] _values;

        private CduField(int size, float[] values)
        {
            Size = size;
            _values = values;
        }

        public int Size { get; }

        public static CduField Create(IEnumerable<Measurement> rows, bool die, int size)
        {
            if (size < 16 || size > 128)
            {
                throw new ArgumentOutOfRangeException(nameof(size));
            }

            // 동일 물리 위치의 반복 계측값을 먼저 합산한다. 격자마다 원본 10만 행을 순회하지 않는다.
            var samples = rows.GroupBy(row => MapCoordinates.Defect(row, die)).Select(group => new { Position = group.Key, Value = group.Average(row => row.CD) }).ToArray();
            var values = new float[size * size];
            for (int y = 0; y < size; y++)
            {
                double py = 2.0 * y / (size - 1) - 1;
                for (int x = 0; x < size; x++)
                {
                    double px = 2.0 * x / (size - 1) - 1;
                    int offset = y * size + x;
                    if ((!die && px * px + py * py > 1) || samples.Length == 0)
                    {
                        values[offset] = float.NaN;
                        continue;
                    }

                    double sum = 0;
                    double weight = 0;
                    foreach (var sample in samples)
                    {
                        double dx = px - sample.Position.X;
                        double dy = py - sample.Position.Y;
                        double distance = dx * dx + dy * dy;
                        double w = 1 / Math.Max(0.000001, distance);
                        sum += w * sample.Value;
                        weight += w;
                    }

                    values[offset] = (float)(sum / weight);
                }
            }

            return new CduField(size, values);
        }

        // 범위만 변경하면 기존 필드에서 색상 비트맵만 만든다.
        public byte[] Colorize(double minimum, double maximum, string palette = "Thermal")
        {
            if (double.IsNaN(minimum) || double.IsInfinity(minimum) || double.IsNaN(maximum) || double.IsInfinity(maximum) || minimum >= maximum)
            {
                throw new ArgumentOutOfRangeException(nameof(minimum));
            }

            var pixels = new byte[_values.Length * 4];
            for (int i = 0; i < _values.Length; i++)
            {
                if (float.IsNaN(_values[i]))
                {
                    continue;
                }

                double t = Math.Max(0, Math.Min(1, (_values[i] - minimum) / (maximum - minimum)));
                int offset = i * 4;
                if (palette == "Blue")
                {
                    pixels[offset] = (byte)(110 + 145 * t);
                    pixels[offset + 1] = (byte)(30 + 185 * t);
                    pixels[offset + 2] = (byte)(20 + 190 * t);
                }
                else
                {
                    pixels[offset] = (byte)(220 - 165 * t);
                    pixels[offset + 1] = (byte)(150 + 45 * Math.Sin(t * Math.PI));
                    pixels[offset + 2] = (byte)(35 + 210 * t);
                }

                pixels[offset + 3] = 255;
            }

            return pixels;
        }
    }
}
