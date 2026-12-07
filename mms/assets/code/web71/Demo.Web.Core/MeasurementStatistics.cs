using System;

namespace IndependentDemo.Core
{
    // Welford 누적 계산: 표시 행의 통계와 이미지 로딩은 독립적이다.
    public struct MeasurementStatistics
    {
        #region Fields
        private double _sumSquares;
        #endregion

        #region Properties
        public int Count
        {
            get;
            private set;
        }

        public double Average
        {
            get;
            private set;
        }

        public double Min
        {
            get;
            private set;
        }

        public double Max
        {
            get;
            private set;
        }

        public double ThreeSigma => Count == 0 ? 0 : 3 * Math.Sqrt(Math.Max(0, _sumSquares / Count));
        #endregion

        #region Methods
        public void Add(double value)
        {
            if (Count == 0)
            {
                Min = value;
                Max = value;
            }
            else
            {
                Min = Math.Min(Min, value);
                Max = Math.Max(Max, value);
            }

            Count++;
            double delta = value - Average;
            Average += delta / Count;
            _sumSquares += delta * (value - Average);
        }

        public static MeasurementStatistics Calculate(Measurement[] rows)
        {
            var statistics = new MeasurementStatistics();
            foreach (var row in rows)
            {
                statistics.Add(row.CD);
            }
            return statistics;
        }
        #endregion
    }
}
