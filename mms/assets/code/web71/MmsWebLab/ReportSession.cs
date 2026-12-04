using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Runtime.CompilerServices;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Input;
using System.Windows.Controls;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;
using IndependentDemo.Desktop;
using IndependentDemo.Foundation;
using IndependentDemo.Imaging;
using ReactiveUI;
using System.Reactive.Linq;
using System.Reactive.Disposables;

namespace MmsWebLab
{
    public sealed class ReportSession : TabItemContentViewModel
    {
#region Fields
        private readonly AnalysisState _state;
        private readonly ThumbnailImageStore _store;
        private readonly MeasureDataInfo[] _items;
        private readonly HashSet<int> _previousSelection = new HashSet<int>();
        private readonly MeasureWaferMapViewModel _waferModule;
        private readonly MeasureDieMapViewModel _dieModule;
        private readonly GroupingLineChartViewModel _chartModule;
        private readonly DetailedMeasureViewModel _detailModule;
        private int _exclusionVersion;
        private (int? Lot, int Exclusion)? _waferKey;
        private (int? Lot, int Die, int Exclusion)? _dieKey;
        private (int? Lot, int? Die, int Exclusion)? _chartKey;
        private string _selectionSender;
        private bool _closed;
        private bool _imageStatusPending;
        private readonly Action _publishImageStatus;
        private ChildWindow _popup;
        private bool _wide;
        private readonly CommonDialogService _dialog = new CommonDialogService();
#endregion
#region Properties
        public WaferMapViewModel Map => _waferModule.Map;

        public WaferMapViewModel MapB => _waferModule.MapB;

        public WaferMapViewModel DieMap => _dieModule.Map;

        public WaferMapViewModel DieMapB => _dieModule.MapB;

        public GroupingLineChartViewModel ChartModule => _chartModule;

        public DetailedMeasureViewModel DetailModule => _detailModule;

        private WaferMapViewModel[] Maps { get; }

        public Visibility LotAVisibility => SelectedLot == 1 ? Visibility.Collapsed : Visibility.Visible;

        public Visibility LotBVisibility => SelectedLot == 0 ? Visibility.Collapsed : Visibility.Visible;

        public ThumbnailGroupViewModel ThumbnailModule { get; }

        public MeasureDataInfo[] DetailRows => _items;

        public string Status => $"전체 {_state.Count:N0} / 선택 {_state.SelectionCount:N0} / 제외 {_state.ExclusionCount:N0} / 표시 {ThumbnailModule.VisibleCount:N0}";

        public string ImageStatus => $"실체화 이미지 {_store.Realized:N0} / 요청 {_store.Requests:N0} / 취소 {_store.Canceled:N0} / 캐시 {_store.Count:N0} / 적중 {_store.Hits:N0} / 전송 {_store.Bytes:N0} B / 활성 {_store.Active:N0} / 최대 동시 {_store.PeakActive} / 오류 {_store.Failures:N0}";

        private bool _moveMode;
        public bool MoveMode { get => _moveMode; set => SetPropertyChanged(ref _moveMode, value); }

        public bool ShowDefects
        {
            get => Map.ShowDefects;
            set
            {
                if (value == ShowDefects)
                {
                    return;
                }

                foreach (var map in Maps)
                {
                    map.ShowDefects = value;
                }

                OnPropertyChanged();
            }
        }

        public bool AllSelected => _state.AllEligibleSelected;

        public int[] Resolutions { get; } = new[]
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
                if (value == MapMode || value == null)
                {
                    return;
                }

                foreach (var map in Maps)
                {
                    map.Options.Mode = value;
                }

                OnPropertyChanged();
            }
        }

        public int MapResolution
        {
            get => Map.Options.Resolution;
            set
            {
                if (value == MapResolution || value < 16)
                {
                    return;
                }

                foreach (var map in Maps)
                {
                    map.Options.Resolution = value;
                }

                OnPropertyChanged();
            }
        }

        public int MapDigits
        {
            get => Map.Options.Digits;
            set
            {
                if (value == MapDigits)
                {
                    return;
                }

                foreach (var map in Maps)
                {
                    map.Options.Digits = value;
                }

                OnPropertyChanged();
            }
        }

        public string ScopeStatus => $"Report GUID {CurrentGUID} / 구독 모듈 5";

        public int[] Lots { get; } = new[]
        {
            -1,
            0,
            1
        };

        public int[] Dies { get; } = Enumerable.Range(-1, 21).ToArray();

        public string[] LotLabels { get; } = new[]
        {
            "전체 Lot",
            "LOT A",
            "LOT B"
        };

        public string[] DieLabels { get; } = Enumerable.Range(-1, 21).Select(index => index < 0 ? "전체 Die" : $"Die {index + 1}").ToArray();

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

                _state.Filter(value < 0 ? null : (int? )value, _state.Die);
                OnPropertyChanged();
                OnPropertyChanged(nameof(SelectedLotLabel));
                OnPropertyChanged(nameof(LotAVisibility));
                OnPropertyChanged(nameof(LotBVisibility));
                RebuildMaps();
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

                _state.Filter(_state.Lot, value < 0 ? null : (int? )value);
                OnPropertyChanged();
                OnPropertyChanged(nameof(SelectedDieLabel));
                RebuildMaps();
            }
        }

        public int[] ImageSizes { get; } = new[]
        {
            100,
            600
        };

        public int[] ImageDelays { get; } = new[]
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
                if (value != 100 && value != 600)
                {
                    return;
                }

                _store.Size = value;
                OnPropertyChanged();
            }
        }

        public int ImageDelay
        {
            get => _store.Delay;
            set
            {
                if (value < 0)
                {
                    return;
                }

                _store.Delay = value;
                OnPropertyChanged();
            }
        }

        private bool _httpMode;
        public bool HttpMode
        {
            get => _httpMode;
            set
            {
                if (value == _httpMode)
                {
                    return;
                }

                _httpMode = value;
                _store.HttpMode = value;
                OnPropertyChanged();
            }
        }
#endregion
#region Commands
        private ICommand _toggleAllCommand;
        public ICommand ToggleAllCommand => _toggleAllCommand ??= CreateCommand(ToggleAll);

        private ICommand _excludeCommand;
        public ICommand ExcludeCommand => _excludeCommand ??= CreateCommand(_state.ExcludeSelected);

        private ICommand _restoreCommand;
        public ICommand RestoreCommand => _restoreCommand ??= CreateCommand(_state.Restore);

        private ICommand _retryCommand;
        public ICommand RetryCommand => _retryCommand ??= CreateCommand(_store.Retry);

        private ICommand _optionsCommand;
        public ICommand OptionsCommand => _optionsCommand ??= CreateCommand(OpenOptions);

        private ICommand _exportCommand;
        public ICommand ExportCommand => _exportCommand ??= CreateCommand(ExportCsv);

        private ICommand _rangeCommand;
        public ICommand RangeCommand => _rangeCommand ??= CreateCommand(ChangeRange);

        private ICommand _resetFilterCommand;
        public ICommand ResetFilterCommand => _resetFilterCommand ??= CreateCommand(ResetFilter);

        private ICommand _detailSelectCommand;
        public ICommand DetailSelectCommand => _detailSelectCommand ??= CreateCommand<MeasureDataInfo>(item => _detailModule.Select(new[] { item.Data.Id }, true));

        private ICommand _pointCommand;
        public ICommand PointCommand => _pointCommand ??= CreateCommand<(double X, double Y, bool Die, int Lot, bool Toggle)>(request => SelectMap(request.X, request.Y, request.Die, request.Lot, request.Toggle));

        private ICommand _regionCommand;
        public ICommand RegionCommand => _regionCommand ??= CreateCommand<(double Left, double Top, double Right, double Bottom, bool Die, int Lot, bool Toggle)>(request => SelectRegion(request.Left, request.Top, request.Right, request.Bottom, request.Die, request.Lot, request.Toggle));

        private ICommand _focusCommand;
        public ICommand FocusCommand => _focusCommand ??= CreateCommand<(double X, double Y, int Lot)>(request => FocusDie(request.X, request.Y, request.Lot));
#endregion
#region Constructors
        public ReportSession(string parent, string title, int count, int seed) : base(parent, typeof(ReportView), title, false)
        {
            _state = new AnalysisState(count, seed);
            _publishImageStatus = PublishImageStatus;
            _store = new ThumbnailImageStore(QueueImageStatus);
            _items = _state.DetailRows.Select(row => new MeasureDataInfo(row, _store, DetailSelectCommand)).ToArray();
            _waferModule = new MeasureWaferMapViewModel(CurrentGUID);
            _dieModule = new MeasureDieMapViewModel(CurrentGUID);
            Maps = new[]
            {
                Map,
                MapB,
                DieMap,
                DieMapB
            };
            _chartModule = new GroupingLineChartViewModel(CurrentGUID);
            _detailModule = new DetailedMeasureViewModel(CurrentGUID, _state, _items);
            ThumbnailModule = new ThumbnailGroupViewModel(CurrentGUID);
            ThumbnailModule.InitializeGroups(_items);
            var modules = new DisposableCollection<IAnalysisModule>
            {
                _waferModule,
                _dieModule,
                _chartModule,
                _detailModule,
                ThumbnailModule
            };
            Subscriptions.Add(modules);
            Subscriptions.Add(_dialog);
            ThumbnailModule.OriginalRequested += OpenImage;
            ThumbnailModule.ClearRequested += _state.Clear;
            ThumbnailModule.ProjectionRequested += UpdateThumbnailProjection;
            Subscriptions.Add(Disposable.Create(() =>
            {
                ThumbnailModule.OriginalRequested -= OpenImage;
                ThumbnailModule.ClearRequested -= _state.Clear;
                ThumbnailModule.ProjectionRequested -= UpdateThumbnailProjection;
            }));
            Subscriptions.Add(MessageBus.Current.Listen<SelectionRequest>().Where(message => message.ParentGUID == CurrentGUID && modules.Any(m => m.CurrentGUID == message.CurrentGUID)).Subscribe(OnSelectionRequest));
            _state.Changed += PublishChange;
            Subscriptions.Add(Disposable.Create(() => _state.Changed -= PublishChange));
            UpdateThumbnailProjection(new AnalysisChanged(CurrentGUID, CurrentGUID, Array.Empty<int>(), false));
            RebuildMaps();
        }
#endregion
#region Methods
        private void QueueImageStatus()
        {
            if (_closed || _imageStatusPending)
            {
                return;
            }

            _imageStatusPending = true;
            System.Windows.Threading.Dispatcher.CurrentDispatcher.BeginInvoke(_publishImageStatus);
        }

        private void PublishImageStatus()
        {
            _imageStatusPending = false;
            if (!_closed)
            {
                OnPropertyChanged(nameof(ImageStatus));
            }
        }

        private void OnSelectionRequest(SelectionRequest message)
        {
            _selectionSender = message.CurrentGUID;
            try
            {
                IEnumerable<int> scope = message.CurrentGUID == ThumbnailModule.CurrentGUID && message.JobId.HasValue ? ThumbnailModule.GetScope(message.JobId.Value) : message.CurrentGUID == _detailModule.CurrentGUID ? _state.All.Select(row => row.Id) : message.CurrentGUID == _waferModule.CurrentGUID ? _state.All.Where(row => !_state.Lot.HasValue || row.Lot == _state.Lot.Value).Select(row => row.Id) : message.CurrentGUID == _dieModule.CurrentGUID ? _state.All.Where(row => (!_state.Lot.HasValue || row.Lot == _state.Lot.Value) && row.Die == (_state.Die ?? 0)).Select(row => row.Id) : _state.Eligible.Select(row => row.Id);
                _state.Select(message.Ids, message.Toggle, false, scope);
            }
            finally
            {
                _selectionSender = null;
            }
        }

        private void PublishChange()
        {
            if (_closed)
            {
                return;
            }

            foreach (var id in _previousSelection)
            {
                if (!_state.IsSelected(id))
                {
                    _items[id].IsDataSelected = false;
                }
            }

            foreach (var id in _state.SelectedIds)
            {
                if (!_previousSelection.Contains(id))
                {
                    _items[id].IsDataSelected = true;
                }
            }

            _previousSelection.Clear();
            _previousSelection.UnionWith(_state.SelectedIds);
            if (_exclusionVersion != _state.ExclusionVersion)
            {
                _exclusionVersion = _state.ExclusionVersion;
                RebuildMaps();
            }
            else
            {
                foreach (var map in Maps)
                {
                    map.RenderSelection(_previousSelection);
                }

                _chartModule.RenderSelection(_previousSelection);
            }

            _detailModule.RefreshSummary();
            MessageBus.Current.SendMessage(new AnalysisChanged(CurrentGUID, _selectionSender ?? CurrentGUID, _previousSelection.ToArray(), _selectionSender != null));
            OnPropertyChanged(nameof(Status));
            OnPropertyChanged(nameof(AllSelected));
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

        private void UpdateThumbnailProjection(AnalysisChanged message)
        {
            // 썸네일에서 발행된 메시지는 해당 모듈이 수신하지 않는다. 외부 선택만 표시 집합으로 투영한다.
            bool selectedOnly = message.IsSelection && message.SelectedIds.Count != 0;
            int? lot = _state.Lot;
            int? die = _state.Die;
            ThumbnailModule.ApplyProjection(item =>
            {
                var row = item.Data;
                if (_state.IsExcluded(row.Id))
                {
                    return false;
                }

                return selectedOnly ? _state.IsSelected(row.Id) : (!lot.HasValue || row.Lot == lot.Value) && (!die.HasValue || row.Die == die.Value);
            });
            OnPropertyChanged(nameof(Status));
        }

        private void ResetFilter()
        {
            _state.Filter(null, null);
            OnPropertyChanged(nameof(SelectedLot));
            OnPropertyChanged(nameof(SelectedLotLabel));
            OnPropertyChanged(nameof(LotAVisibility));
            OnPropertyChanged(nameof(LotBVisibility));
            OnPropertyChanged(nameof(SelectedDie));
            OnPropertyChanged(nameof(SelectedDieLabel));
            RebuildMaps();
        }

        private void OpenOptions()
        {
            var options = new MapOptionsDialogViewModel(MapMode, MapDigits, Map.Options.Minimum, Map.Options.Maximum, MapResolution);
            _dialog.Show(options, model =>
            {
                if (!model.Confirmed || _closed)
                {
                    return;
                }

                MapMode = model.Mode;
                MapDigits = model.Digits;
                MapResolution = model.Resolution;
                foreach (var map in Maps)
                {
                    map.Colorize(model.Minimum, model.Maximum);
                }
            });
        }

        private void ExportCsv()
        {
            var csv = new System.Text.StringBuilder("ID,Lot,JobID,Die,Seq,CD,Selected,Excluded\r\n");
            foreach (var row in _state.All)
            {
                csv.Append(row.Id).Append(',').Append(row.Lot + 1).Append(',').Append(row.JobID).Append(',').Append(row.Die).Append(',').Append(row.Seq).Append(',').Append(row.CD.ToString("F3", System.Globalization.CultureInfo.InvariantCulture)).Append(',').Append(_state.IsSelected(row.Id) ? 1 : 0).Append(',').Append(_state.IsExcluded(row.Id) ? 1 : 0).Append("\r\n");
            }

            var data = System.Text.Json.JsonSerializer.Serialize(csv.ToString());
            OpenSilver.Interop.ExecuteJavaScript("(() => {const u=URL.createObjectURL(new Blob([" + data + "],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=u;a.download='MMS_Measurements.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);})()");
        }

        private void ChangeRange()
        {
            _wide = !_wide;
            foreach (var map in Maps)
            {
                map.Colorize(_wide ? 25 : 27, _wide ? 37 : 34);
            }
        }

        // Die 초점이나 선택 변경이 전체 Wafer 수치/색상 및 Chart를 무조건 재생성하지 않는다.
        private void RebuildMaps()
        {
            var waferKey = (_state.Lot, _state.ExclusionVersion);
            var dieKey = (_state.Lot, _state.Die ?? 0, _state.ExclusionVersion);
            var chartKey = (_state.Lot, _state.Die, _state.ExclusionVersion);
            bool updateWafer = _waferKey != waferKey;
            bool updateDie = _dieKey != dieKey;
            if (updateWafer || updateDie)
            {
                RebuildMapSources(updateWafer, updateDie, dieKey.Item2);
                _waferKey = waferKey;
                _dieKey = dieKey;
            }

            if (_chartKey != chartKey)
            {
                _chartModule.Build(_state.Eligible.Where(x => !_state.IsExcluded(x.Id)).ToArray());
                _chartModule.RenderSelection(_previousSelection);
                _chartKey = chartKey;
            }
        }

        // 필요한 배열의 정확한 크기만 할당한다. 중간 전체 배열 및 List의 용량 확장을 피한다.
        private void RebuildMapSources(bool updateWafer, bool updateDie, int dieIndex)
        {
            Span<int> waferCounts = stackalloc int[2]
            {
                0,
                0
            };
            Span<int> dieCounts = stackalloc int[2]
            {
                0,
                0
            };
            int? selectedLot = _state.Lot;
            bool hasExclusions = _state.ExclusionCount != 0;
            var rows = _state.DetailRows;
            foreach (var row in rows)
            {
                if ((selectedLot.HasValue && selectedLot.Value != row.Lot) || (hasExclusions && _state.IsExcluded(row.Id)))
                {
                    continue;
                }

                if (updateWafer)
                {
                    waferCounts[row.Lot]++;
                }

                if (updateDie && row.Die == dieIndex)
                {
                    dieCounts[row.Lot]++;
                }
            }

            var wafers = updateWafer ? AllocateMapRows(waferCounts) : null;
            var dies = updateDie ? AllocateMapRows(dieCounts) : null;
            waferCounts.Clear();
            dieCounts.Clear();
            foreach (var row in rows)
            {
                if ((selectedLot.HasValue && selectedLot.Value != row.Lot) || (hasExclusions && _state.IsExcluded(row.Id)))
                {
                    continue;
                }

                if (updateWafer)
                {
                    wafers[row.Lot][waferCounts[row.Lot]++] = row;
                }

                if (updateDie && row.Die == dieIndex)
                {
                    dies[row.Lot][dieCounts[row.Lot]++] = row;
                }
            }

            if (updateWafer)
            {
                Map.Build(wafers[0], Map.Options.Minimum, Map.Options.Maximum);
                MapB.Build(wafers[1], MapB.Options.Minimum, MapB.Options.Maximum);
            }

            if (updateDie)
            {
                DieMap.Build(dies[0], DieMap.Options.Minimum, DieMap.Options.Maximum, true);
                DieMapB.Build(dies[1], DieMapB.Options.Minimum, DieMapB.Options.Maximum, true);
            }
        }

        private static Measurement[][] AllocateMapRows(ReadOnlySpan<int> counts)
        {
            return new[]
            {
                counts[0] == 0 ? Array.Empty<Measurement>() : new Measurement[counts[0]],
                counts[1] == 0 ? Array.Empty<Measurement>() : new Measurement[counts[1]]
            };
        }

        private WaferMapViewModel GetMap(bool die, int lot) => die ? (lot == 0 ? DieMap : DieMapB) : (lot == 0 ? Map : MapB);

        public void SelectMap(double x, double y, bool die, int lot, bool toggle)
        {
            var map = GetMap(die, lot);
            if (!ShowDefects)
            {
                double half = map.CellSize / 2;
                foreach (var region in map.Regions)
                {
                    if (Math.Abs(region.Position.X - x) <= half && Math.Abs(region.Position.Y - y) <= half)
                    {
                        SelectHits(region.Defects.SelectMany(sample => sample.Ids).ToArray(), die, toggle);
                        return;
                    }
                }

                return;
            }

            MapSample nearest = null;
            double best = 0.012;
            foreach (var hit in map.Samples)
            {
                double dx = hit.Position.X - x, dy = hit.Position.Y - y;
                double distance = dx * dx + dy * dy;
                if (distance >= best)
                {
                    continue;
                }

                nearest = hit;
                best = distance;
            }

            if (nearest != null)
            {
                SelectHits(nearest.Ids, die, toggle);
            }
        }

        public void SelectRegion(double left, double top, double right, double bottom, bool die, int lot, bool toggle)
        {
            var map = GetMap(die, lot);
            double half = map.CellSize / 2;
            var hits = ShowDefects ? map.Samples.Where(hit => hit.Position.X >= left && hit.Position.X <= right && hit.Position.Y >= top && hit.Position.Y <= bottom) : map.Regions.Where(region => region.Position.X + half >= left && region.Position.X - half <= right && region.Position.Y + half >= top && region.Position.Y - half <= bottom).SelectMany(region => region.Defects);
            var ids = hits.SelectMany(hit => hit.Ids).ToArray();
            SelectHits(ids, die, toggle);
        }

        private void SelectHits(int[] ids, bool die, bool toggle)
        {
            if (die)
            {
                _dieModule.Select(ids, toggle);
            }
            else
            {
                _waferModule.Select(ids, toggle);
            }
        }

        private void FocusDie(double x, double y, int lot)
        {
            Measurement nearest = null;
            double best = double.PositiveInfinity;
            foreach (var row in _state.DetailRows)
            {
                if (row.Lot != lot)
                {
                    continue;
                }

                var point = MapCoordinates.Region(row, false);
                double dx = point.X - x;
                double dy = point.Y - y;
                double distance = dx * dx + dy * dy;
                if (distance < best)
                {
                    best = distance;
                    nearest = row;
                }
            }

            if (nearest != null)
            {
                SelectedDie = nearest.Die;
            }
        }

        private void OpenImage(Measurement row)
        {
            if (_closed)
            {
                return;
            }

            _popup?.Close();
            // 현재 Job의 모델 순서를 그대로 사용한다. 원본 창이 소유할 목록은 한 번만 생성한다.
            var rows = ThumbnailModule.GetDisplayedRows(row.JobID);
            var group = new List<Measurement>();
            foreach (var item in rows)
            {
                if (!item.NoImageInfo)
                {
                    group.Add(item.Data);
                }
            }

            if (group.Count == 0)
            {
                return;
            }

            var viewer = new OriginalImageViewModel(CurrentGUID, group, row.Id, _store);
            var popup = new OriginalImageWindow
            {
                DataContext = viewer
            };
            _popup = popup;
            popup.Closed += (sender, args) =>
            {
                popup.DataContext = null;
                viewer.Dispose();
                if (ReferenceEquals(_popup, popup))
                {
                    _popup = null;
                }
            };
            popup.Show();
        }

        public override async Task CloseAsync()
        {
            if (_closed)
            {
                return;
            }

            _closed = true;
            _popup?.Close();
            Dispose();
            await _store.CloseAsync();
            _previousSelection.Clear();
        }
#endregion
    }
}
