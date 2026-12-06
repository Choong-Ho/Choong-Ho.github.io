namespace IndependentDemo.Core
{
    public static class MapCoordinates
    {
        public static double CellSize(bool die) => die ? 0.5 : 2.0 / 6.8;

        public static MapPosition Region(Measurement row, bool die)
        {
            double cell = CellSize(die);
            return die ? new MapPosition((row.X - 1.5) * cell, (row.Y - 1.5) * cell) : new MapPosition((row.Die % 5 - 2) * cell, (row.Die / 5 - 1.5) * cell);
        }

        public static MapPosition Defect(Measurement row, bool die)
        {
            var region = Region(row, die);
            if (die)
            {
                // Wafer에서 선택한 측정 위치와 Die 확대 화면이 동일 공간 위치를 가리킨다.
                return region;
            }
            int index = row.Y * 4 + row.X;
            int count = die ? 2 : 4;
            double cell = CellSize(die);
            return new MapPosition(region.X + ((index % count + 0.5) / count - 0.5) * cell * 0.84, region.Y + ((index / count + 0.5) / count - 0.5) * cell * 0.70);
        }
    }
}
