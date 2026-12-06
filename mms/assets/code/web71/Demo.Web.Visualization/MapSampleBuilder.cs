using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 원본 계측 객체는 참조하고 좌표별 합계와 ID만 보관한다. GroupBy의 중간 그룹/반복 열거를 없앤다.
    internal sealed class MapSampleBuilder
    {
        #region Fields
        private sealed class Bucket
        {
            public Measurement First;
            public double Sum;
            public readonly List<int> Ids = new List<int>();
        }

        private readonly Dictionary<MapPosition, Bucket> _buckets = new Dictionary<MapPosition, Bucket>();
        private readonly List<MapPosition> _order = new List<MapPosition>();
        #endregion
        #region Properties
        public MapSample[] Samples
        {
            get;
            private set;
        }

        public MapRegionSample[] Regions
        {
            get;
            private set;
        }
        public PagedIdIndex<MapSample> SampleById
        {
            get;
        } = new PagedIdIndex<MapSample>();

        public Dictionary<MapSample, MapRegionSample> RegionBySample
        {
            get;
        } = new Dictionary<MapSample, MapRegionSample>();
        #endregion
        #region Methods
        public static MapSampleBuilder Build(IEnumerable<Measurement> rows, bool die)
        {
            var builder = new MapSampleBuilder();
            foreach (var step in builder.BuildSteps(rows, die))
            {
            }
            return builder;
        }

        public static async Task<MapSampleBuilder> BuildAsync(IEnumerable<Measurement> rows, bool die, CancellationToken token)
        {
            var builder = new MapSampleBuilder();
            var budget = Stopwatch.StartNew();
            token.ThrowIfCancellationRequested();
            foreach (var step in builder.BuildSteps(rows, die))
            {
                token.ThrowIfCancellationRequested();
                if (budget.ElapsedMilliseconds >= 4)
                {
                    await Task.Delay(1, token);
                    budget.Restart();
                }
            }
            token.ThrowIfCancellationRequested();
            return builder;
        }

        private IEnumerable<int> BuildSteps(IEnumerable<Measurement> rows, bool die)
        {
            int processed = 0;
            foreach (var row in rows)
            {
                var position = MapCoordinates.Defect(row, die);
                if (!_buckets.TryGetValue(position, out var bucket))
                {
                    bucket = new Bucket { First = row };
                    _buckets.Add(position, bucket);
                    _order.Add(position);
                }
                bucket.Ids.Add(row.Id);
                bucket.Sum += row.CD;
                if ((++processed & 511) == 0)
                {
                    yield return processed;
                }
            }

            Samples = new MapSample[_order.Count];
            var regions = new Dictionary<MapPosition, List<MapSample>>();
            var regionOrder = new List<MapPosition>();
            for (int i = 0; i < Samples.Length; i++)
            {
                var position = _order[i];
                var bucket = _buckets[position];
                var sample = Samples[i] = new MapSample(position, bucket.First, bucket.Sum / bucket.Ids.Count, bucket.Ids.ToArray());
                var regionPosition = MapCoordinates.Region(bucket.First, die);
                if (!regions.TryGetValue(regionPosition, out var group))
                {
                    group = new List<MapSample>();
                    regions.Add(regionPosition, group);
                    regionOrder.Add(regionPosition);
                }
                group.Add(sample);
                yield return processed;
            }
            Regions = new MapRegionSample[regionOrder.Count];
            for (int i = 0; i < Regions.Length; i++)
            {
                var position = regionOrder[i];
                var region = Regions[i] = new MapRegionSample(position, regions[position].ToArray());
                foreach (var sample in region.Defects)
                {
                    RegionBySample.Add(sample, region);
                    foreach (int id in sample.Ids)
                    {
                        SampleById.Add(id, sample);
                        if ((++processed & 511) == 0)
                        {
                            yield return processed;
                        }
                    }
                }
            }
            _buckets.Clear();
            _order.Clear();
        }
        #endregion
    }
}
