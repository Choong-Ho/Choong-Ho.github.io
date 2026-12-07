using System.Collections.Generic;

namespace IndependentDemo.Core
{
    // 계산 중 필터가 바뀌어도 기존 요청은 동일한 데이터 범위를 열거한다.
    public sealed class AnalysisScopeSnapshot
    {
        #region Fields
        private readonly MeasurementCatalog _catalog;
        private readonly MeasurementIdSet _excluded;
        #endregion

        #region Properties
        public int? Lot
        {
            get;
        }

        public int? Die
        {
            get;
        }

        public int ExclusionVersion
        {
            get;
        }

        public int EligibleCount
        {
            get;
        }

        public IEnumerable<Measurement> ChartRows => Enumerate(Lot, Die);
        // The immutable catalog is shared by projections; the captured filter
        // still controls membership, never this full catalog reference.
        public IReadOnlyList<Measurement> CatalogRows => _catalog.Rows;

        public int ExclusionStorageBytes => _excluded?.StorageBytes ?? 0;
        #endregion

        #region Constructors
        internal AnalysisScopeSnapshot(MeasurementCatalog catalog, MeasurementIdSet excluded, int? lot,
            int? die, int exclusionVersion, int eligibleCount)
        {
            _catalog = catalog;
            _excluded = excluded;
            Lot = lot;
            Die = die;
            ExclusionVersion = exclusionVersion;
            EligibleCount = eligibleCount;
        }
        #endregion

        #region Methods
        public IEnumerable<Measurement> MapRows(int lot, int? die)
        {
            if (Lot.HasValue && Lot.Value != lot)
            {
                yield break;
            }

            foreach (var row in Enumerate(lot, die))
            {
                yield return row;
            }
        }

        private IEnumerable<Measurement> Enumerate(int? lot, int? die)
        {
            foreach (var row in _catalog.Enumerate(lot, die))
            {
                if (_excluded == null || !_excluded.Contains(row.Id))
                {
                    yield return row;
                }
            }
        }
        #endregion
    }
}
