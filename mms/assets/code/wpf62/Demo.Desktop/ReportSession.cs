using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Reactive.Disposables;
using System.Reactive.Linq;
using System.Threading.Tasks;
using System.Threading;
using System.Windows.Input;
using System.Windows.Media.Imaging;
using System.Windows;
using IndependentDemo.Core;
using IndependentDemo.Foundation;
using IndependentDemo.Imaging;
using IndependentDemo.Visualization;
using ReactiveUI;

namespace IndependentDemo.Desktop
{
    public sealed class ReportSession : TabItemContentViewModel
    {
        #region Fields
        private readonly DisposableCollection<IAnalysisModule> _modules = new DisposableCollection<IAnalysisModule>();
        private readonly HttpClient _http;
        private readonly TabLifetime _lifetime;
        private readonly Action _verifyAccess;
        private bool _closing;
        private Window _original;
        private string _selectionSender;
        private readonly ThumbnailImageStore _thumbnailStore;
        private readonly Dictionary<int, MeasureDataInfo> _thumbnailItems;
        private long _cacheGeneration;
        private readonly SemaphoreSlim _requests = new SemaphoreSlim(4, 4);
        private readonly ViewCache<string, BitmapSource> _images = new ViewCache<string, BitmapSource>(48);

        private readonly HashSet<int> _previousSelection = new HashSet<int>();
        #endregion

        #region Properties
        public MeasureWaferMapViewModel MapModule { get; }

        public MeasureDieMapViewModel DieModule { get; }

        public GroupingLineChartViewModel ChartModule { get; }

        public ThumbnailGroupViewModel ThumbnailModule { get; }

        public DetailedMeasureViewModel DetailModule { get; }

        // 상세 목록의 전체 데이터와 썸네일 표시 목록은 서로 다른 표시 규약을 갖는다.
        public Measurement[] DetailSnapshot => State.DetailRows;

        public Measurement[] VisibleSnapshot { get; private set; }

        public MeasureDataInfo[] ThumbnailSnapshot { get; private set; }

        public long ThumbnailRequests => _thumbnailStore.Requests;

        public long ThumbnailBytes => _thumbnailStore.Bytes;

        public long ThumbnailHits => _thumbnailStore.Hits;

        public int ThumbnailCacheCount => _thumbnailStore.Count;

        public long Revision { get; private set; }

        public AnalysisState State { get; }

        public long Requests { get; private set; }

        public long Bytes { get; private set; }

        public int Hits { get; private set; }

        public int CacheCount => _images.Count;

        public string[] Lots { get; } = new[] { "All", "Lot 1", "Lot 2" };

        public string[] Dies { get; } = new[] { "All" }
            .Concat(Enumerable.Range(0, 20).Select(index => $"Die {index}")).ToArray();

        public int LotIndex
        {
            get => State.Lot.HasValue ? State.Lot.Value + 1 : 0;
            set
            {
                if (value >= 0 && value < Lots.Length && value != LotIndex)
                {
                    State.Filter(value == 0 ? (int?)null : value - 1, State.Die);
                    OnPropertyChanged(nameof(LotIndex));
                }
            }
        }

        public int DieIndex
        {
            get => State.Die.HasValue ? State.Die.Value + 1 : 0;
            set
            {
                if (value >= 0 && value < Dies.Length && value != DieIndex)
                {
                    State.Filter(State.Lot, value == 0 ? (int?)null : value - 1);
                    OnPropertyChanged(nameof(DieIndex));
                }
            }
        }

        private bool _moveMode;
        public bool MoveMode
        {
            get => _moveMode;
            set => SetPropertyChanged(ref _moveMode, value);
        }

        private bool _showDefects = true;
        public bool ShowDefects
        {
            get => _showDefects;
            set => SetPropertyChanged(ref _showDefects, value);
        }

        private int _viewportRevision;
        public int ViewportRevision
        {
            get => _viewportRevision;
            private set => SetPropertyChanged(ref _viewportRevision, value);
        }

        private string _operationError;
        public string OperationError
        {
            get => _operationError;
            private set => SetPropertyChanged(ref _operationError, value);
        }
        #endregion

        #region Commands
        private ICommand _excludeCommand;
        public ICommand ExcludeCommand
            => _excludeCommand ?? (_excludeCommand = CreateCommand(ConfirmExclude, onError: OnOperationFailed));

        private ICommand _restoreCommand;
        public ICommand RestoreCommand
            => _restoreCommand ?? (_restoreCommand = CreateCommand(State.Restore, onError: OnOperationFailed));

        private ICommand _editOptionsCommand;
        public ICommand EditOptionsCommand
            => _editOptionsCommand ?? (_editOptionsCommand = CreateCommand(EditOptions, onError: OnOperationFailed));

        private ICommand _resetMapsCommand;
        public ICommand ResetMapsCommand
            => _resetMapsCommand ?? (_resetMapsCommand = CreateCommand(() => ViewportRevision++, onError: OnOperationFailed));

        private ICommand _focusDieCommand;
        public ICommand FocusDieCommand
            => _focusDieCommand ?? (_focusDieCommand = CreateCommand<int>(die => DieIndex = die + 1, onError: OnOperationFailed));
        #endregion

        #region Constructors
        public ReportSession(string title, bool pinned, int count, HttpClient http, Action verify,
            string parentGUID, int? seed = null)
            : base(parentGUID, typeof(ReportView), title, pinned)
        {
            _verifyAccess = verify ?? throw new ArgumentNullException(nameof(verify));
            State = new AnalysisState(count, seed ?? Guid.NewGuid().GetHashCode());
            _http = http;
            VisibleSnapshot = State.Visible as Measurement[] ?? State.Visible.ToArray();
            _thumbnailStore = new ThumbnailImageStore(http);
            _thumbnailItems = State.All.ToDictionary(x => x.Id, x => new MeasureDataInfo(x, _thumbnailStore));
            _lifetime = new TabLifetime(verify);
            _lifetime.Own(_requests);
            MapModule = new MeasureWaferMapViewModel(CurrentGUID);
            DieModule = new MeasureDieMapViewModel(CurrentGUID);
            ChartModule = new GroupingLineChartViewModel(CurrentGUID);
            ThumbnailModule = new ThumbnailGroupViewModel(CurrentGUID);
            ThumbnailModule.InitializeGroups(_thumbnailItems.Values);
            SetThumbnailSnapshot(VisibleSnapshot);
            DetailModule = new DetailedMeasureViewModel(CurrentGUID, State);
            ThumbnailModule.OriginalRequested += OpenOriginal;
            ThumbnailModule.ClearRequested += State.Clear;
            Subscriptions.Add(Disposable.Create(() =>
            {
                ThumbnailModule.OriginalRequested -= OpenOriginal;
                ThumbnailModule.ClearRequested -= State.Clear;
            }));
            ThumbnailModule.ProjectionRequested += UpdateThumbnailProjection;
            Subscriptions.Add(Disposable.Create(() => ThumbnailModule.ProjectionRequested -= UpdateThumbnailProjection));
            _modules.Add(DieModule);
            _modules.Add(MapModule);
            _modules.Add(ChartModule);
            _modules.Add(ThumbnailModule);
            _modules.Add(DetailModule);
            Subscriptions.Add(_modules);
            // Report에 속한 모듈의 메시지만 수신하며 발행자별로 선택 범위를 결정한다.
            var requests = MessageBus.Current.Listen<SelectionRequest>()
                .Where(message => message.ParentGUID == CurrentGUID &&
                                  IsModule(message.CurrentGUID));

            Subscriptions.Add(requests.Subscribe(OnSelectionRequest));
            State.Changed += PublishChange;
            Subscriptions.Add(Disposable.Create(() => State.Changed -= PublishChange));
        }
        #endregion

        #region Methods
        private void OnSelectionRequest(SelectionRequest message)
        {
            _verifyAccess();
            _selectionSender = message.CurrentGUID;

            try
            {
                var scope = GetSelectionScope(message.CurrentGUID, message.JobId);
                State.Select(message.Ids, message.Toggle, false, scope);
            }
            finally
            {
                _selectionSender = null;
            }
        }

        // 썸네일과 상세 목록은 서로 다른 표시 집합을 갖는다. 발행자의 범위를
        // 명시해야 다른 Die에 속한 기존 선택을 의도치 않게 제거하지 않는다.
        private IEnumerable<int> GetSelectionScope(string sender, int? jobId)
        {
            if (sender == DetailModule.CurrentGUID)
            {
                return State.All.Select(row => row.Id);
            }

            if (sender == MapModule.CurrentGUID)
            {
                return State.All.Where(row => !State.Lot.HasValue ||
                                              row.Lot == State.Lot.Value)
                                .Select(row => row.Id);
            }

            if (sender == ThumbnailModule.CurrentGUID)
            {
                return jobId.HasValue ? ThumbnailModule.GetScope(jobId.Value) : ThumbnailSnapshot.Select(item => item.Data.Id);
            }

            return State.Eligible.Select(row => row.Id);
        }

        private bool IsModule(string id) => _modules.Any(module => module.CurrentGUID == id);
        private void UpdateThumbnailProjection(AnalysisChanged message)
        {
            var selected = message.IsSelection && message.SelectedIds.Count > 0
                ? new HashSet<int>(message.SelectedIds) : null;
            var rows = selected != null
                ? State.All.Where(x => selected.Contains(x.Id) && !State.IsExcluded(x.Id)).ToArray()
                : State.ExclusionCount == 0
                    ? State.Eligible as Measurement[] ?? State.Eligible.ToArray()
                    : State.Eligible.Where(x => !State.IsExcluded(x.Id)).ToArray();
            VisibleSnapshot = rows;
            SetThumbnailSnapshot(rows);
        }

        private void SetThumbnailSnapshot(IEnumerable<Measurement> rows)
        {
            ThumbnailSnapshot = rows.Select(row => _thumbnailItems[row.Id])
                .OrderBy(item => item.JobID)
                .ThenBy(item => item.Seq)
                .ToArray();

            ThumbnailModule.ApplyProjection(ThumbnailSnapshot);
        }

        public BitmapSource GetMapThumbnail(int id) => _thumbnailStore.Get(id);
        private void PublishChange()
        {
            foreach (var id in _previousSelection)
            {
                if (!State.IsSelected(id))
                {
                    _thumbnailItems[id].IsDataSelected = false;
                }
            }

            foreach (var id in State.SelectedIds)
            {
                if (!_previousSelection.Contains(id))
                {
                    _thumbnailItems[id].IsDataSelected = true;
                }
            }

            _previousSelection.Clear();
            _previousSelection.UnionWith(State.SelectedIds);
            Revision++;
            MessageBus.Current.SendMessage(new AnalysisChanged(CurrentGUID, _selectionSender ?? CurrentGUID,
                _previousSelection.ToArray(), _selectionSender != null));
        }

        protected override void DisposeManagedObjects()
        {
            VisibleSnapshot = Array.Empty<Measurement>();
            ThumbnailSnapshot = Array.Empty<MeasureDataInfo>();
            _thumbnailItems.Clear();
            _previousSelection.Clear();
        }

        private void OnOperationFailed(Exception error)
        {
            OperationError = error.Message;
            System.Diagnostics.Debug.WriteLine(error);
        }

        private void EditOptions()
        {
            var options = MapModule.Map.Options;
            EditMapOptions(Application.Current.MainWindow, options);
            var dieOptions = DieModule.Map.Options;
            dieOptions.Mode = options.Mode;
            dieOptions.Digits = options.Digits;
            dieOptions.Resolution = options.Resolution;
            dieOptions.SetRange(options.Minimum, options.Maximum);
        }

        private void OpenOriginal(Measurement row)
        {
            CloseOriginal();
            var window = CreateService<IOriginalImageWindowService>().Create(this, row, Application.Current.MainWindow);
            window.Closed += OnOriginalClosed;
            _original = window;
            window.Show();
        }

        private void OnOriginalClosed(object sender, EventArgs e)
        {
            if (sender is Window window)
            {
                window.Closed -= OnOriginalClosed;
                if (ReferenceEquals(window, _original))
                {
                    _original = null;
                }
            }
        }

        internal void CloseOriginal()
        {
            _original?.Close();
        }

        public void EditMapOptions(System.Windows.Window owner, OptionViewModel options)
        {
            using (var draft = new MapOptionsDialogViewModel(
                options.Mode, options.Digits, options.Minimum, options.Maximum, options.Resolution))
            {
                var result = DialogWindowService.ShowDialog(
                    owner, draft.Title, System.Windows.MessageBoxButton.OKCancel, draft);

                if (result != System.Windows.MessageBoxResult.OK || !draft.Confirmed)
                {
                    return;
                }

                options.Mode = draft.Mode;
                options.Digits = draft.Digits;
                options.Resolution = draft.Resolution;
                options.SetRange(draft.Minimum, draft.Maximum);
            }
        }

        public void ConfirmExclude()
        {
            if (State.SelectionCount == 0)
            {
                return;
            }

            var result = MsgBoxWindowService.ShowQuestion(
                $"선택한 계측값 {State.SelectionCount:N0}건을 분석에서 제외하시겠습니까?");
            if (result == System.Windows.MessageBoxResult.Yes)
            {
                State.ExcludeSelected();
            }
        }

        public async Task<BitmapSource> LoadImageAsync(int id, int size, CancellationToken viewport)
        {
            _verifyAccess();
            if (_closing) throw new ObjectDisposedException(nameof(ReportSession));
            viewport.ThrowIfCancellationRequested();
            long generation = _cacheGeneration;
            BitmapSource result = null;
            string key = size == 100 ? $"{id}:{size}" : null;
            // 캐시 적중 시 네트워크를 다시 호출하지 않는다. Freeze된 BitmapSource는 변경할 수 없다.
            if (size == 100 && _images.TryGet(key, out result))
            {
                Hits++;
                return result;
            }
            await _lifetime.Run(async lifetime =>
            {
                using (var linked = CancellationTokenSource.CreateLinkedTokenSource(lifetime, viewport))
                {
                    var token = linked.Token;
                    await _requests.WaitAsync(token);
                    try
                    {
                        if (size == 100 && _images.TryGet(key, out result))
                        {
                            Hits++;
                            return;
                        }
                        Requests++;
                        using (var response = await _http.GetAsync($"image?id={id}&size={size}",
                            HttpCompletionOption.ResponseContentRead, token))
                        {
                            // HTTP 실패 상태는 예상 가능한 조회 결과로 처리한다.
                            if (!response.IsSuccessStatusCode)
                            {
                                return;
                            }

                            var bytes = await response.Content.ReadAsByteArrayAsync();
                            Bytes += bytes.Length;
                            token.ThrowIfCancellationRequested();
                            var decoded = await Task.Run(() => Decode(bytes, size), token);
                            token.ThrowIfCancellationRequested();
                            // 동시에 완료된 중복 응답은 이미 캐시된 비트맵을 재사용할 수 있다.
                            result = size == 100 && generation == _cacheGeneration
                                ? _images.GetOrCreate(key, () => decoded) : decoded;
                        }
                    }
                    finally
                    {
                        _requests.Release();
                    }
                }
            });
            return result;
        }

        private static BitmapSource Decode(byte[] bytes, int size)
        {
            using (var stream = new MemoryStream(bytes, false))
            {
                var image = new BitmapImage();
                image.BeginInit();
                image.CacheOption = BitmapCacheOption.OnLoad;
                image.DecodePixelWidth = size;
                image.StreamSource = stream;
                image.EndInit();
                image.Freeze();
                return image;
            }
        }

        public void ReleaseImageCache()
        {
            _verifyAccess();
            _cacheGeneration++;
            _images.Clear();
        }

        public override async Task CloseAsync()
        {
            _verifyAccess();
            _closing = true;
            try
            {
                CloseOriginal();
                await Task.WhenAll(_lifetime.CloseAsync(), _thumbnailStore.CloseAsync());
            }
            finally
            {
                try
                {
                    ReleaseImageCache();
                }
                finally
                {
                    Dispose();
                }
            }
        }
        #endregion
    }
}
