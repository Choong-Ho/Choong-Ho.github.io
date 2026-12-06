using System;

namespace IndependentDemo.Core
{
    public sealed class Measurement
    {
        #region Properties
        public int Id
        {
            get;
        }

        public int JobID => 1 + Lot * 6 + Id / 640 % 6;

        public int GroupNumber => 1 + Id % 3;

        public int Seq => Id;

        public bool NoImageInfo => Id % 291 == 0;

        public int Lot => Id % 2;

        public int Die => (Id / 2) % 20;

        public int X => (Id / 40) % 4;

        public int Y => (Id / 40) % 16 / 4;

        public double CD
        {
            get;
        }

        public string Label => $"Lot {Lot + 1} / Die {Die} / #{Id} / CD {CD:F3}";
        #endregion
        #region Constructors
        public Measurement(int id, int seed = 0)
        {
            Id = id;
            // 동일 seed를 재사용하면 같은 분석 데이터를 다시 열 수 있다.
            uint noise = unchecked((uint)(id + seed) * 2654435761u);
            noise ^= noise >> 16;
            int kind = seed & 3;
            double drift = GetDrift(kind);
            CD = 29.5 + drift + (noise / (double)uint.MaxValue - 0.5) * 2.5;
        }
        #endregion
        #region Methods
        // 정상 편차, 반경 방향 편차, 국소 편차, Lot 간 편차를 구분한다.
        private double GetDrift(int kind)
        {
            switch (kind)
            {
                case 1:
                    double dx = Die % 5 - 2;
                    double dy = Die / 5 - 1.5;
                    return Math.Sqrt(Math.Pow(dx, 2) + Math.Pow(dy, 2)) * 0.8;
                case 2:
                    return Die == 7 || Die == 8 ? 1.8 : 0;
                case 3:
                    return Lot == 1 ? 1.5 : 0;
                default:
                    return 0;
            }
        }
        #endregion
    }
}
