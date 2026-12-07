using System;
using System.Linq;
using System.Threading.Tasks;
using System.Threading;
using System.Windows;
using System.Windows.Input;
using IndependentDemo.Core;
using IndependentDemo.Desktop;
using IndependentDemo.Foundation;
using IndependentDemo.Imaging;
using System.Reactive.Disposables;

namespace MmsWebLab
{
    public sealed class ReportSession : TabItemContentViewModel
    {
        #region Fields
        private readonly AnalysisState _state;
        private ReportMessageBus _bus;
        private ThumbnailImageStore _store;
        private MeasureDataProvider _items;
        private MeasureWaferMapViewModel _waferModule;
        private MeasureDieMapViewModel _dieModule;
        private GroupingLineChartViewModel _chartModule;
        private DetailedMeasureViewModel _detailModule;
        private ReportMapCoordinator _maps;
        private ReportSelectionRouter _selection;
        private bool _closed;
        private Task _closeTask;
        private Task _resourceCloseTask;
        private bool _closingViaAsync;
        private bool _imageStatusPending;
        private readonly Action _publishImageStatus;
        private IDialogService _dialog;
        private IReportExportService _export;
        #endregion

        #region Properties
        public WaferMapViewModel Map => _waferModule.Map;

        public WaferMapViewModel MapB => _waferModule.MapB;

        public WaferMapViewModel DieMap => _dieModule.Map;

        public WaferMapViewModel DieMapB => _dieModule.MapB;

        public GroupingLineChartViewModel ChartModule => _chartModule;

        public DetailedMeasureViewModel DetailModule => _detailModule;

        private WaferMapViewModel[] Maps
        {
            get;
            set;
        }

        public Visibility LotAVisibility => SelectedLot == 1 ? Visibility.Collapsed : Visibility.Visible;

        public Visibility LotBVisibility => SelectedLot == 0 ? Visibility.Collapsed : Visibility.Visible;

        public ThumbnailGroupViewModel ThumbnailModule
        {
            get;
            private set;
        }

        public string Status => $"전체 {_state.Count:N0} / 선택 {_state.SelectionCount:N0} / 제외 {_state.ExclusionCount:N0} / 표시 {ThumbnailModule.VisibleCount:N0}";

        public string ImageStatus =>
            $"실체화 이미지 {_store.Realized:N0} / 요청 {_store.Requests:N0} / 취소 {_store.Canceled:N0} / " +
            $"캐시 {_store.Count:N0} / 예상 캐시 {_store.EstimatedCacheBytes / 1024:N0} KiB / " +
            $"적중 {_store.Hits:N0} / 전송 {_store.Bytes:N0} B / 활성 {_store.Active:N0} / " +
            $"최대 동시 {_store.PeakActive} / 오류 {_store.Failures:N0}";

        public bool ShowDefects
        {
            get => Map.ShowDefects;
            set
            {
                if (_closed || IsDisposed)
                {
                    return;
                }

                if (ShowDefects == value && Maps.All(map => map.ShowDefects == value))
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _maps.ApplyPresentation(map => map.ShowDefects = value),
                    () => OnPropertyChanged(nameof(ShowDefects)));
            }
        }

        public bool AllSelected => _state.AllEligibleSelected;

        public bool IsAnalysisReady => _maps.IsReady;

        public string AnalysisStatus => _maps.Status;

        public Visibility RetryAnalysisVisibility => _maps.HasFailed ? Visibility.Visible : Visibility.Collapsed;

        public int[] Resolutions
        {
            get;
        } = new[]
        {
            48,
            72,
            96,
            128
        };

        public string MapMode
        {
            get => Map.Options.Mode;
            set
            {
                if (_closed || IsDisposed || !Map.Options.Modes.Contains(value))
                {
                    return;
                }

                if (MapMode == value && Maps.All(map => map.Options.Mode == value))
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _maps.ApplyPresentation(map => map.Options.Mode = value),
                    () => OnPropertyChanged(nameof(MapMode)),
                    () => OnPropertyChanged(nameof(ColorRangeVisibility)));
            }
        }

        public Visibility ColorRangeVisibility => MapMode == "Heat" || MapMode == "CDU"
            ? Visibility.Visible : Visibility.Collapsed;

        public int MapResolution
        {
            get => Map.Options.Resolution;
            set
            {
                if (_closed || IsDisposed || value < 16 || value > 128)
                {
                    return;
                }

                if (MapResolution == value && Maps.All(map => map.Options.Resolution == value))
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _maps.ApplyPresentation(map => map.Options.Resolution = value),
                    () => OnPropertyChanged(nameof(MapResolution)));
            }
        }

        public int MapDigits
        {
            get => Map.Options.Digits;
            set
            {
                if (_closed || IsDisposed || !Map.Options.DecimalPlaces.Contains(value))
                {
                    return;
                }

                if (MapDigits == value && Maps.All(map => map.Options.Digits == value))
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _maps.ApplyPresentation(map => map.Options.Digits = value),
                    () => OnPropertyChanged(nameof(MapDigits)));
            }
        }

        internal MeasureWaferMapViewModel WaferModule => _waferModule;

        internal MeasureDieMapViewModel DieModule => _dieModule;

        internal int MessageSubscriptionCount => _bus?.ActiveSubscriptionCount ?? 0;

        public int[] Lots
        {
            get;
        } = new[]
        {
            -1,
            0,
            1
        };

        public int[] Dies
        {
            get;
        } = Enumerable.Range(-1, 21).ToArray();

        public string[] LotLabels
        {
            get;
        } = new[]
        {
            "전체 Lot",
            "LOT A",
            "LOT B"
        };

        public string[] DieLabels
        {
            get;
        } = Enumerable.Range(-1, 21).Select(index => index < 0 ? "전체 Die" : $"Die {index + 1}").ToArray();

        public string SelectedLotLabel
        {
            get => LotLabels[SelectedLot + 1];
            set
            {
                int index = Array.IndexOf(LotLabels, value);
                if (index >= 0)
                {
                    SelectedLot = index - 1;
                }
            }
        }

        public string SelectedDieLabel
        {
            get => DieLabels[SelectedDie + 1];
            set
            {
                int index = Array.IndexOf(DieLabels, value);
                if (index >= 0)
                {
                    SelectedDie = index - 1;
                }
            }
        }

        public int SelectedLot
        {
            get => _state.Lot ?? -1;
            set
            {
                if (value == SelectedLot)
                {
                    return;
                }

                if (_closed || IsDisposed || value < -1 || value > 1)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _state.Filter(value < 0 ? null : (int?)value, _state.Die),
                    () => OnPropertyChanged(nameof(SelectedLot)),
                    () => OnPropertyChanged(nameof(SelectedLotLabel)),
                    () => OnPropertyChanged(nameof(LotAVisibility)),
                    () => OnPropertyChanged(nameof(LotBVisibility)));
            }
        }

        public int SelectedDie
        {
            get => _state.Die ?? -1;
            set
            {
                if (value == SelectedDie)
                {
                    return;
                }

                if (_closed || IsDisposed || value < -1 || value >= 20)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _state.Filter(_state.Lot, value < 0 ? null : (int?)value),
                    () => OnPropertyChanged(nameof(SelectedDie)),
                    () => OnPropertyChanged(nameof(SelectedDieLabel)));
            }
        }

        public int[] ImageSizes
        {
            get;
        } = new[]
        {
            100,
            600
        };

        public int[] ImageDelays
        {
            get;
        } = new[]
        {
            0,
            75,
            400
        };

        public int ImageSize
        {
            get => _store.Size;
            set
            {
                if (_closed || IsDisposed || (value != 100 && value != 600) || _store.Size == value)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _store.Size = value,
                    () => OnPropertyChanged(nameof(ImageSize)));
            }
        }

        public int ImageDelay
        {
            get => _store.Delay;
            set
            {
                if (_closed || IsDisposed || (value < 0) || _store.Delay == value)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _store.Delay = value,
                    () => OnPropertyChanged(nameof(ImageDelay)));
            }
        }

        public bool HttpMode
        {
            get => _store.HttpMode;
            set
            {
                if (_closed || IsDisposed || value == _store.HttpMode)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _store.HttpMode = value,
                    () => OnPropertyChanged(nameof(HttpMode)));
            }
        }
        #endregion

        #region Commands
        private ICommand _toggleAllCommand;
        public ICommand ToggleAllCommand => _toggleAllCommand ??= CreateCommand(ToggleAll);

        private ICommand _excludeCommand;
        public ICommand ExcludeCommand => _excludeCommand ??= CreateCommand(ConfirmExclude, ObserveAvailability(nameof(Status), () => !_closed && _state.SelectionCount > 0));

        private ICommand _restoreCommand;
        public ICommand RestoreCommand => _restoreCommand ??= CreateCommand(_state.Restore, ObserveAvailability(nameof(Status), () => !_closed && _state.ExclusionCount > 0));

        private ICommand _retryCommand;
        public ICommand RetryCommand => _retryCommand ??= CreateCommand(_store.Retry);

        private ICommand _optionsCommand;
        public ICommand OptionsCommand => _optionsCommand ??= CreateCommand(OpenOptions);

        private ICommand _exportCommand;
        public ICommand ExportCommand => _exportCommand ??= CreateAsyncCommand(() => _export.ExportAsync(_state));

        private ICommand _retryAnalysisCommand;
        public ICommand RetryAnalysisCommand => _retryAnalysisCommand ??= CreateCommand(_maps.Retry);

        private ICommand _resetFilterCommand;
        public ICommand ResetFilterCommand => _resetFilterCommand ??= CreateCommand(ResetFilter, ObserveAvailability(nameof(Status), () => !_closed && (_state.Lot.HasValue || _state.Die.HasValue)));

        private ICommand _pointCommand;
        public ICommand PointCommand => _pointCommand ??=
            CreateCommand<(double X, double Y, bool Die, int Lot, bool Toggle)>(
                request => _maps.SelectMap(request.X, request.Y, request.Die, request.Lot, request.Toggle));

        private ICommand _regionCommand;
        public ICommand RegionCommand => _regionCommand ??=
            CreateCommand<(double Left, double Top, double Right, double Bottom, bool Die, int Lot, bool Toggle)>(
                request => _maps.SelectRegion(request.Left, request.Top, request.Right, request.Bottom,
                    request.Die, request.Lot, request.Toggle));

        private ICommand _originalImageCommand;
        public ICommand OriginalImageCommand => _originalImageCommand ??=
            CreateCommand<(double X, double Y, int Lot)>(
                request => _maps.RequestOriginalImage(request.X, request.Y, request.Lot));

        private ICommand _focusCommand;
        public ICommand FocusCommand => _focusCommand ??=
            CreateCommand<(double X, double Y, int Lot)>(
                request => FocusDie(request.X, request.Y, request.Lot));
        #endregion

        #region Constructors
        private ReportSession(string parent, string title, AnalysisState state)
            : base(parent, typeof(ReportView), title, false)
        {
            _state = state ?? throw new ArgumentNullException(nameof(state));
            _publishImageStatus = PublishImageStatus;
        }
        #endregion

        #region Methods
        // Create a minimal owner first. No partially composed Report escapes.
        // The same close operation drains both successful and failed creation.
        internal static async Task<ReportSession> CreateAsync(string parent, string title, AnalysisState state,
            Func<ThumbnailImageStore, IOriginalImageService> createOriginalImages,
            Func<IDialogService> createDialog, Func<IReportExportService> createExport)
        {
            var report = new ReportSession(parent, title, state);
            try
            {
                report.Compose(createOriginalImages, createDialog, createExport);
                return report;
            }
            catch (Exception creation)
            {
                try
                {
                    await report.CloseAsync();
                }
                catch (Exception cleanup)
                {
                    throw new AggregateException(creation, cleanup);
                }

                System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(creation).Throw();
                throw;
            }
        }

        private void Compose(Func<ThumbnailImageStore, IOriginalImageService> createOriginalImages,
            Func<IDialogService> createDialog, Func<IReportExportService> createExport)
        {
            // Each successful construction is registered before the next
            // factory can throw. Null factory results are contract violations.
            _dialog = createDialog() ?? throw new InvalidOperationException("Dialog factory returned null.");
            Subscriptions.Add(_dialog);
            _export = createExport() ?? throw new InvalidOperationException("Export factory returned null.");
            Subscriptions.Add(_export);
            _bus = new ReportMessageBus();
            Subscriptions.Add(_bus);
            ReportLifetimeDiagnostics.Track("Report", this);
            ReportLifetimeDiagnostics.Track("State", _state);
            ReportLifetimeDiagnostics.Track("Rows", _state.DetailRows);
            ReportLifetimeDiagnostics.Track("MessageBus", _bus);
            _store = new ThumbnailImageStore(QueueImageStatus);
            _items = new MeasureDataProvider(_state, _store, () => _detailModule.RowInputCommand);
            _waferModule = new MeasureWaferMapViewModel(CurrentGUID, _bus);
            Subscriptions.Add(_waferModule);
            _dieModule = new MeasureDieMapViewModel(CurrentGUID, _bus);
            Subscriptions.Add(_dieModule);
            Maps = new[]
            {
                Map,
                MapB,
                DieMap,
                DieMapB
            };
            _chartModule = new GroupingLineChartViewModel(CurrentGUID, _bus);
            Subscriptions.Add(_chartModule);
            _maps = new ReportMapCoordinator(_state, _waferModule, _dieModule, _chartModule, NotifyAnalysisStatus);
            Subscriptions.Add(_maps);
            var order = new MeasurementOrder(_state.DetailRows);
            var detailItems = new MeasureDataList(_state.DetailRows, _items, order);
            _detailModule = new DetailedMeasureViewModel(CurrentGUID, _state, detailItems, _bus);
            Subscriptions.Add(_detailModule);
            var originalImages = createOriginalImages(_store) ?? throw new InvalidOperationException("Image factory returned null.");
            Subscriptions.Add(originalImages);
            ThumbnailModule = new ThumbnailGroupViewModel(CurrentGUID, _state, originalImages, _bus);
            Subscriptions.Add(ThumbnailModule);
            ThumbnailModule.InitializeGroups(_items);
            ReportLifetimeDiagnostics.Track("ImageStore", _store);
            ReportLifetimeDiagnostics.Track("ItemProvider", _items);
            ReportLifetimeDiagnostics.Track("MapCoordinator", _maps);
            ReportLifetimeDiagnostics.Track("DetailModule", _detailModule);
            ReportLifetimeDiagnostics.Track("ThumbnailModule", ThumbnailModule);
            ReportLifetimeDiagnostics.Track("ChartModule", _chartModule);
            foreach (var map in Maps)
            {
                ReportLifetimeDiagnostics.Track("Map", map);
            }
            ThumbnailModule.ClearRequested += _state.Clear;
            ThumbnailModule.ProjectionChanged += NotifyThumbnailProjection;
            Subscriptions.Add(Disposable.Create(() =>
            {
                ThumbnailModule.ClearRequested -= _state.Clear;
                ThumbnailModule.ProjectionChanged -= NotifyThumbnailProjection;
            }));
            _selection = new ReportSelectionRouter(_state, CurrentGUID,
                _waferModule.CurrentGUID, _dieModule.CurrentGUID, _chartModule.CurrentGUID,
                _detailModule.CurrentGUID, ThumbnailModule.CurrentGUID,
                () => _maps.IsReady, ThumbnailModule.GetScope, () => _closed || IsDisposed);
            Subscriptions.Add(_bus.Subscribe<SelectionRequest>(OnSelectionRequest));
            _state.Changed += PublishChange;
            Subscriptions.Add(Disposable.Create(() => _state.Changed -= PublishChange));
            ReportLifetimeDiagnostics.TrackProvider(_items);
        }

        internal int RetainedRasterBytes => Maps.Sum(map => map.RetainedRasterBytes) + _chartModule.Plot.RetainedRasterBytes;

        internal Task InitializeAsync(CancellationToken token) => _maps.BuildInitialAsync(token);

        internal void SetActive(bool active)
        {
            if (_closed || IsDisposed)
            {
                return;
            }

            // Each module owns a distinct resource boundary. Failure in one
            // must not leave the other modules in the old activation state.
            ResourceCleanup.RunAll(
                () => _maps.SetActive(active),
                () => _store.SetActive(active),
                () => _chartModule.Plot.SetActive(active),
                () => Map.SetActive(active), () => MapB.SetActive(active),
                () => DieMap.SetActive(active), () => DieMapB.SetActive(active));
        }

        private void NotifyAnalysisStatus()
        {
            if (!IsDisposed && !_closed)
            {
                ResourceCleanup.RunAll(
                    () => OnPropertyChanged(nameof(IsAnalysisReady)),
                    () => OnPropertyChanged(nameof(AnalysisStatus)),
                    () => OnPropertyChanged(nameof(RetryAnalysisVisibility)));
            }
        }

        private void QueueImageStatus()
        {
            if (IsDisposed || _closed || _imageStatusPending)
            {
                return;
            }

            _imageStatusPending = true;
            System.Windows.Threading.Dispatcher.CurrentDispatcher.BeginInvoke(_publishImageStatus);
        }

        private void PublishImageStatus()
        {
            _imageStatusPending = false;
            if (!IsDisposed && !_closed)
            {
                OnPropertyChanged(nameof(ImageStatus));
            }
        }

        private void OnSelectionRequest(SelectionRequest message)
        {
            if (!_closed && !IsDisposed)
            {
                _selection.Route(message);
            }
        }

        private void PublishChange(SelectionDelta delta)
        {
            if (_closed || IsDisposed)
            {
                return;
            }

            string sender = _selection.CurrentSender;
            // The state transaction prevents newer deltas from overtaking
            // these updates. Failure in one owner does not skip another.
            ResourceCleanup.RunAll(
                () => _items.ApplySelection(delta),
                () =>
                {
                    if (!_closed && !IsDisposed)
                    {
                        _maps.ApplyChange(delta);
                    }
                },
                () =>
                {
                    if (!_closed && !IsDisposed && sender == ThumbnailModule.CurrentGUID && delta.HasSelectionChanges)
                    {
                        ThumbnailModule.InvalidateProjection();
                    }
                },
                () =>
                {
                    if (!_closed && !IsDisposed && (delta.HasSelectionChanges || delta.ExclusionsChanged || delta.FilterChanged))
                    {
                        _detailModule.RefreshSummary();
                    }
                },
                () =>
                {
                    if (!_closed && !IsDisposed)
                    {
                        _bus.SendMessage(new AnalysisChanged(CurrentGUID, sender ?? CurrentGUID,
                            _state.SelectionCount, sender != null, delta));
                    }
                },
                () => { if (!_closed && !IsDisposed) OnPropertyChanged(nameof(Status)); },
                () => { if (!_closed && !IsDisposed) OnPropertyChanged(nameof(AllSelected)); });
        }

        private void ToggleAll()
        {
            if (_state.AllEligibleSelected)
            {
                _state.Clear();
            }
            else
            {
                _state.SelectAll();
            }
        }

        private void NotifyThumbnailProjection() => OnPropertyChanged(nameof(Status));

        private void ConfirmExclude()
        {
            if (_closed || _state.SelectionCount == 0)
            {
                return;
            }
            var model = new ConfirmationDialogViewModel("계측 데이터 제외", $"선택한 {_state.SelectionCount:N0}건을 분석에서 제외하시겠습니까?");
            _dialog.Show(model, result =>
            {
                if (result.Confirmed && !_closed)
                {
                    _state.ExcludeSelected();
                }
            }, 360, 184);
        }

        private void ResetFilter()
        {
            if (_closed || IsDisposed)
            {
                return;
            }

            ResourceCleanup.RunAll(
                () => _state.Filter(null, null),
                () => OnPropertyChanged(nameof(SelectedLot)),
                () => OnPropertyChanged(nameof(SelectedLotLabel)),
                () => OnPropertyChanged(nameof(LotAVisibility)),
                () => OnPropertyChanged(nameof(LotBVisibility)),
                () => OnPropertyChanged(nameof(SelectedDie)),
                () => OnPropertyChanged(nameof(SelectedDieLabel)));
        }

        private void OpenOptions()
        {
            var options = new MapOptionsDialogViewModel(MapMode, MapDigits, Map.Options.Minimum, Map.Options.Maximum, MapResolution);
            _dialog.Show(options, model =>
            {
                if (_closed || model.ConfirmedOptions is not { } result)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _maps.ApplyPresentation(map => map.ApplyOptions(result.Mode, result.Digits, result.Resolution, result.Minimum, result.Maximum)),
                    () => OnPropertyChanged(nameof(MapMode)),
                    () => OnPropertyChanged(nameof(ColorRangeVisibility)),
                    () => OnPropertyChanged(nameof(MapDigits)),
                    () => OnPropertyChanged(nameof(MapResolution)));
            }, height: 400);
        }

        private void FocusDie(double x, double y, int lot)
        {
            int? die = _maps.FindDie(x, y, lot);
            if (die.HasValue)
            {
                SelectedDie = die.Value;
            }
        }

        public override Task CloseAsync()
        {
            if (_closeTask != null)
            {
                return _closeTask;
            }

            _closed = true;
            _closingViaAsync = true;
            return ResourceCleanup.RunOnceAsync(ref _closeTask, CloseCoreAsync);
        }

        private async Task CloseCoreAsync()
        {
            await ResourceCleanup.CompleteAfterAsync(DisposeAndWaitAsync(),
                () => _resourceCloseTask ?? Task.CompletedTask);
        }

        protected override void DisposeManagedObjects()
        {
            _closed = true;
            _bus = null;
            // 모든 종료 호출을 독립적으로 시작한다. 한 자원의 동기 예외로
            // 다른 자원의 취소·drain이 생략되거나 앞선 예외가 가려지지 않는다.
            _resourceCloseTask = ResourceCleanup.RunAllAsync(
                () => ResourceCleanup.Run(() => _items?.Release()),
                () => _maps?.CloseAsync() ?? Task.CompletedTask,
                () => _store?.CloseAsync() ?? Task.CompletedTask,
                () => _export?.CloseAsync() ?? Task.CompletedTask,
                () => _waferModule?.Map?.CloseAsync() ?? Task.CompletedTask,
                () => _waferModule?.MapB?.CloseAsync() ?? Task.CompletedTask,
                () => _dieModule?.Map?.CloseAsync() ?? Task.CompletedTask,
                () => _dieModule?.MapB?.CloseAsync() ?? Task.CompletedTask);
            if (!_closingViaAsync)
            {
                _ = ObserveDirectCloseAsync(_resourceCloseTask);
            }
        }

        private static async Task ObserveDirectCloseAsync(Task close)
        {
            try
            {
                await close;
            }
            catch (Exception error)
            {
                Console.Error.WriteLine(error);
            }
        }
        #endregion
    }
}
