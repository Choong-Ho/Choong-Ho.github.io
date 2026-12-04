using System;
using System.Collections.Generic;
using System.Linq;

namespace IndependentDemo.Core
{
    // Report마다 선택 범위를 분리하고, 표시 목록이 달라져도 데이터 식별자는 유지한다.
    public sealed class AnalysisState
    {
        private readonly Measurement[] _all;
        private readonly HashSet<int> _selected = new HashSet<int>();
        private readonly HashSet<int> _excluded = new HashSet<int>();
        private Measurement[] _eligible;
        private HashSet<int> _eligibleIds;
        private Measurement[] _visible;
        private Measurement[] _valid;
        private HashSet<int> _projection;

        public IEnumerable<Measurement> All => _all;

        private int? _lot, _die;

        public AnalysisState(int count, int seed = 0)
        {
            if (count < 1 || count > 100000)
            {
                throw new ArgumentOutOfRangeException(nameof(count));
            }

            _all = Enumerable.Range(0, count).Select(i => new Measurement(i, seed)).ToArray();
            RebuildFilter();
        }

        public int? Lot => _lot;

        public int? Die => _die;

        public event Action Changed;

        public int Count => _all.Length;

        public int SelectionCount => _selected.Count;

        public bool AllEligibleSelected => _valid != null && _valid.Length > 0 && _selected.Count >= _valid.Length && _valid.All(row => _selected.Contains(row.Id));

        public IEnumerable<int> SelectedIds => _selected;

        public int ExclusionCount => _excluded.Count;

        public int ExclusionVersion { get; private set; }

        public bool IsSelected(int id) => _selected.Contains(id);

        public bool IsExcluded(int id) => _excluded.Contains(id);

        public IEnumerable<Measurement> Eligible => _eligible;

        public IEnumerable<Measurement> Visible => _visible;

        // 상세 계측 목록은 Report가 살아 있는 동안 전체 원본 컬렉션을 유지한다.
        public Measurement[] DetailRows => _all;

        private void RebuildFilter()
        {
            _eligible = !_lot.HasValue && !_die.HasValue ? _all : _all.Where(x => (!_lot.HasValue || x.Lot == _lot) && (!_die.HasValue || x.Die == _die)).ToArray();
            _eligibleIds = new HashSet<int>(_eligible.Select(x => x.Id));
            _valid = null;
            RebuildVisible();
        }

        private void RebuildVisible()
        {
            // 상태 변경당 표시 목록을 한 번만 계산하여 여러 화면에서 재사용한다.
            var valid = _valid ?? (_valid = _excluded.Count == 0 ? _eligible : _eligible.Where(x => !_excluded.Contains(x.Id)).ToArray());
            if (_projection == null || _projection.Count == 0)
            {
                _visible = valid;
                return;
            }

            var selected = valid.Where(x => _projection.Contains(x.Id)).ToArray();
            _visible = selected.Length == 0 ? valid : selected;
        }

        private void PublishChange()
        {
            RebuildVisible();
            Changed?.Invoke();
        }

        // 선택 범위는 발행 모듈의 데이터 집합을 기준으로 하며 썸네일 표시 목록에 종속되지 않는다.
        public void Select(IEnumerable<int> ids, bool toggle, bool rebuildProjection = true, IEnumerable<int> scope = null)
        {
            var allowed = scope == null ? _eligibleIds : new HashSet<int>(scope);
            var valid = ids.Where(x => allowed.Contains(x) && !_excluded.Contains(x)).Distinct().ToArray();
            if (!toggle)
            {
                _selected.ExceptWith(allowed);
            }

            foreach (int id in valid)
            {
                if (toggle && _selected.Contains(id))
                {
                    _selected.Remove(id);
                }
                else
                {
                    _selected.Add(id);
                }
            }

            if (rebuildProjection)
            {
                _projection = new HashSet<int>(_selected);
            }

            PublishChange();
        }

        public void SelectAll()
        {
            _selected.UnionWith(Eligible.Where(x => !_excluded.Contains(x.Id)).Select(x => x.Id));
            PublishChange();
        }

        public void Clear()
        {
            _selected.Clear();
            _projection = null;
            PublishChange();
        }

        public void ExcludeSelected()
        {
            _excluded.UnionWith(_selected);
            ExclusionVersion++;
            _valid = null;
            _selected.Clear();
            _projection = null;
            PublishChange();
        }

        public void Restore()
        {
            _excluded.Clear();
            ExclusionVersion++;
            _valid = null;
            PublishChange();
        }

        public void Filter(int? lot, int? die)
        {
            if (_lot == lot && _die == die)
            {
                return;
            }

            _lot = lot;
            _die = die;
            _projection = null;
            RebuildFilter();
            Changed?.Invoke();
        }
    }
}
