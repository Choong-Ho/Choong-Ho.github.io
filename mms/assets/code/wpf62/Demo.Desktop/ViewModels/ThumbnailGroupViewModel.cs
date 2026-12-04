using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using IndependentDemo.Core;
using IndependentDemo.Imaging;

namespace IndependentDemo.Desktop
{
    public sealed class ThumbnailGroupViewModel : AnalysisPanelViewModel
    {
        #region Fields
        private readonly Dictionary<int, ThumbnailViewModel> _all = new Dictionary<int, ThumbnailViewModel>();
        private readonly ObservableCollection<ThumbnailViewModel> _visible = new ObservableCollection<ThumbnailViewModel>();
        #endregion

        #region Properties
        public ReadOnlyObservableCollection<ThumbnailViewModel> Thumbnails { get; }

        private bool _isListen;
        public bool IsListen
        {
            get => _isListen;
            private set => SetPropertyChanged(ref _isListen, value);
        }
        #endregion

        #region Events
        public event Action<AnalysisChanged> ProjectionRequested;
        public event Action<Measurement> OriginalRequested;
        public event Action ClearRequested;
        #endregion

        #region Constructors
        public ThumbnailGroupViewModel(string parent) : base(parent, typeof(ThumbnailPanelView), "Thumbnail", false)
        {
            Thumbnails = new ReadOnlyObservableCollection<ThumbnailViewModel>(_visible);
        }
        #endregion

        #region Methods
        public void InitializeGroups(IEnumerable<MeasureDataInfo> all)
        {
            if (_all.Count != 0)
            {
                throw new InvalidOperationException("Groups already initialized.");
            }

            foreach (var rows in all.GroupBy(item => item.JobID).OrderBy(group => group.Key))
            {
                var group = new ThumbnailViewModel(CurrentGUID, rows);
                group.SelectionRequested += OnGroupSelection;
                group.OriginalRequested += OnOriginalRequested;
                group.ClearRequested += OnClearRequested;
                _all.Add(group.JobID, group);
                Subscriptions.Add(group);
            }
        }

        public IEnumerable<int> GetScope(int jobId)
        {
            return _all.TryGetValue(jobId, out var group)
                ? group.MeasureDataInfos.Select(item => item.Data.Id)
                : Array.Empty<int>();
        }

        // 표시 집합 변경은 원래 그룹 객체를 제거하지 않는다. 선택 이벤트는 사용자 입력에서만 발행한다.
        public void ApplyProjection(IEnumerable<MeasureDataInfo> rows)
        {
            var projection = rows.GroupBy(item => item.JobID).ToDictionary(group => group.Key, group => group.ToArray());
            IsListen = true;
            try
            {
                foreach (var group in _all.Values)
                {
                    group.SetMeasures(projection.TryGetValue(group.JobID, out var items) ? items : Array.Empty<MeasureDataInfo>());
                }

                for (int i = _visible.Count - 1; i >= 0; i--)
                {
                    if (!projection.ContainsKey(_visible[i].JobID))
                    {
                        _visible.RemoveAt(i);
                    }
                }

                int index = 0;
                foreach (var jobId in projection.Keys.OrderBy(id => id))
                {
                    var group = _all[jobId];
                    if (index >= _visible.Count || !ReferenceEquals(_visible[index], group))
                    {
                        _visible.Insert(index, group);
                    }
                    index++;
                }
            }
            finally
            {
                IsListen = false;
            }
        }

        private void OnGroupSelection(ThumbnailViewModel group, int[] ids, bool toggle)
        {
            if (!IsListen)
            {
                SelectGroup(group.JobID, ids, toggle);
            }
        }

        private void OnOriginalRequested(Measurement row) => OriginalRequested?.Invoke(row);

        private void OnClearRequested() => ClearRequested?.Invoke();

        protected override void OnReceived(AnalysisChanged message)
        {
            ProjectionRequested?.Invoke(message);
        }

        protected override void DisposeManagedObjects()
        {
            foreach (var group in _all.Values)
            {
                group.SelectionRequested -= OnGroupSelection;
                group.OriginalRequested -= OnOriginalRequested;
                group.ClearRequested -= OnClearRequested;
            }
            _visible.Clear();
            _all.Clear();
            ProjectionRequested = null;
            OriginalRequested = null;
            ClearRequested = null;
        }
        #endregion
    }
}
