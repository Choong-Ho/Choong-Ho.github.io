using IndependentDemo.Core;

namespace MmsWebLab
{
    // 한 Die 또는 Shot의 물리 영역과 그 안의 측정 위치를 분리한다.
    // 측정 ID는 기존 Defect 모델이 소유하므로 영역에서 다시 복제하지 않는다.
    public sealed class MapRegionSample
    {
        #region Properties
        public MapPosition Position
        {
            get;
        }

        public MapSample[] Defects
        {
            get;
        }

        public double Average
        {
            get;
        }
        #endregion

        #region Constructors
        public MapRegionSample(MapPosition position, MapSample[] defects)
        {
            Position = position;
            Defects = defects;
            double sum = 0;
            int count = 0;
            foreach (var sample in defects)
            {
                sum += sample.Average * sample.Ids.Length;
                count += sample.Ids.Length;
            }

            Average = count == 0 ? 0 : sum / count;
        }
        #endregion
    }
}
