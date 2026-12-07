using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using IndependentDemo.Core;
using IndependentDemo.Imaging;
using MmsWebLab;
using System.Reactive.Disposables;

namespace IndependentDemo.Desktop
{
    public sealed class ThumbnailGroupViewModel : AnalysisPanelViewModel
    {
        #region Fields
        private readonly AnalysisState _state;
        private readonly ThumbnailProjectionState _projection = new ThumbnailProjectionState();
        private readonly IOriginalImageService _originalImages;
        private readonly Dictionary<int, ThumbnailViewModel> _all = new Dictionary<int, ThumbnailViewModel>();
        private readonly List<ThumbnailViewModel> _ordered = new List<ThumbnailViewModel>();
        private readonly ObservableCollection<ThumbnailViewModel> _visible = new ObservableCollection<ThumbnailViewModel>();
        #endregion

        #region Properties
        public ReadOnlyObservableCollection<ThumbnailViewModel> Thumbnails
        {
            get;
        }

        // 선택 투영에서 숨겨진 Job도 소유권 검사에는 포함한다.
        internal IReadOnlyList<ThumbnailViewModel> OwnedGroups => _ordered;

        public int VisibleCount
        {
            get;
            private set;
        }

        private bool _showSelectedOnly = true;
        public bool ShowSelectedOnly
        {
            get => _showSelectedOnly;
            set
            {
                _state.ExecutePresentation(() => ChangeShowSelectedOnly(value));
            }
        }

        private bool _isListen;
        public bool IsListen
        {
            get => _isListen;
            private set => SetPropertyChanged(ref _isListen, value);
        }
        #endregion

        #region Events
        public event Action ProjectionChanged;

        public event Action ClearRequested;
        #endregion

        #region Constructors
        public ThumbnailGroupViewModel(string parent, AnalysisState state, IOriginalImageService originalImages, ReportMessageBus bus)
            : base(parent, typeof(ThumbnailPanelView), "Thumbnail", bus)
        {
            _state = state ?? throw new ArgumentNullException(nameof(state));
            _originalImages = originalImages;
            Thumbnails = new ReadOnlyObservableCollection<ThumbnailViewModel>(_visible);
            Subscriptions.Add(bus.Subscribe<OriginalImageRequest>(message =>
            {
                if (!IsDisposed && message.ParentGUID == ParentGUID)
                {
                    OnOriginalImageRequested(message);
                }
            }));
        }
        #endregion

        #region Methods
        public void InitializeGroups(MeasureDataProvider provider)
        {
            if (IsDisposed)
            {
                throw new ObjectDisposedException(nameof(ThumbnailGroupViewModel));
            }

            if (_all.Count != 0)
            {
                throw new InvalidOperationException("Groups already initialized.");
            }

            foreach (var rows in _state.JobRows)
            {
                if (rows.Length == 0)
                {
                    continue;
                }
                var group = new ThumbnailViewModel(CurrentGUID, rows, provider, OpenOriginal);
                group.SelectionRequested += OnGroupSelection;
                group.ClearRequested += OnClearRequested;
                // 등록을 완료하기 전에 컬렉션 통지에서 폐기될 수 있다.
                // 그룹 소유권을 먼저 확정하고, 폐기 이후에는 다음 그룹을 만들지 않는다.
                Subscriptions.Add(Disposable.Create(() =>
                {
                    group.SelectionRequested -= OnGroupSelection;
                    group.ClearRequested -= OnClearRequested;
                    group.Dispose();
                }));
                _all.Add(group.JobID, group);
                _ordered.Add(group);
                VisibleCount += group.Count;
                _visible.Add(group);
                if (IsDisposed)
                {
                    return;
                }
            }
        }

        public Predicate<int> GetScope(int jobId)
        {
            return _all.TryGetValue(jobId, out var group) ? group.ContainsId : _ => false;
        }

        private void ChangeShowSelectedOnly(bool value)
        {
            if (IsDisposed || _showSelectedOnly == value)
            {
                return;
            }

            _showSelectedOnly = value;
            _projection.Invalidate();
            ResourceCleanup.RunAll(
                () => UpdateProjection(_projection.LastExternalSelection, _state.SelectionCount, new SelectionDelta()),
                () => OnPropertyChanged(nameof(ShowSelectedOnly)));
        }

        // Job 모델과 순서는 초기화 시 확정한다. 외부 선택은 각 그룹의 표시 집합만 변경한다.
        private void ApplyProjection(Func<Measurement, bool> include, IReadOnlySet<int> changedJobs, bool restoreDefault)
        {
            List<Exception> errors = null;
            try
            {
                try { IsListen = true; }
                catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }

                for (int i = 0; i < _ordered.Count && !IsDisposed; i++)
                {
                    var group = _ordered[i];
                    if (changedJobs != null && !changedJobs.Contains(group.JobID))
                    {
                        continue;
                    }

                    try
                    {
                        if (restoreDefault)
                        {
                            group.RestoreDefault();
                        }
                        else
                        {
                            group.ApplyProjection(include);
                        }
                    }
                    catch (Exception error)
                    {
                        (errors ??= new List<Exception>()).Add(error);
                    }
                }

                // 모델 갱신과 표시 컬렉션 정합을 구분한다. 이벤트에서 오류가
                // 발생하더라도 이미 수행된 Insert/Remove를 다시 수행하지 않는다.
                int index = 0;
                bool membershipFailed = false;
                for (int i = 0; i < _ordered.Count && !IsDisposed; i++)
                {
                    var group = _ordered[i];
                    if (group.Count == 0)
                    {
                        if (index < _visible.Count && ReferenceEquals(_visible[index], group))
                        {
                            try { _visible.RemoveAt(index); }
                            catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
                        }
                        continue;
                    }

                    if (index >= _visible.Count || !ReferenceEquals(_visible[index], group))
                    {
                        try { _visible.Insert(index, group); }
                        catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
                    }

                    if (index >= _visible.Count || !ReferenceEquals(_visible[index], group))
                    {
                        // 실제 mutation이 실패한 경우 추가 편집으로 순서를 깨지 않는다.
                        membershipFailed = true;
                        (errors ??= new List<Exception>()).Add(new InvalidOperationException("Thumbnail collection update did not complete."));
                        break;
                    }

                    index++;
                }

                if (!IsDisposed)
                {
                    VisibleCount = _ordered.Sum(group => group.Count);
                    while (!membershipFailed && _visible.Count > index)
                    {
                        int before = _visible.Count;
                        try { _visible.RemoveAt(before - 1); }
                        catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
                        if (_visible.Count == before || IsDisposed)
                        {
                            break;
                        }
                    }
                }
            }
            finally
            {
                try { IsListen = false; }
                catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        private void OnGroupSelection(ThumbnailViewModel group, int[] ids, bool toggle)
        {
            if (!IsListen)
            {
                SelectGroup(group.JobID, ids, toggle);
            }
        }

        private void OpenOriginal(ThumbnailViewModel group, MeasureDataInfo selected)
        {
            ShowOriginal(group.DisplayedRows, selected.Data.Id);
        }

        private void OnOriginalImageRequested(OriginalImageRequest request)
        {
            if (_all.TryGetValue(request.JobId, out var group))
            {
                // 맵에서 직접 조회할 때에는 현재 선택 투영이 아닌 원래 Job을 탐색한다.
                ShowOriginal(group.DefaultRows, request.MeasurementId);
            }
        }

        private void ShowOriginal(IReadOnlyList<Measurement> rows, int selectedId)
        {
            if (IsDisposed)
            {
                return;
            }

            var images = new List<Measurement>();
            int index = -1;
            foreach (var row in rows)
            {
                if (row.NoImageInfo)
                {
                    continue;
                }

                if (row.Id == selectedId)
                {
                    index = images.Count;
                }

                images.Add(row);
            }

            if (index >= 0)
            {
                _originalImages.Show(ParentGUID, images, index);
            }
        }

        private void OnClearRequested() => ClearRequested?.Invoke();

        public void InvalidateProjection() => _projection.Invalidate();

        protected override void OnReceived(AnalysisChanged message) =>
            UpdateProjection(message.IsSelection, message.SelectionCount, message.Delta);

        private void UpdateProjection(bool externalSelection, int selectionCount, SelectionDelta delta)
        {
            if (IsDisposed)
            {
                return;
            }

            // 썸네일 그룹이 투영 정책과 적용 결과를 소유한다.
            var plan = _projection.Prepare(_state, ShowSelectedOnly, externalSelection, selectionCount, delta);
            if (plan == null)
            {
                return;
            }

            ResourceCleanup.RunAll(
                () =>
                {
                    ApplyProjection(row => plan.Includes(_state, row), plan.ChangedJobs, plan.RestoreDefault);
                    if (!IsDisposed)
                    {
                        _projection.Commit(plan);
                    }
                },
                () => ResourceCleanup.RunNotifications(ProjectionChanged));
        }

        protected override void DisposeManagedObjects()
        {
            _all.Clear();
            _ordered.Clear();
            VisibleCount = 0;
            ProjectionChanged = null;
            ClearRequested = null;
            _visible.Clear();
        }
        #endregion
    }
}
