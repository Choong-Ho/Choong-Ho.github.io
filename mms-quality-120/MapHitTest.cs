using System;
using System.Collections.Generic;

namespace MmsWebLab
{
    // 합성 좌표의 기하 조회만 담당한다. 데이터의 ID별 선택 여부나 화면 수명과 무관하다.
    // Wafer는 LOT당 최대 20구획×16위치, Die는 16구획×4위치다.
    // 기존 집계 순서가 겹치는 영역/동일 거리의 우선순위를 결정한다.
    public static class MapHitTest
    {
        #region Methods
        public static MapRegionSample FindRegion(IReadOnlyList<MapRegionSample> regions,
            double cellSize, double x, double y)
        {
            double half = cellSize / 2;
            foreach (var region in regions)
            {
                if (Math.Abs(region.Position.X - x) <= half && Math.Abs(region.Position.Y - y) <= half)
                {
                    return region;
                }
            }

            return null;
        }

        public static MapSample FindNearestSample(IReadOnlyList<MapSample> samples, double x, double y)
        {
            MapSample nearest = null;
            double best = 0.012;
            foreach (var sample in samples)
            {
                double dx = sample.Position.X - x;
                double dy = sample.Position.Y - y;
                double distance = dx * dx + dy * dy;
                if (distance < best)
                {
                    nearest = sample;
                    best = distance;
                }
            }

            return nearest;
        }

        public static MapRegionSample FindNearestRegion(IReadOnlyList<MapRegionSample> regions, double x, double y)
        {
            MapRegionSample nearest = null;
            double best = double.PositiveInfinity;
            foreach (var region in regions)
            {
                double dx = region.Position.X - x;
                double dy = region.Position.Y - y;
                double distance = dx * dx + dy * dy;
                if (distance < best)
                {
                    nearest = region;
                    best = distance;
                }
            }

            return nearest;
        }
        #endregion
    }
}
