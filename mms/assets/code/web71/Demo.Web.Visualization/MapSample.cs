using IndependentDemo.Core;

namespace MmsWebLab
{
    public sealed class MapSample
    {
        public MapPosition Position
        {
            get;
        }

        public Measurement First
        {
            get;
        }

        public double Average
        {
            get;
        }

        public int[] Ids
        {
            get;
        }

        public MapSample(MapPosition position, Measurement first, double average, int[] ids)
        {
            Position = position;
            First = first;
            Average = average;
            Ids = ids;
        }
    }
}
