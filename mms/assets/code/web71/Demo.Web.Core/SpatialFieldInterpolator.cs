using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using MathNet.Numerics.LinearAlgebra;
using MathNet.Numerics.LinearAlgebra.Factorization;

namespace IndependentDemo.Core
{
    // 정규화 좌표와 집계 CD를 스냅샷으로 소유한다. 준비 완료 후에만 모델을 게시한다.
    // 실제 계측값을 우선하며 불안정한 모델은 기존 IDW로 대체한다.
    public sealed class SpatialFieldInterpolator
    {
        private readonly (MapPosition Position, double Value)[] _samples;
        private readonly double[] _residuals;
        private readonly Plane _plane;
        private readonly double _min, _max;
        private readonly double[] _rbf;
        public bool UsesRbf => _rbf.Length != 0;
        public double RbfValidationRmse
        {
            get;
        }
        public bool UsesTrendCorrection
        {
            get;
        }
        public double BaselineValidationRmse
        {
            get;
        }
        public double TrendValidationRmse
        {
            get;
        }

        private readonly record struct Plane(double X, double Y, double Value, double SlopeX, double SlopeY)
        {
            public double At(double x, double y) => Value + SlopeX * (x - X) + SlopeY * (y - Y);
        }

        public SpatialFieldInterpolator(
            (MapPosition Position, double Value)[] samples,
            CancellationToken token = default)
            : this(PrepareSynchronously(samples, token))
        {
        }

        private SpatialFieldInterpolator(Preparation prepared)
        {
            _samples = prepared.Samples;
            _min = prepared.Minimum;
            _max = prepared.Maximum;
            _plane = prepared.TrendPlane;
            _residuals = prepared.Residuals;
            _rbf = prepared.RbfCoefficients;
            UsesTrendCorrection = prepared.UsesTrend;
            BaselineValidationRmse = prepared.BaselineRmse;
            TrendValidationRmse = prepared.TrendRmse;
            RbfValidationRmse = prepared.RbfRmse;
        }

        private static Preparation PrepareSynchronously(
            (MapPosition Position, double Value)[] samples,
            CancellationToken token)
        {
            var prepared = new Preparation(samples, token);
            foreach (var step in prepared.Steps(token))
            {
                token.ThrowIfCancellationRequested();
            }
            return prepared;
        }

        public static async Task<SpatialFieldInterpolator> CreateAsync(
            (MapPosition Position, double Value)[] samples,
            CancellationToken token = default)
        {
            var prepared = new Preparation(samples, token);
            var budget = Stopwatch.StartNew();
            foreach (var step in prepared.Steps(token))
            {
                token.ThrowIfCancellationRequested();
                if (budget.ElapsedMilliseconds >= 4)
                {
                    await Task.Delay(1, token);
                    budget.Restart();
                }
            }

            token.ThrowIfCancellationRequested();
            return new SpatialFieldInterpolator(prepared);
        }

        // 준비 단계에서만 쓰는 상태다. 비동기 취소나 실패 시 외부로 모델이 게시되지 않는다.
        private sealed class Preparation
        {
            private const int InverseBlockSize = 8;
            public readonly (MapPosition Position, double Value)[] Samples;
            public double Minimum = double.PositiveInfinity;
            public double Maximum = double.NegativeInfinity;
            public Plane TrendPlane;
            public double[] Residuals = Array.Empty<double>();
            public double[] RbfCoefficients = Array.Empty<double>();
            public bool UsesTrend;
            public double BaselineRmse = double.NaN;
            public double TrendRmse = double.NaN;
            public double RbfRmse = double.NaN;

            public Preparation((MapPosition Position, double Value)[] samples, CancellationToken token)
            {
                ArgumentNullException.ThrowIfNull(samples);
                token.ThrowIfCancellationRequested();
                Samples = ((MapPosition Position, double Value)[])samples.Clone();
            }

            public IEnumerable<int> Steps(CancellationToken token)
            {
                var unique = new HashSet<MapPosition>();
                int index = 0;
                foreach (var sample in Samples)
                {
                    token.ThrowIfCancellationRequested();
                    if (!double.IsFinite(sample.Value) || !double.IsFinite(sample.Position.X) ||
                        !double.IsFinite(sample.Position.Y) || Math.Abs(sample.Position.X) > 1 ||
                        Math.Abs(sample.Position.Y) > 1 || !unique.Add(sample.Position))
                    {
                        throw new ArgumentException("Expected finite, unique, normalized aggregate samples.", "samples");
                    }
                    Minimum = Math.Min(Minimum, sample.Value);
                    Maximum = Math.Max(Maximum, sample.Value);
                    if ((++index & 15) == 0)
                    {
                        yield return 0;
                    }
                }

                if (Samples.Length > 0 && !double.IsFinite(Maximum - Minimum))
                {
                    throw new ArgumentException("Non-finite sample span.", "samples");
                }
                if (Samples.Length < 4 || Samples.Length > 128 || Minimum == Maximum || !TryFit(-1, out var plane))
                {
                    yield break;
                }

                double baselineError = 0;
                double trendError = 0;
                for (int i = 0; i < Samples.Length; i++)
                {
                    token.ThrowIfCancellationRequested();
                    if (!TryFit(i, out var fold))
                    {
                        yield break;
                    }
                    var query = Samples[i];
                    double weighted = 0;
                    double residual = 0;
                    double weights = 0;
                    double lo = double.PositiveInfinity;
                    double hi = double.NegativeInfinity;
                    for (int j = 0; j < Samples.Length; j++)
                    {
                        if (i == j)
                        {
                            continue;
                        }
                        var other = Samples[j];
                        double w = Weight(query.Position.X, query.Position.Y, other.Position);
                        weights += w;
                        weighted += w * (other.Value - fold.Value);
                        residual += w * (other.Value - fold.At(other.Position.X, other.Position.Y));
                        lo = Math.Min(lo, other.Value);
                        hi = Math.Max(hi, other.Value);
                    }
                    double baseline = Math.Clamp(fold.Value + weighted / weights, lo, hi);
                    double corrected = Math.Clamp(fold.At(query.Position.X, query.Position.Y) + residual / weights, lo, hi);
                    baselineError += Square(baseline - query.Value);
                    trendError += Square(corrected - query.Value);
                    yield return 0;
                }

                BaselineRmse = Math.Sqrt(baselineError / Samples.Length);
                TrendRmse = Math.Sqrt(trendError / Samples.Length);
                // 관측에 사용되지 않은 계측값의 RMSE가 5% 이상 개선될 때만 채택한다.
                bool useTrend = double.IsFinite(TrendRmse) && TrendRmse < .95 * BaselineRmse;
                double incumbent = useTrend ? TrendRmse : BaselineRmse;
                if (Samples.Length >= 6)
                {
                    var candidate = new RbfCandidate();
                    foreach (var step in PrepareRbf(token, candidate))
                    {
                        yield return step;
                    }
                    if (candidate.Coefficients.Length > 0)
                    {
                        RbfRmse = candidate.Rmse;
                        if (candidate.Rmse < .95 * incumbent)
                        {
                            RbfCoefficients = candidate.Coefficients;
                            yield break;
                        }
                    }
                }

                if (!useTrend)
                {
                    yield break;
                }
                TrendPlane = plane;
                Residuals = new double[Samples.Length];
                for (int i = 0; i < Samples.Length; i++)
                {
                    var sample = Samples[i];
                    Residuals[i] = sample.Value - plane.At(sample.Position.X, sample.Position.Y);
                }
                UsesTrend = true;
            }

            private sealed class RbfCandidate
            {
                public double[] Coefficients = Array.Empty<double>();
                public double Rmse = double.NaN;
            }

            private IEnumerable<int> PrepareRbf(CancellationToken token, RbfCandidate candidate)
            {
                int n = Samples.Length;
                int size = n + 3;
                var matrix = Matrix<double>.Build.Dense(size, size);
                var rhs = Vector<double>.Build.Dense(size);
                double origin = Samples[0].Value;
                for (int i = 0; i < n; i++)
                {
                    token.ThrowIfCancellationRequested();
                    var sample = Samples[i];
                    rhs[i] = sample.Value - origin;
                    for (int j = 0; j < i; j++)
                    {
                        double kernel = ThinPlate(DistanceSquared(sample.Position.X, sample.Position.Y, Samples[j].Position));
                        matrix[i, j] = kernel;
                        matrix[j, i] = kernel;
                    }
                    matrix[i, n] = matrix[n, i] = 1;
                    matrix[i, n + 1] = matrix[n + 1, i] = sample.Position.X;
                    matrix[i, n + 2] = matrix[n + 2, i] = sample.Position.Y;
                    yield return 0;
                }

                token.ThrowIfCancellationRequested();
                if (!TryFactor(matrix, out var factor))
                {
                    yield break;
                }
                yield return 0;
                token.ThrowIfCancellationRequested();
                if (!TrySolve(factor, rhs, out var result))
                {
                    yield break;
                }
                if ((matrix * result - rhs).InfinityNorm() > 1e-8 * Math.Max(1, rhs.InfinityNorm()))
                {
                    yield break;
                }
                yield return 0;

                // 전체 역행렬은 보관하지 않는다. LOO에 필요한 대각과 정확한 무한 노름만 누적한다.
                // 같은 LU로 8개 열씩 풀어 계산 중 취소 및 UI 양보 지점을 제공한다.
                var diagonal = new double[n];
                var rowSums = new double[size];
                var identity = Matrix<double>.Build.Dense(size, InverseBlockSize);
                var block = Matrix<double>.Build.Dense(size, InverseBlockSize);
                for (int start = 0; start < size; start += InverseBlockSize)
                {
                    token.ThrowIfCancellationRequested();
                    int width = Math.Min(InverseBlockSize, size - start);
                    identity.Clear();
                    for (int column = 0; column < width; column++)
                    {
                        identity[start + column, column] = 1;
                    }
                    if (!TrySolve(factor, identity, block))
                    {
                        yield break;
                    }
                    for (int column = 0; column < width; column++)
                    {
                        int globalColumn = start + column;
                        if (globalColumn < n)
                        {
                            diagonal[globalColumn] = block[globalColumn, column];
                        }
                        for (int row = 0; row < size; row++)
                        {
                            rowSums[row] += Math.Abs(block[row, column]);
                        }
                    }
                    yield return 0;
                }

                double inverseNorm = 0;
                foreach (double sum in rowSums)
                {
                    inverseNorm = Math.Max(inverseNorm, sum);
                }
                double scale = matrix.InfinityNorm() * inverseNorm;
                if (!double.IsFinite(scale) || scale > 1e10)
                {
                    yield break;
                }

                double error = 0;
                for (int i = 0; i < n; i++)
                {
                    token.ThrowIfCancellationRequested();
                    double value = diagonal[i];
                    if (!double.IsFinite(value) || Math.Abs(value) < 1e-12)
                    {
                        yield break;
                    }
                    double prediction = Samples[i].Value - result[i] / value;
                    if (!double.IsFinite(prediction))
                    {
                        yield break;
                    }
                    double lo = double.PositiveInfinity;
                    double hi = double.NegativeInfinity;
                    for (int j = 0; j < n; j++)
                    {
                        if (i == j)
                        {
                            continue;
                        }
                        lo = Math.Min(lo, Samples[j].Value);
                        hi = Math.Max(hi, Samples[j].Value);
                    }
                    error += Square(Math.Clamp(prediction, lo, hi) - Samples[i].Value);
                    yield return 0;
                }

                double rmse = Math.Sqrt(error / n);
                if (!double.IsFinite(rmse))
                {
                    yield break;
                }
                var coefficients = result.ToArray();
                foreach (double coefficient in coefficients)
                {
                    if (!double.IsFinite(coefficient))
                    {
                        yield break;
                    }
                }
                candidate.Coefficients = coefficients;
                candidate.Rmse = rmse;
            }

            private static bool TryFactor(Matrix<double> matrix, out LU<double> factor)
            {
                factor = null;
                try
                {
                    factor = matrix.LU();
                    return true;
                }
                catch (ArgumentException) { return false; }
                catch (InvalidOperationException) { return false; }
            }

            private static bool TrySolve(LU<double> factor, Vector<double> rhs, out Vector<double> result)
            {
                result = null;
                try
                {
                    result = factor.Solve(rhs);
                    return true;
                }
                catch (ArgumentException) { return false; }
                catch (InvalidOperationException) { return false; }
            }

            private static bool TrySolve(LU<double> factor, Matrix<double> rhs, Matrix<double> result)
            {
                try
                {
                    factor.Solve(rhs, result);
                    return true;
                }
                catch (ArgumentException) { return false; }
                catch (InvalidOperationException) { return false; }
            }

            private bool TryFit(int skip, out Plane plane)
            {
                plane = default;
                int count = Samples.Length - (skip >= 0 ? 1 : 0);
                double mx = 0, my = 0, mv = 0;
                int n = 0;
                for (int i = 0; i < Samples.Length; i++)
                {
                    if (i == skip) continue;
                    var p = Samples[i]; n++;
                    mx += (p.Position.X - mx) / n;
                    my += (p.Position.Y - my) / n;
                    mv += (p.Value - mv) / n;
                }
                if (count < 3) return false;
                double xx = 0, xy = 0, yy = 0, xv = 0, yv = 0;
                for (int i = 0; i < Samples.Length; i++)
                {
                    if (i == skip) continue;
                    var p = Samples[i];
                    double x = p.Position.X - mx, y = p.Position.Y - my, v = p.Value - mv;
                    xx += x*x; xy += x*y; yy += y*y; xv += x*v; yv += y*v;
                }
                double trace = xx + yy, det = xx*yy - xy*xy;
                // Normalized two-dimensional geometry, with explicit rank/conditioning guard.
                if (!(trace > 0 && det > 1e-10 * trace * trace)) return false;
                double bx = (xv*yy - yv*xy)/det, by = (yv*xx - xv*xy)/det;
                if (!double.IsFinite(bx) || !double.IsFinite(by) || !double.IsFinite(mv)) return false;
                plane = new Plane(mx, my, mv, bx, by);
                return true;
            }

        }

        private static double ThinPlate(double distanceSquared) =>
            distanceSquared <= 0 ? 0 : .5 * distanceSquared * Math.Log(distanceSquared);

        private static double Square(double value) => value * value;
        private static double DistanceSquared(double x, double y, MapPosition p) => Square(x-p.X)+Square(y-p.Y);
        private static double Weight(double x, double y, MapPosition p) => 1 / Math.Max(1e-24, DistanceSquared(x,y,p));

        public double Evaluate(double x, double y)
        {
            if (!double.IsFinite(x) || !double.IsFinite(y) || Math.Abs(x)>1 || Math.Abs(y)>1)
                throw new ArgumentOutOfRangeException(nameof(x), "Expected a normalized finite position.");
            if (_samples.Length == 0) return double.NaN;
            if (_min == _max) return _min;
            if (UsesRbf)
            {
                int n = _samples.Length;
                double value = _samples[0].Value + _rbf[n] + _rbf[n+1] * x + _rbf[n+2] * y;
                for (int i = 0; i < n; i++)
                {
                    double d = DistanceSquared(x, y, _samples[i].Position);
                    if (d == 0) return _samples[i].Value;
                    value += _rbf[i] * ThinPlate(d);
                }
                return Math.Clamp(value, _min, _max);
            }
            double sum = 0, weights = 0;
            // Same O(n) evaluation as IDW; the optional residuals are precomputed.
            double origin = _samples[0].Value;
            for (int i = 0; i < _samples.Length; i++)
            {
                var sample = _samples[i];
                double d = DistanceSquared(x,y,sample.Position);
                if (d == 0) return sample.Value;
                double w = 1 / Math.Max(1e-24,d);
                weights += w;
                sum += w * (UsesTrendCorrection ? _residuals[i] : sample.Value - origin);
            }
            double result = (UsesTrendCorrection ? _plane.At(x,y) : origin) + sum / weights;
            // Do not advertise extrapolated process extremes outside the observed value range.
            return Math.Clamp(result, _min, _max);
        }
    }
}
