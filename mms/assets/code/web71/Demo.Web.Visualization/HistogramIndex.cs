using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 원시 CD의 동일 폭 구간을 분석 범위별로 한 번 구성한다.
    // 반올림된 차트 좌표가 아닌 CD로 분류하며 구간은 [lower, upper), 마지막만 upper 포함.
    // 계측 ID 배열과 역색인만 보유한다. 편집·선택 때 원본 행을 다시 찾지 않는다.
    internal sealed class HistogramIndex
    {
        private int[] _ids = Array.Empty<int>();
        private int[] _starts = new int[1];
        private double[] _edges = Array.Empty<double>();
        private readonly PagedIdIndex<byte> _slotById = new PagedIdIndex<byte>();
        public int BinCount => _starts.Length - 1;
        public int Count => _ids.Length;
        public double Min => BinCount == 0 ? 0 : _edges[0];
        public double Max => BinCount == 0 ? 0 : _edges[BinCount];
        public int Peak
        {
            get;
            private set;
        }
        // 4개 눈금 간격에 정수 빈도를 사용한다. 0건도 분모가 0이 되지 않는다.
        public int AxisMaximum => Math.Max(4, (int)((Peak + 3L) / 4 * 4));
        public int Frequency(int slot) => _starts[slot + 1] - _starts[slot];
        public double Lower(int slot) => _edges[slot];
        public double Upper(int slot) => _edges[slot + 1];
        public ArraySegment<int> Ids(int slot) => new ArraySegment<int>(_ids, _starts[slot], Frequency(slot));
        public bool TryGetSlot(int id, out byte slot) => _slotById.TryGetValue(id, out slot);

        // sqrt(n) 상한 64: 화면의 빈도를 읽을 수 있는 구간 수로 제한한다.
        // 기존 scatter 준비 배열을 재사용하고 512건마다 취소·UI 양보 지점을 둔다.
        // 준비가 끝날 때까지 인덱스는 아직 Report에 게시되지 않는다.
        public IEnumerable<int> BuildSteps(double[] samples, int[] ids, int[] scratch, double min, double max)
        {
            int count = samples.Length;
            if (count == 0) yield break;
            int bins = min == max ? 1 : Math.Clamp((int)Math.Ceiling(Math.Sqrt(count)), 1, 64);
            _edges = new double[bins + 1];
            for (int i = 0; i <= bins; i++) _edges[i] = i == bins ? max : min + (max - min) * i / bins;
            var counts = new int[bins];
            for (int i = 0; i < count; i++)
            {
                double value = samples[i];
                int slot = bins == 1 ? 0 : Math.Clamp((int)((value - min) / (max - min) * bins), 0, bins - 1);
                // 부동소수점 경계에서도 실제 경계 배열의 반개구간 계약을 유지한다.
                while (slot > 0 && value < _edges[slot]) slot--;
                while (slot < bins - 1 && value >= _edges[slot + 1]) slot++;
                scratch[i] = slot;
                counts[slot]++;
                _slotById.Add(ids[i], (byte)slot);
                if ((i & 511) == 511) yield return i;
            }
            _starts = new int[bins + 1];
            var cursor = new int[bins];
            for (int slot = 0; slot < bins; slot++)
            {
                cursor[slot] = _starts[slot];
                _starts[slot + 1] = _starts[slot] + counts[slot];
                Peak = Math.Max(Peak, counts[slot]);
            }
            _ids = new int[count];
            for (int i = 0; i < count; i++)
            {
                _ids[cursor[scratch[i]]++] = ids[i];
                if ((i & 511) == 511) yield return i;
            }
        }
    }

    // 그리기와 hit test가 동일한 사각형을 사용하므로 빈 구간과 막대 밖을 선택하지 않는다.
    internal readonly struct HistogramLayout
    {
        public const int Left = 36, Right = 905, Top = 25, Baseline = 205;
        private readonly HistogramIndex _index;
        public HistogramLayout(HistogramIndex index) => _index = index;
        public int BarLeft(int slot) => Left + (Right - Left) * slot / _index.BinCount + 1;
        public int BarRight(int slot) => Left + (Right - Left) * (slot + 1) / _index.BinCount - 1;
        public int BarTop(int count) => Baseline - (int)Math.Ceiling((Baseline - Top) * (double)count / _index.AxisMaximum);
        public int[] Hit(double x, double y, double endX, double endY)
        {
            double left = Math.Min(x, endX), right = Math.Max(x, endX);
            double top = Math.Min(y, endY), bottom = Math.Max(y, endY);
            var ids = new List<int>();
            for (int slot = 0; slot < _index.BinCount; slot++)
            {
                int frequency = _index.Frequency(slot);
                if (frequency == 0 || right < BarLeft(slot) || left >= BarRight(slot) ||
                    bottom < BarTop(frequency) || top >= Baseline) continue;
                ids.AddRange(_index.Ids(slot));
            }
            return ids.ToArray();
        }
    }
}
