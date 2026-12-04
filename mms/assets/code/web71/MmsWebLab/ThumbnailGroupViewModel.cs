using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using IndependentDemo.Core;
using IndependentDemo.Imaging;
using MmsWebLab;

namespace IndependentDemo.Desktop
{
    public sealed class ThumbnailGroupViewModel : AnalysisPanelViewModel
    {
#region Fields
        private readonly Dictionary<int, ThumbnailViewModel> _all = new Dictionary<int, ThumbnailViewModel>();
        private readonly List<ThumbnailViewModel> _ordered = new List<ThumbnailViewModel>();
        private readonly ObservableCollection<ThumbnailViewModel> _visible = new ObservableCollection<ThumbnailViewModel>();
#endregion
#region Properties
        public ReadOnlyObservableCollection<ThumbnailViewModel> Thumbnails { get; }

        public int VisibleCount { get; private set; }

        private bool _isListen;
        public bool IsListen { get => _isListen; private set => SetPropertyChanged(ref _isListen, value); }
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
                _ordered.Add(group);
                Subscriptions.Add(group);
            }
        }

        public IEnumerable<int> GetScope(int jobId)
        {
            return _all.TryGetValue(jobId, out var group) ? group.MeasureDataInfos.Select(item => item.Data.Id) : Array.Empty<int>();
        }

        public MeasureDataInfo[] GetDisplayedRows(int jobId)
        {
            return _all.TryGetValue(jobId, out var group) ? group.MeasureDataInfos : Array.Empty<MeasureDataInfo>();
        }

        // Job 모델과 순서는 초기화 시 확정한다. 외부 선택은 각 그룹의 표시 집합만 변경한다.
        public void ApplyProjection(Func<MeasureDataInfo, bool> include)
        {
            IsListen = true;
            try
            {
                int count = 0;
                int index = 0;
                foreach (var group in _ordered)
                {
                    group.ApplyProjection(include);
                    count += group.Count;
                    if (group.Count == 0)
                    {
                        if (index < _visible.Count && ReferenceEquals(_visible[index], group))
                        {
                            _visible.RemoveAt(index);
                        }

                        continue;
                    }

                    if (index >= _visible.Count || !ReferenceEquals(_visible[index], group))
                    {
                        _visible.Insert(index, group);
                    }

                    index++;
                }

                VisibleCount = count;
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
            _ordered.Clear();
            VisibleCount = 0;
            ProjectionRequested = null;
            OriginalRequested = null;
            ClearRequested = null;
        }
#endregion
    }
}
