using System;

namespace IndependentDemo.Core
{
    // 합성 데이터의 좌표 규약. 렌더링, Hit-test, 보간이 같은 위치를 사용한다.
    public struct MapPosition : IEquatable<MapPosition>
    {
        public MapPosition(double x, double y)
        {
            X = x;
            Y = y;
        }

        public double X
        {
            get;
        }

        public double Y
        {
            get;
        }

        public bool Equals(MapPosition other) => X.Equals(other.X) && Y.Equals(other.Y);

        public override bool Equals(object obj) => obj is MapPosition other && Equals(other);

        public override int GetHashCode() => unchecked(X.GetHashCode() * 397 ^ Y.GetHashCode());
    }
}
