using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace IndependentDemo.Core
{
    // 데이터 및 선택 상태의 단일 소유자. 화면 모델과 이미지 리소스를 생성하지 않는다.
    public sealed class AnalysisState
    {
        #region Fields
        private readonly MeasurementCatalog _catalog;
        private readonly MeasurementIdSet _selected;
        private readonly MeasurementIdSet _excluded;
        private readonly int[] _selectedByDie = new int[40];
        private readonly int[] _excludedByDie = new int[40];
        private MeasurementIdSet _exclusionSnapshot;
        private int _snapshotVersion = -1;
        private int _eligibleCount;
        private int _eligibleSelectedCount;
        private bool _executingChange;
        private bool _publishingChange;
        private Queue<Action> _deferredChanges;
        #endregion

        #region Properties
        public IEnumerable<Measurement> All => _catalog.Rows;

        public Measurement[] DetailRows => _catalog.Rows;

        public int Count => _catalog.Rows.Length;

        public IEnumerable<Measurement[]> JobRows => _catalog.JobRows;

        public int? Lot
        {
            get;
            private set;
        }

        public int? Die
        {
            get;
            private set;
        }

        public int SelectionCount => _selected.Count;

        public bool AllEligibleSelected => _eligibleCount != 0 && _eligibleSelectedCount == _eligibleCount;

        public IReadOnlySet<int> SelectedIds => _selected;

        public int ExclusionCount => _excluded.Count;

        public int SelectionStorageBytes => _selected.StorageBytes + _excluded.StorageBytes;

        public int ExclusionVersion
        {
            get;
            private set;
        }

        public IEnumerable<Measurement> Eligible => _catalog.Enumerate(Lot, Die);
        #endregion

        #region Events
        public event Action<SelectionDelta> Changed;
        #endregion

        #region Constructors
        public AnalysisState(int count, int seed = 0) : this(new MeasurementCatalog(ValidateCount(count), seed))
        {
        }

        private AnalysisState(MeasurementCatalog catalog)
        {
            _catalog = catalog;
            _selected = new MeasurementIdSet(catalog.Rows.Length);
            _excluded = new MeasurementIdSet(catalog.Rows.Length);
            _eligibleCount = catalog.Rows.Length;
        }
        #endregion

        #region Methods
        public static async Task<AnalysisState> CreateAsync(int count, int seed, CancellationToken token)
        {
            var catalog = await MeasurementCatalog.CreateAsync(ValidateCount(count), seed, token);
            return new AnalysisState(catalog);
        }

        private static int ValidateCount(int count)
        {
            if (count < 1 || count > 100000)
            {
                throw new ArgumentOutOfRangeException(nameof(count));
            }
            return count;
        }

        public bool IsSelected(int id) => _selected.Contains(id);

        public bool IsExcluded(int id) => _excluded.Contains(id);

        public bool MatchesFilter(Measurement row) => (!Lot.HasValue || row.Lot == Lot.Value)
            && (!Die.HasValue || row.Die == Die.Value);

        public IEnumerable<Measurement> MapRows(int lot, int? die)
        {
            if (Lot.HasValue && Lot.Value != lot)
            {
                yield break;
            }

            foreach (var row in _catalog.Enumerate(lot, die))
            {
                if (!_excluded.Contains(row.Id))
                {
                    yield return row;
                }
            }
        }

        public AnalysisScopeSnapshot CaptureScope()
        {
            if (_snapshotVersion != ExclusionVersion)
            {
                // 이전 분석 요청이 참조하는 제외 상태는 이후 복원/제외와 독립적이다.
                _exclusionSnapshot = _excluded.Count == 0 ? null : _excluded.Snapshot();
                _snapshotVersion = ExclusionVersion;
            }

            return new AnalysisScopeSnapshot(_catalog, _exclusionSnapshot, Lot, Die, ExclusionVersion, _eligibleCount);
        }

        public bool InFilter(int id) => id >= 0 && id < Count && MatchesFilter(DetailRows[id]);

        private bool CanSelect(int id, Predicate<int> scope) => id >= 0 && id < Count
            && !_excluded.Contains(id) && scope(id);

        // 단일 토글은 선택 범위 전체를 복제하지 않는다. 교체는 기존 선택 중 해당 범위만 제거한다.
        public void Select(IReadOnlyList<int> ids, bool toggle, Predicate<int> scope = null) => ExecuteChange(() => SelectCore(ids, toggle, scope));

        private void SelectCore(IReadOnlyList<int> ids, bool toggle, Predicate<int> scope = null)
        {
            scope ??= InFilter;
            var delta = new SelectionDelta(Count);
            if (ids.Count == 1)
            {
                int id = ids[0];
                bool valid = CanSelect(id, scope);
                if (!toggle)
                {
                    RemoveInScope(scope, old => valid && old == id, delta);
                }

                if (valid)
                {
                    Change(id, toggle, delta);
                }
            }
            else
            {
                // 중복 ID가 섞인 범위 입력은 한 번만 반영한다.
                // 작은 불규칙 입력은 HashSet, 큰 입력은 카탈로그의 고정 ID 범위로 중복을 제거한다.
                var dense = ids.Count >= Math.Max(64, Count / 128) ? new MeasurementIdSet(Count) : null;
                var sparse = dense == null ? new HashSet<int>() : null;
                foreach (int id in ids)
                {
                    if (CanSelect(id, scope))
                    {
                        if (dense != null)
                        {
                            dense.Add(id);
                        }
                        else
                        {
                            sparse.Add(id);
                        }
                    }
                }
                IReadOnlySet<int> incoming = dense != null ? dense : sparse;

                if (!toggle)
                {
                    RemoveInScope(scope, incoming.Contains, delta);
                }

                foreach (int id in incoming)
                {
                    Change(id, toggle, delta);
                }
            }

            NotifyChange(delta);
        }

        // 상세 목록의 정렬 순서에서 연속 범위를 선택한다. 고유 ID 배열과 중복 제거 집합을 만들지 않는다.
        public void SelectOrderedRange(MeasurementOrder order, int first, int last, bool toggle) => ExecuteChange(() => SelectOrderedRangeCore(order, first, last, toggle));

        private void SelectOrderedRangeCore(MeasurementOrder order, int first, int last, bool toggle)
        {
            if (order == null || !order.IsFor(_catalog.Rows) || first < 0 || last < first || last >= Count)
            {
                throw new ArgumentException("Invalid detail selection range.");
            }

            var delta = new SelectionDelta(Count);
            if (!toggle)
            {
                RemoveInScope(_ => true, id =>
                {
                    int index = order.IndexOf(_catalog.Rows[id]);
                    return index >= first && index <= last;
                }, delta);
            }

            for (int index = first; index <= last; index++)
            {
                int id = order[index].Id;
                if (!_excluded.Contains(id))
                {
                    Change(id, toggle, delta);
                }
            }

            NotifyChange(delta);
        }

        private void RemoveInScope(Predicate<int> scope, Predicate<int> keep, SelectionDelta delta)
        {
            foreach (int id in _selected)
            {
                if (scope(id) && !keep(id))
                {
                    delta.Remove(id);
                }
            }

            // 열거가 끝난 뒤 제거한다. 기존 선택 집합의 복제는 필요하지 않다.
            foreach (int id in delta.Removed)
            {
                _selected.Remove(id);
                _selectedByDie[DieIndex(id)]--;
                if (InFilter(id))
                {
                    _eligibleSelectedCount--;
                }
            }
        }

        private void Change(int id, bool toggle, SelectionDelta delta)
        {
            if (toggle && _selected.Remove(id))
            {
                delta.Remove(id);
                _selectedByDie[DieIndex(id)]--;
                if (InFilter(id))
                {
                    _eligibleSelectedCount--;
                }
            }
            else if (_selected.Add(id))
            {
                delta.Add(id);
                _selectedByDie[DieIndex(id)]++;
                if (InFilter(id))
                {
                    _eligibleSelectedCount++;
                }
            }
        }

        public void SelectAll(bool entireReport = false) => ExecuteChange(() => SelectAllCore(entireReport));

        private void SelectAllCore(bool entireReport = false)
        {
            var delta = new SelectionDelta(Count);
            if (entireReport && SelectionCount == Count - ExclusionCount)
            {
                NotifyChange(delta);
                return;
            }

            foreach (var row in (entireReport ? All : Eligible))
            {
                if (!_excluded.Contains(row.Id))
                {
                    Change(row.Id, false, delta);
                }
            }

            if (entireReport)
            {
                // 상세 목록의 명시적 전체 선택은 변화가 없어도 기존 투영 계약을 유지한다.
                NotifyChange(delta);
            }
            else
            {
                Publish(delta);
            }
        }

        private void ClearSelection(SelectionDelta delta)
        {
            delta.ClearedAllSelection = _selected.Count != 0;
            foreach (int id in _selected)
            {
                delta.Remove(id);
            }

            _selected.Clear();
            Array.Clear(_selectedByDie, 0, _selectedByDie.Length);
            _eligibleSelectedCount = 0;
        }

        public void Clear() => ExecuteChange(() => ClearCore());

        private void ClearCore()
        {
            var delta = new SelectionDelta(Count);
            ClearSelection(delta);
            // 빈 선택에서도 기존 투영의 복원은 필요할 수 있다.
            NotifyChange(delta);
        }

        public void ExcludeSelected() => ExecuteChange(() => ExcludeSelectedCore());

        private void ExcludeSelectedCore()
        {
            if (_selected.Count == 0)
            {
                return;
            }

            foreach (int id in _selected)
            {
                if (_excluded.Add(id))
                {
                    _excludedByDie[DieIndex(id)]++;
                }
            }
            ExclusionVersion++;
            var delta = new SelectionDelta(Count) { ExclusionsChanged = true };
            ClearSelection(delta);
            CountEligible();
            Publish(delta);
        }

        public void Restore() => ExecuteChange(() => RestoreCore());

        private void RestoreCore()
        {
            if (_excluded.Count == 0)
            {
                return;
            }

            _excluded.Clear();
            Array.Clear(_excludedByDie, 0, _excludedByDie.Length);
            ExclusionVersion++;
            CountEligible();
            Publish(new SelectionDelta(Count) { ExclusionsChanged = true });
        }

        public void Filter(int? lot, int? die) => ExecuteChange(() => FilterCore(lot, die));

        private void FilterCore(int? lot, int? die)
        {
            if ((lot.HasValue && (lot.Value < 0 || lot.Value > 1))
                || (die.HasValue && (die.Value < 0 || die.Value >= 20)))
            {
                throw new ArgumentOutOfRangeException(nameof(lot), "Invalid Lot or Die scope.");
            }

            if (Lot == lot && Die == die)
            {
                return;
            }

            Lot = lot;
            Die = die;
            CountEligible();
            Publish(new SelectionDelta(Count) { FilterChanged = true });
        }

        private int DieIndex(int id)
        {
            var row = _catalog.Rows[id];
            return row.Lot * 20 + row.Die;
        }

        // 범위가 변경되더라도 모든 계측 데이터를 다시 열거하지 않는다.
        private void CountEligible()
        {
            int firstLot = Lot ?? 0;
            int lastLot = Lot ?? 1;
            int firstDie = Die ?? 0;
            int lastDie = Die ?? 19;
            _eligibleCount = 0;
            _eligibleSelectedCount = 0;
            for (int lot = firstLot; lot <= lastLot; lot++)
            {
                for (int die = firstDie; die <= lastDie; die++)
                {
                    int index = lot * 20 + die;
                    _eligibleCount += _catalog.CountDie(index) - _excludedByDie[index];
                    _eligibleSelectedCount += _selectedByDie[index];
                }
            }
        }

        public byte[] CaptureExportFlags()
        {
            var flags = new byte[Count];
            foreach (int id in _selected)
            {
                flags[id] |= 1;
            }

            foreach (int id in _excluded)
            {
                flags[id] |= 2;
            }

            return flags;
        }

        // UI context only. A nested request received during publication must
        // not mutate the authoritative state before the preceding delta has
        // reached all observers. The outer sender scope unwinds before drain.
        public void ExecuteChange(Action change)
        {
            if (change == null)
            {
                throw new ArgumentNullException(nameof(change));
            }

            if (_publishingChange)
            {
                (_deferredChanges ??= new Queue<Action>()).Enqueue(change);
                return;
            }

            if (_executingChange)
            {
                change();
                return;
            }

            _executingChange = true;
            List<Exception> errors = null;
            try
            {
                do
                {
                    try
                    {
                        change();
                    }
                    catch (Exception error)
                    {
                        (errors ??= new List<Exception>()).Add(error);
                    }

                    if (_deferredChanges == null || _deferredChanges.Count == 0)
                    {
                        break;
                    }

                    change = _deferredChanges.Dequeue();
                } while (true);
            }
            finally
            {
                _executingChange = false;
                _deferredChanges = null;
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        // 직접 표시 정책을 변경할 때에도 통지 도중 들어온 상태 변경은
        // 현재 표시 집합을 완성한 뒤 동일한 FIFO 트랜잭션에서 처리한다.
        public void ExecutePresentation(Action presentation)
        {
            ExecuteChange(() =>
            {
                _publishingChange = true;
                try
                {
                    presentation();
                }
                finally
                {
                    _publishingChange = false;
                }
            });
        }

        private void NotifyChange(SelectionDelta delta)
        {
            _publishingChange = true;
            List<Exception> errors = null;
            try
            {
                foreach (var observer in Delegate.EnumerateInvocationList(Changed))
                {
                    try
                    {
                        observer(delta);
                    }
                    catch (Exception error)
                    {
                        (errors ??= new List<Exception>()).Add(error);
                    }
                }
            }
            finally
            {
                _publishingChange = false;
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        private void Publish(SelectionDelta delta)
        {
            if (delta.HasSelectionChanges || delta.FilterChanged || delta.ExclusionsChanged)
            {
                NotifyChange(delta);
            }
        }
        #endregion
    }
}
