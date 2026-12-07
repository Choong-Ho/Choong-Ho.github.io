using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;

namespace IndependentDemo.Core
{
    // 계측 데이터는 한 번만 소유한다. 범위 조회는 실제 메타데이터로 생성한 인덱스를 이용한다.
    internal sealed class MeasurementCatalog
    {
        #region Fields
        private readonly int[][] _lotIndices = new int[2][];
        private readonly int[][] _dieIndices = new int[40][];
        private readonly Measurement[][] _jobRows = new Measurement[12][];
        #endregion

        #region Properties
        public Measurement[] Rows
        {
            get;
        }
        public IEnumerable<Measurement[]> JobRows => _jobRows;
        #endregion

        #region Constructors
        private MeasurementCatalog(int count)
        {
            Rows = new Measurement[count];
        }

        public MeasurementCatalog(int count, int seed) : this(count)
        {
            foreach (var step in BuildSteps(seed))
            {
                // 동기 사용자는 동일한 인덱스 생성 알고리즘을 사용한다.
            }
        }
        #endregion

        #region Methods
        public static async Task<MeasurementCatalog> CreateAsync(int count, int seed, CancellationToken token)
        {
            token.ThrowIfCancellationRequested();
            var catalog = new MeasurementCatalog(count);
            var budget = Stopwatch.StartNew();
            foreach (var step in catalog.BuildSteps(seed))
            {
                token.ThrowIfCancellationRequested();
                if (budget.ElapsedMilliseconds >= 4)
                {
                    await Task.Delay(1, token);
                    budget.Restart();
                }
            }
            token.ThrowIfCancellationRequested();
            return catalog;
        }

        // 작은 배치 경계에서만 실행권을 양보한다. WASM의 별도 스레드를 가정하지 않는다.
        private IEnumerable<int> BuildSteps(int seed)
        {
            var lotCounts = new int[2];
            var dieCounts = new int[40];
            var jobCounts = new int[12];
            for (int id = 0; id < Rows.Length; id++)
            {
                var row = Rows[id] = new Measurement(id, seed);
                lotCounts[row.Lot]++;
                dieCounts[row.Lot * 20 + row.Die]++;
                jobCounts[row.JobID - 1]++;
                if ((id & 511) == 511)
                {
                    yield return id;
                }
            }

            for (int lot = 0; lot < lotCounts.Length; lot++)
            {
                _lotIndices[lot] = new int[lotCounts[lot]];
            }
            for (int i = 0; i < dieCounts.Length; i++)
            {
                _dieIndices[i] = new int[dieCounts[i]];
            }
            for (int i = 0; i < jobCounts.Length; i++)
            {
                _jobRows[i] = new Measurement[jobCounts[i]];
            }
            Array.Clear(jobCounts, 0, jobCounts.Length);
            Array.Clear(lotCounts, 0, lotCounts.Length);
            Array.Clear(dieCounts, 0, dieCounts.Length);
            foreach (var row in Rows)
            {
                int dieIndex = row.Lot * 20 + row.Die;
                _lotIndices[row.Lot][lotCounts[row.Lot]++] = row.Id;
                _dieIndices[dieIndex][dieCounts[dieIndex]++] = row.Id;
                int job = row.JobID - 1;
                _jobRows[job][jobCounts[job]++] = row;
                if ((row.Id & 511) == 511)
                {
                    yield return row.Id;
                }
            }
        }

        public int CountDie(int index) => _dieIndices[index].Length;

        public IEnumerable<Measurement> Enumerate(int? lot, int? die)
        {
            if (!lot.HasValue && !die.HasValue)
            {
                return Rows;
            }

            if (lot.HasValue)
            {
                return EnumerateIndices(die.HasValue ? _dieIndices[lot.Value * 20 + die.Value] : _lotIndices[lot.Value]);
            }

            // 두 Lot의 계측 ID 순서를 합치므로 차트 및 전체 목록의 순서가 달라지지 않는다.
            return MergeDieIndices(_dieIndices[die.Value], _dieIndices[20 + die.Value]);
        }

        private IEnumerable<Measurement> EnumerateIndices(int[] indices)
        {
            foreach (int id in indices)
            {
                yield return Rows[id];
            }
        }

        private IEnumerable<Measurement> MergeDieIndices(int[] left, int[] right)
        {
            int a = 0;
            int b = 0;
            while (a < left.Length && b < right.Length)
            {
                yield return Rows[left[a] < right[b] ? left[a++] : right[b++]];
            }

            while (a < left.Length)
            {
                yield return Rows[left[a++]];
            }

            while (b < right.Length)
            {
                yield return Rows[right[b++]];
            }
        }
        #endregion
    }
}
