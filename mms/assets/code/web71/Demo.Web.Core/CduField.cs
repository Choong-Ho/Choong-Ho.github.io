using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;

namespace IndependentDemo.Core
{
    // 원본의 RBF/PWL 알고리즘과는 별개인 합성 IDW 구현.
    // 수치 필드는 표시 색상이나 화면 크기와 무관하다.
    public sealed class CduField
    {
        #region Fields
        private readonly float[] _values;
        #endregion

        #region Constructors
        private CduField(int size, float[] values)
        {
            Size = size;
            _values = values;
        }

        #endregion
        #region Properties
        public int Size
        {
            get;
        }

        #endregion
        #region Methods
        public static CduField Create(IEnumerable<Measurement> rows, bool die, int size)
        {
            ValidateSize(size);
            var samples = Aggregate(rows, die);
            var values = new float[size * size];
            for (int index = 0; index < values.Length; index++)
            {
                values[index] = CalculatePixel(samples, die, size, index);
            }

            return new CduField(size, values);
        }

        // 단일 스레드 WASM에서도 UI 이벤트가 실행될 수 있도록 수치 계산을 시간 단위로 양보한다.
        // 이 메서드는 별도 CPU 스레드 실행을 보장하지 않으며, 표시용 Bitmap은 생성하지 않는다.
        public static async Task<CduField> CreatePreviewAsync(
            int count,
            int seed,
            int size,
            CancellationToken token)
        {
            ValidateSize(size);
            await Task.Delay(1, token);

            // 미리보기는 LOT A의 값만 사용하므로 Report 상태, 선택 집합, 다른 LOT 행을 만들지 않는다.
            var samples = Aggregate(PreviewRows(count, seed), false);
            return await CreateAsync(samples, false, size, token);
        }

        public static async Task<CduField> CreateAsync(
            (MapPosition Position, double Value)[] samples,
            bool die,
            int size,
            CancellationToken token)
        {
            ValidateSize(size);
            await Task.Delay(1, token);
            var values = new float[size * size];
            var budget = Stopwatch.StartNew();
            for (int index = 0; index < values.Length; index++)
            {
                values[index] = CalculatePixel(samples, die, size, index);
                if ((index & 7) == 7 && budget.ElapsedMilliseconds >= 4)
                {
                    token.ThrowIfCancellationRequested();
                    await Task.Delay(1, token);
                    budget.Restart();
                }
            }

            token.ThrowIfCancellationRequested();
            return new CduField(size, values);
        }

        private static IEnumerable<Measurement> PreviewRows(int count, int seed)
        {
            for (int id = 0; id < count; id += 2)
            {
                yield return new Measurement(id, seed);
            }
        }

        private static (MapPosition Position, double Value)[] Aggregate(IEnumerable<Measurement> rows, bool die)
        {
            var aggregates = new Dictionary<MapPosition, (double Sum, int Count)>();
            foreach (var row in rows)
            {
                var position = MapCoordinates.Defect(row, die);
                aggregates.TryGetValue(position, out var aggregate);
                aggregates[position] = (aggregate.Sum + row.CD, aggregate.Count + 1);
            }
            var samples = new (MapPosition Position, double Value)[aggregates.Count];
            int index = 0;
            foreach (var pair in aggregates)
            {
                samples[index++] = (pair.Key, pair.Value.Sum / pair.Value.Count);
            }
            return samples;
        }

        private static void ValidateSize(int size)
        {
            if (size < 16 || size > 128)
            {
                throw new ArgumentOutOfRangeException(nameof(size));
            }
        }

        private static float CalculatePixel(
            (MapPosition Position, double Value)[] samples,
            bool die,
            int size,
            int index)
        {
            double px = 2.0 * (index % size) / (size - 1) - 1;
            double py = 2.0 * (index / size) / (size - 1) - 1;
            if ((!die && px * px + py * py > 1) || samples.Length == 0)
            {
                return float.NaN;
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

            return (float)(sum / weight);
        }

        // 범위만 변경하면 기존 필드에서 색상 비트맵만 만든다.
        public void ColorizeTo(int[] pixels, double minimum, double maximum, string palette = "Thermal")
        {
            if (double.IsNaN(minimum) || double.IsInfinity(minimum) || double.IsNaN(maximum) || double.IsInfinity(maximum) || minimum >= maximum)
            {
                throw new ArgumentOutOfRangeException(nameof(minimum));
            }
            if (pixels.Length != _values.Length)
            {
                throw new ArgumentException("Pixel buffer size does not match the field.", nameof(pixels));
            }

            double range = maximum - minimum;
            bool blue = palette == "Blue";
            for (int i = 0; i < _values.Length; i++)
            {
                float value = _values[i];
                if (float.IsNaN(value))
                {
                    pixels[i] = 0;
                    continue;
                }
                double t = Math.Max(0, Math.Min(1, (value - minimum) / range));
                uint b = blue ? (byte)(110 + 145 * t) : (byte)(220 - 165 * t);
                uint g = blue ? (byte)(30 + 185 * t) : (byte)(150 + 45 * Math.Sin(t * Math.PI));
                uint r = blue ? (byte)(20 + 190 * t) : (byte)(35 + 210 * t);
                pixels[i] = RasterColor.Rgba(r, g, b);
            }
        }
        #endregion
    }
}
