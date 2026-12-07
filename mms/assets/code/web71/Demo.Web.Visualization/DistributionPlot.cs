using System;
using System.Collections.Generic;
using System.Collections;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Media.Imaging;
using System.Windows.Media;
using System.Windows;
using System.Text;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    // 66차 CD Distribution과 같은 픽셀 버킷. 겹친 점도 계측 ID 전부를 유지한다.
    public sealed class DistributionPlot : NotifyPropertyChanged, IDisposable
    {
        #region Fields
        public const int Width = DistributionIndex.Width;
        public const int Height = DistributionIndex.Height;
        private DistributionIndex _index = new DistributionIndex();
        private int[] _selectedCounts = Array.Empty<int>();
        private int[] _histogramSelectedCounts = Array.Empty<int>();
        private int[] _groupSelectedCounts = Array.Empty<int>();
        private int[] _seriesSelectedCounts = Array.Empty<int>();
        private SpatialGroupSeriesIndex _spatialSeries;
        private int[] _spatialSelectedCounts = Array.Empty<int>();
        private CancellationTokenSource _projectionRequest;
        private string _requestedDisplayMode = "Point";
        private string _projectionStatus = string.Empty;
        // Membership is a derived bitset, not another selection authority.
        // It retains hidden selections when the display projection is narrowed.
        private BitArray[] _selectedMembers = Array.Empty<BitArray>();
        private FocusedPixelCounts _focusedSeriesCounts;
        private int _focusSlot = -1; // -1 all; -2 custom mask; otherwise single slot
        private bool[] _visibleGroups;
        private int _visibleCount;
        private const string CustomGroups = "사용자 조합";
        private string[] _customFocusChoices = Array.Empty<string>();
        private const string AllGroups = "모든 그룹";
        private string[] _focusChoices = new[] { AllGroups };
        private int _trendDegree = 1;
        private byte[] _coverage;
        private bool _active = true;
        private bool _selectionNeedsPublish;
        private bool _disposed;
        private RasterSurface _baseSurface;
        private RasterSurface _selectionSurface;
        #endregion

        #region Properties
        public static bool TraceModeTransitions
        {
            get;
            set;
        }
        public int RetainedRasterBytes => (_baseSurface?.RetainedPixelBytes ?? 0) +
            (_selectionSurface?.RetainedPixelBytes ?? 0) + (_coverage?.Length ?? 0);

        public BitmapSource Image => _baseSurface?.Source;

        public BitmapSource SelectionImage => _selectionSurface?.Source;

        public string Statistics
        {
            get;
            private set;
        }

        public int PointCount => _index.Bins.Count;
        public string Quartiles
        {
            get;
            private set;
        } = "계측값 없음";
        public string TrendStatistics
        {
            get;
            private set;
        } = "추세 계산에 필요한 계측값 없음";
        private bool IsHistogram => _displayMode == "Histogram";
        private bool IsGroupComparison => _displayMode == "GroupMean";
        private static bool IsSpatialMode(string mode) => mode == "Distance" || mode == "Angle";
        private bool IsSpatialSeries => IsSpatialMode(_displayMode);
        private bool IsGroupSeries => _displayMode == "GroupLine" || IsSpatialSeries;
        public bool CanHit => !_disposed && _projectionRequest == null && (!IsGroupSeries || VisibleGroupCount > 0);
        public string ProjectionStatus => _projectionStatus;
        public Visibility ProjectionStatusVisibility => string.IsNullOrEmpty(_projectionStatus) ? Visibility.Collapsed : Visibility.Visible;
        public string SeriesAxisName => IsSpatialSeries ? "공간 분석 눈금" : "그룹 순번 눈금";
        private ReadOnlySpan<int> ActiveSeriesKeys => IsSpatialSeries ? _spatialSeries.PixelKeys : _index.GroupSeries.PixelKeys;
        private int[] ActiveSeriesCounts => IsSpatialSeries ? _spatialSelectedCounts : _seriesSelectedCounts;
        private bool IsPointProjection => !IsHistogram && !IsGroupComparison;
        public bool HasTrend
        {
            get
            {
                if (!IsGroupSeries) return IsPointProjection && _index.Summary.Count > 1;
                for (int group = 0; group < _index.Groups.Count; group++)
                {
                    if (!IncludesGroup(group)) continue;
                    if (IsSpatialSeries ? _spatialSeries.TrendAt(group, _trendDegree).Degree != 0 :
                        _trendDegree == 1 ? _index.Groups[group].Count > 1 : _index.GroupSeries.PolynomialAt(group, _trendDegree).Degree != 0)
                        return true;
                }
                return false;
            }
        }
        public string TrendTitle => IsGroupSeries ? $"그룹별 {GroupTrendMode} 추세선" : "선형 추세선";
        public IReadOnlyList<string> FocusChoices => _focusSlot == -2 ? _customFocusChoices : _focusChoices;
        public string FocusSeries
        {
            get => _focusSlot == -2 ? CustomGroups : _focusChoices[_focusSlot + 1];
            set
            {
                if (_disposed || value == null || value == CustomGroups) return;
                int choice = Array.IndexOf(_focusChoices, value);
                if (choice < 0 || choice - 1 == _focusSlot) return;
                var visible = new bool[_seriesLegend.Length];
                for (int i = 0; i < visible.Length; i++) visible[i] = choice == 0 || i == choice - 1;
                ApplyGroupVisibility(visible);
            }
        }
        private bool IncludesGroup(int slot) => _focusSlot == -1 || _focusSlot == slot ||
            (_focusSlot == -2 && _visibleGroups[slot]);
        private int VisibleGroupCount => _focusSlot == -1 ? _seriesLegend.Length : _focusSlot >= 0 ? 1 : _visibleCount;
        public string SeriesVisibilitySummary => $"표시 그룹 {VisibleGroupCount:N0} / {_seriesLegend.Length:N0} · Report 선택과 독립";
        private void ChangeLegendVisibility(SeriesLegendEntry entry, bool visible)
        {
            if (_disposed) return;
            int slot = Array.IndexOf(_seriesLegend, entry);
            if (slot < 0 || IncludesGroup(slot) == visible) return;
            var next = new bool[_seriesLegend.Length];
            for (int i = 0; i < next.Length; i++) next[i] = i == slot ? visible : IncludesGroup(i);
            ApplyGroupVisibility(next);
        }
        private void SetGroupVisibility(bool[] visible)
        {
            int count = 0, single = -1;
            for (int i = 0; i < visible.Length; i++)
                if (visible[i]) { count++; single = i; }
            _visibleCount = count;
            _focusSlot = count == visible.Length ? -1 : count == 1 ? single : -2;
            _visibleGroups = _focusSlot == -2 ? visible : null;
            for (int i = 0; i < visible.Length; i++) _seriesLegend[i].SetVisible(visible[i]);
        }
        private void ApplyGroupVisibility(bool[] visible)
        {
            bool wasCustom = _focusSlot == -2;
            SetGroupVisibility(visible);
            RebuildFocusCounts();
            if (IsGroupSeries)
            {
                RenderBase();
                if (_active) { PopulateSelectionLayer(); PublishSelection(); }
                else _selectionNeedsPublish = true;
            }
            if (wasCustom != (_focusSlot == -2)) OnPropertyChanged(nameof(FocusChoices));
            OnPropertyChanged(nameof(FocusSeries));
            OnPropertyChanged(nameof(SeriesVisibilitySummary));
            OnPropertyChanged(nameof(CanHit));
            OnPropertyChanged(nameof(HasTrend));
            OnPropertyChanged(nameof(GroupTrendStatistics));
        }
        private IEnumerable<int> VisibleSeriesKeys()
        {
            for (int group = 0; group < _seriesLegend.Length; group++)
                if (IncludesGroup(group))
                    foreach (int key in IsSpatialSeries ? _spatialSeries.VisibleKeys(group) : _index.GroupSeries.VisibleKeys(group))
                        yield return key;
        }
        public IReadOnlyList<string> GroupTrendModes
        {
            get;
        } = new[] { "선형", "2차", "3차" };
        public string GroupTrendMode
        {
            get => GroupTrendModes[_trendDegree - 1];
            set
            {
                int degree = value == "선형" ? 1 : value == "2차" ? 2 : value == "3차" ? 3 : 0;
                if (_disposed || degree == 0 || degree == _trendDegree) return;
                _trendDegree = degree;
                if (IsGroupSeries && _showTrend) RenderBase();
                OnPropertyChanged(nameof(GroupTrendMode));
                OnPropertyChanged(nameof(HasTrend));
                OnPropertyChanged(nameof(TrendTitle));
                OnPropertyChanged(nameof(GroupTrendStatistics));
            }
        }

        private void RebuildFocusCounts()
        {
            _focusedSeriesCounts = null;
            if (_focusSlot == -1) return;
            int memberCount = 0;
            for (int group = 0; group < _index.Groups.Count; group++)
                if (IncludesGroup(group)) memberCount += _index.Groups[group].Count;
            _focusedSeriesCounts = new FocusedPixelCounts(ActiveSeriesCounts.Length, memberCount);
            for (int group = 0; group < _index.Groups.Count; group++)
            {
                if (!IncludesGroup(group)) continue;
                var ids = _index.Groups.Ids(group);
                for (int i = 0; i < ids.Count; i++)
                {
                    if (!_selectedMembers[group][i]) continue;
                    bool found = IsSpatialSeries
                        ? _spatialSeries.TryGetPixelSlotFromSource(_index.BinById[ids[i]],
                            new GroupComparisonIndex.MemberLocation(group, i), out _, out int slot)
                        : _index.GroupSeries.TryGetOrdinalPixelSlot(ids[i], i, out _, out slot);
                    if (found) _focusedSeriesCounts.Change(slot, 1, out _, out _);
                }
            }
        }
        public Visibility GlobalTrendVisibility => IsPointProjection && !IsGroupSeries ? Visibility.Visible : Visibility.Collapsed;
        public Visibility GroupTrendVisibility => IsGroupSeries && _showTrend ? Visibility.Visible : Visibility.Collapsed;
        public IReadOnlyList<OrdinalAxisTick> SeriesTicks => IsSpatialSeries ? _spatialSeries.AxisTicks :
            IsGroupSeries ? _index.GroupSeries.AxisTicks : Array.Empty<OrdinalAxisTick>();
        public string GroupStatisticsTitle => IsGroupSeries ? "그룹별 원시 CD 통계 · 범례 순서" : "그룹별 원시 CD 통계 · 축 번호 순서";
        public string GroupTrendStatistics
        {
            get
            {
                if (!IsGroupSeries) return string.Empty;
                var text = new StringBuilder();
                for (int slot = 0; slot < _index.Groups.Count; slot++)
                {
                    if (!IncludesGroup(slot)) continue;
                    var group = _index.Groups[slot];
                    if (text.Length > 0) text.AppendLine();
                    text.Append($"Job {group.Key.Job} / G {group.Key.Group} · ");
                    if (IsSpatialSeries)
                    {
                        var spatialTrend = _spatialSeries.TrendAt(slot, _trendDegree);
                        string unit = _displayMode == "Distance" ? "R" : "°";
                        text.Append(spatialTrend.Degree == 0 ? "추세 계산에 필요한 서로 다른 X값 없음" :
                            _trendDegree == 1 ? $"ΔCD/{unit} {spatialTrend.Slope:F4} · R² {spatialTrend.RSquared:F4}" :
                            $"{_trendDegree}차 추세 · R² {spatialTrend.RSquared:F4}");
                        continue;
                    }
                    var trend = _index.GroupSeries.TrendAt(slot);
                    if (_trendDegree == 1)
                        text.Append(group.Count < 2 ? "추세 계산에 필요한 계측값 없음" :
                            $"ΔCD/계측 1,000건 {trend.Slope * 1000:F4} · R² {trend.RSquared:F4}");
                    else
                    {
                        var polynomial = _index.GroupSeries.PolynomialAt(slot, _trendDegree);
                        text.Append(polynomial.Degree == 0 ? "추세 계산에 필요한 계측값 없음" :
                            $"{_trendDegree}차 추세 · R² {polynomial.RSquared:F4}");
                    }
                }
                return text.Length == 0 ? "계측값 없음" : text.ToString();
            }
        }
        public Visibility GroupVisibility => IsGroupComparison || IsGroupSeries ? Visibility.Visible : Visibility.Collapsed;
        public Visibility GroupAxisVisibility => IsGroupComparison ? Visibility.Visible : Visibility.Collapsed;
        public Visibility SeriesLegendVisibility => IsGroupSeries ? Visibility.Visible : Visibility.Collapsed;
        public sealed class SeriesLegendEntry : NotifyPropertyChanged
        {
            private Action<SeriesLegendEntry, bool> _change;
            private bool _visible = true;
            public string Name
            {
                get;
            }
            public string ToggleName => $"그룹 표시 {Name}";
            public Brush Swatch
            {
                get;
            }
            public bool IsVisible
            {
                get => _visible;
                set { if (_visible != value) _change?.Invoke(this, value); }
            }
            public double DisplayOpacity => _visible ? 1 : .45;
            public string VisibilityGlyph => _visible ? "■" : "□";
            internal void SetVisible(bool value)
            {
                if (_visible == value) return;
                SetPropertyChanged(ref _visible, value, nameof(IsVisible));
                OnPropertyChanged(nameof(DisplayOpacity));
                OnPropertyChanged(nameof(VisibilityGlyph));
            }
            internal void Detach() => _change = null;
            internal SeriesLegendEntry(GroupComparisonIndex.Key key, Action<SeriesLegendEntry, bool> change)
            {
                Name = $"Job {key.Job} / G {key.Group}";
                uint rgb = GroupSeriesIndex.SeriesColor(key);
                Swatch = new SolidColorBrush(Color.FromArgb(255, (byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb));
                _change = change;
            }
        }
        private SeriesLegendEntry[] _seriesLegend = Array.Empty<SeriesLegendEntry>();
        public IReadOnlyList<SeriesLegendEntry> SeriesLegend => IsGroupSeries ? _seriesLegend : Array.Empty<SeriesLegendEntry>();
        public Visibility OrdinaryAxisVisibility => IsGroupComparison ? Visibility.Collapsed : Visibility.Visible;
        private string[] _groupLabels = Array.Empty<string>();
        public IReadOnlyList<string> GroupLabels => IsGroupComparison ? _groupLabels : Array.Empty<string>();
        public string GroupStatistics
        {
            get;
            private set;
        } = string.Empty;

        private void PublishGroupStatistics()
        {
            if (!IsGroupComparison && !IsGroupSeries) return;
            var text = new StringBuilder();
            for (int slot = 0; slot < _index.Groups.Count; slot++)
            {
                var group = _index.Groups[slot];
                if (slot != 0) text.AppendLine();
                text.Append($"{slot + 1:D2}  Job {group.Key.Job} / G {group.Key.Group}  ·  n={group.Count:N0}")
                    .Append($"  ·  μ {group.Mean:F3}  ·  3σ {group.ThreeSigma:F3}")
                    .Append($"  ·  {group.Minimum:F3} ~ {group.Maximum:F3}  ·  선택 {_groupSelectedCounts[slot]:N0}");
            }
            GroupStatistics = text.Length == 0 ? "계측값 없음" : text.ToString();
            OnPropertyChanged(nameof(GroupStatistics));
        }
        public string AxisTitle => IsHistogram ? "건수" : "CD";
        public string Tick0 => AxisTick(4);
        public string Tick1 => AxisTick(3);
        public string Tick2 => AxisTick(2);
        public string Tick3 => AxisTick(1);
        public string Tick4 => AxisTick(0);
        public string XAxisTitle
        {
            get
            {
                if (IsSpatialSeries)
                {
                    return _displayMode == "Distance"
                        ? "웨이퍼 중심 거리 · 반경 비율 (R)"
                        : "웨이퍼 각도 · +Y 기준, +X 방향 증가 (°)";
                }

                if (IsGroupSeries)
                {
                    int maximumCount = _index.GroupSeries.MaximumCount;
                    return maximumCount == 0
                        ? "그룹 내 계측 순서 · 계측값 없음"
                        : $"그룹 내 계측 순서 · 1 ~ {maximumCount:N0}";
                }

                if (!IsHistogram)
                {
                    return "계측 순서 →";
                }

                var histogram = _index.Histogram;
                return histogram.Count == 0
                    ? "CD · 계측값 없음"
                    : $"CD {histogram.Min:F3} ~ {histogram.Max:F3} · {histogram.BinCount}개 구간";
            }
        }

        public string ModeHint
        {
            get
            {
                if (IsSpatialSeries)
                {
                    return SpatialModeHint;
                }

                if (IsGroupSeries)
                {
                    return "Job / Group별 독립 순번 · 색상 실선: X 구간 원시 평균 · 점선: 선택한 추세 · 회녹색 점: 원시 계측 · " +
                        "그룹 집중 표시는 차트와 차트 입력만 제한하며 Report 선택 및 통계는 유지.";
                }

                if (IsGroupComparison)
                {
                    return "Job / Group별 원시 CD 평균(점)과 최소~최대(수직선). " +
                        "하단 보라색: 선택 비율. 그룹 열 클릭·영역·Ctrl 선택.";
                }

                if (IsHistogram)
                {
                    return "동일 폭 CD 구간의 빈도 · 보라색: 선택 건수 · 막대 / 영역 / Ctrl 선택";
                }

                return "선·계단·막대: X 구간의 원시 CD 평균 · 점과 영역 선택: 원래 계측 ID 기준 · 갈색: 선형 추세";
            }
        }

        private string SpatialModeHint => (_displayMode == "Distance"
            ? "합성 웨이퍼 중심 (0,0) 기준 거리 / 반경 R. 실제 물리 거리(mm)가 아님."
            : "합성 맵의 +Y 기준, +X 방향 증가. 0°~360° 선형 축이며 각도 경계를 잇지 않음.") +
            " Job / Group별 X 구간 원시 평균·점선 추세, 원래 ID 선택 연동." +
            (_spatialSeries.UndefinedCount == 0 ? string.Empty : $" 공간 좌표 미정의 {_spatialSeries.UndefinedCount:N0}건은 차트에서만 제외.");
        private string AxisTick(int interval) => IsHistogram ? (_index.Histogram.AxisMaximum / 4 * interval).ToString("N0") : (28 + interval * 2).ToString();
        private void NotifyAxes(bool indexChanged = false, bool legendChanged = true)
        {
            OnPropertyChanged(nameof(AxisTitle));
            OnPropertyChanged(nameof(Tick0)); OnPropertyChanged(nameof(Tick1)); OnPropertyChanged(nameof(Tick2));
            OnPropertyChanged(nameof(Tick3)); OnPropertyChanged(nameof(Tick4));
            OnPropertyChanged(nameof(XAxisTitle)); OnPropertyChanged(nameof(ModeHint));
            OnPropertyChanged(nameof(HasTrend));
            OnPropertyChanged(nameof(GroupVisibility));
            OnPropertyChanged(nameof(GroupAxisVisibility));
            if (indexChanged || legendChanged)
            {
                long legendStart = TraceModeTransitions ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;
                OnPropertyChanged(nameof(SeriesLegendVisibility));
                OnPropertyChanged(nameof(SeriesLegend));
                if (TraceModeTransitions)
                    Console.WriteLine(FormattableString.Invariant($"MMS_CHART_LEGEND_NOTIFY {_displayMode} {System.Diagnostics.Stopwatch.GetElapsedTime(legendStart).TotalMilliseconds:F3}"));
            }
            OnPropertyChanged(nameof(SeriesTicks));
            OnPropertyChanged(nameof(SeriesAxisName));
            if (indexChanged)
            {
                OnPropertyChanged(nameof(FocusChoices));
                OnPropertyChanged(nameof(FocusSeries));
            }
            OnPropertyChanged(nameof(SeriesVisibilitySummary));
            OnPropertyChanged(nameof(CanHit));
            OnPropertyChanged(nameof(TrendTitle));
            OnPropertyChanged(nameof(GlobalTrendVisibility));
            OnPropertyChanged(nameof(GroupTrendVisibility));
            OnPropertyChanged(nameof(GroupStatisticsTitle));
            OnPropertyChanged(nameof(GroupTrendStatistics));
            OnPropertyChanged(nameof(OrdinaryAxisVisibility));
            OnPropertyChanged(nameof(GroupLabels));
            PublishGroupStatistics();
        }
        private bool _showTrend;
        public bool ShowTrend
        {
            get => _showTrend;
            set
            {
                if (_disposed || _showTrend == value) return;
                _showTrend = value;
                RenderBase();
                OnPropertyChanged(nameof(ShowTrend));
                OnPropertyChanged(nameof(GroupTrendVisibility));
            }
        }

        public IReadOnlyList<string> DisplayModes
        {
            get;
        } = new[] { "Point", "Line", "DigitalLine", "Impuls", "Histogram", "GroupMean", "GroupLine", "Distance", "Angle" };
        private string _displayMode = "Point";
        public string DisplayMode
        {
            get => _requestedDisplayMode;
            set
            {
                if (_disposed || value == _requestedDisplayMode ||
                    (value != "Point" && value != "Line" && value != "DigitalLine" && value != "Impuls" &&
                     value != "Histogram" && value != "GroupMean" && value != "GroupLine" && !IsSpatialMode(value))) return;
                CancelSpatialPreparation();
                _requestedDisplayMode = value;
                if (IsSpatialMode(value) && value != _displayMode)
                    StartSpatialPreparation();
                else
                {
                    if (value != _displayMode) ApplyDisplayMode(value, null);
                    SetProjectionStatus(string.Empty);
                }
                OnPropertyChanged(nameof(DisplayMode));
            }
        }

        public int BaseBuilds
        {
            get;
            private set;
        }

        public int SelectionBuilds
        {
            get;
            private set;
        }
        #endregion

        #region Methods
        public sealed class PreparedPlot
        {
            internal DistributionIndex Index
            {
                get;
            }

            internal int Count
            {
                get;
            }

            internal PreparedPlot(DistributionIndex index, int count)
            {
                Index = index;
                Count = count;
            }
        }

        public static async Task<PreparedPlot> PrepareAsync(IEnumerable<Measurement> rows, int count, CancellationToken token,
            IReadOnlyList<Measurement> catalog = null)
            => new PreparedPlot(await DistributionIndex.BuildAsync(rows, count, token, catalog), count);

        public void CommitPrepared(PreparedPlot prepared, IReadOnlySet<int> selected)
        {
            Commit(prepared.Index, prepared.Count);
            RenderSelection(selected);
            ResumeRequestedSpatialMode();
        }

        public void Build(Measurement[] rows)
        {
            Commit(DistributionIndex.Build(rows), rows.Length);
            ResumeRequestedSpatialMode();
        }

        public async Task BuildAsync(Measurement[] rows, CancellationToken token)
        {
            var index = await DistributionIndex.BuildAsync(rows, token);
            token.ThrowIfCancellationRequested();
            Commit(index, rows.Length);
            ResumeRequestedSpatialMode();
        }

        private void Commit(DistributionIndex index, int count)
        {
            bool previouslyAll = _focusSlot == -1;
            bool previouslyNone = !previouslyAll && VisibleGroupCount == 0;
            var previousVisible = new HashSet<string>();
            for (int group = 0; group < _seriesLegend.Length; group++)
            {
                if (IncludesGroup(group)) previousVisible.Add(_seriesLegend[group].Name);
                _seriesLegend[group].Detach();
            }
            CancelSpatialPreparation();
            // A scope replacement never renders stale spatial data. Keep the
            // requested mode, publish the new ordinal index, and rebuild the
            // spatial projection after the latest selection snapshot is applied.
            if (IsSpatialSeries) _displayMode = "GroupLine";
            ReleaseSpatialProjection();
            _index = index;
            _selectedCounts = new int[index.Bins.Count];
            _histogramSelectedCounts = new int[index.Histogram.BinCount];
            _groupSelectedCounts = new int[index.Groups.Count];
            _seriesSelectedCounts = new int[index.GroupSeries.Count];
            _selectedMembers = new BitArray[index.Groups.Count];
            _focusedSeriesCounts = null;
            _focusChoices = new string[index.Groups.Count + 1];
            _focusChoices[0] = AllGroups;
            var labels = new string[index.Groups.Count];
            var legend = new SeriesLegendEntry[index.Groups.Count];
            for (int slot = 0; slot < labels.Length; slot++)
            {
                labels[slot] = (slot + 1).ToString("D2");
                legend[slot] = new SeriesLegendEntry(index.Groups[slot].Key, ChangeLegendVisibility);
                _focusChoices[slot + 1] = legend[slot].Name;
                _selectedMembers[slot] = new BitArray(index.Groups[slot].Count);
            }
            _groupLabels = labels;
            _seriesLegend = legend;
            _customFocusChoices = new string[_focusChoices.Length + 1];
            Array.Copy(_focusChoices, _customFocusChoices, _focusChoices.Length);
            _customFocusChoices[^1] = CustomGroups;
            var visible = new bool[legend.Length];
            int surviving = 0;
            for (int group = 0; group < visible.Length; group++)
                if (visible[group] = previouslyAll || previousVisible.Contains(legend[group].Name)) surviving++;
            if (!previouslyNone && surviving == 0) Array.Fill(visible, true);
            SetGroupVisibility(visible);
            RebuildFocusCounts();
            RenderBase();
            var s = index.Summary;
            Statistics = count == 0 ? "n=0 · μ — (계측값 없음)" :
                $"n={count:N0} · μ {s.Mean:F3} · 3σ {s.ThreeSigma:F3} · 최소 {s.Min:F3} · 최대 {s.Max:F3}";
            Quartiles = count == 0 ? "계측값 없음" : $"Q1 {s.Q1:F3} · 중앙값 {s.Median:F3} · Q3 {s.Q3:F3} (R8)";
            TrendStatistics = count < 2 ? "추세 계산에 필요한 계측값 없음" :
                $"선형 추세: ΔCD/계측 1,000건 {s.TrendSlope * 1000:F4} · R² {s.RSquared:F4}";
            OnPropertyChanged(nameof(Statistics));
            OnPropertyChanged(nameof(Quartiles));
            OnPropertyChanged(nameof(TrendStatistics));
            NotifyAxes(indexChanged: true);
        }

        #region Spatial projection ownership
        private void SetProjectionStatus(string status)
        {
            _projectionStatus = status;
            OnPropertyChanged(nameof(ProjectionStatus));
            OnPropertyChanged(nameof(ProjectionStatusVisibility));
            OnPropertyChanged(nameof(CanHit));
        }

        private void CancelSpatialPreparation()
        {
            var previous = _projectionRequest;
            _projectionRequest = null;
            previous?.Cancel();
        }

        private void ReleaseSpatialProjection()
        {
            var previous = _spatialSeries;
            _spatialSeries = null;
            _spatialSelectedCounts = Array.Empty<int>();
            previous?.Release();
        }

        private void ResumeRequestedSpatialMode()
        {
            if (IsSpatialMode(_requestedDisplayMode)) StartSpatialPreparation();
            else SetProjectionStatus(string.Empty);
        }

        private void StartSpatialPreparation()
        {
            var request = new CancellationTokenSource();
            _projectionRequest = request;
            SetProjectionStatus($"{_requestedDisplayMode} 준비 중 · 현재 차트의 선택 입력 잠금");
            _ = PrepareSpatialModeAsync(_index, _requestedDisplayMode, request);
        }

        private async Task PrepareSpatialModeAsync(DistributionIndex source, string mode, CancellationTokenSource request)
        {
            try
            {
                // Publish the pending state before CPU preparation starts, and
                // cooperate with the UI at bounded batch boundaries.
                await Task.Yield();
                var projection = await SpatialGroupSeriesIndex.BuildAsync(source,
                    mode == "Distance" ? SpatialSeriesMode.Distance : SpatialSeriesMode.Angle, request.Token);
                if (_disposed || !ReferenceEquals(_projectionRequest, request) || !ReferenceEquals(_index, source))
                {
                    projection.Release();
                    return;
                }
                ApplyDisplayMode(mode, projection);
                _projectionRequest = null;
                SetProjectionStatus(string.Empty);
            }
            catch (OperationCanceledException) when (request.IsCancellationRequested) { }
            catch (Exception ex)
            {
                if (!_disposed && ReferenceEquals(_projectionRequest, request))
                {
                    _projectionRequest = null;
                    _requestedDisplayMode = "GroupLine";
                    ApplyDisplayMode("GroupLine", null);
                    SetProjectionStatus($"공간 분석 준비 실패 · {ex.GetType().Name}");
                    OnPropertyChanged(nameof(DisplayMode));
                }
            }
            finally { request.Dispose(); }
        }

        private void ApplyDisplayMode(string value, SpatialGroupSeriesIndex projection)
        {
            bool trace = TraceModeTransitions;
            long begin = trace ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;
            bool wasSpatial = IsSpatialSeries;
            bool wasGroupSeries = IsGroupSeries;
            bool groupMode = value == "GroupLine" || IsSpatialMode(value);
            bool changeProjection = wasSpatial || projection != null || IsHistogram != (value == "Histogram") ||
                IsGroupComparison != (value == "GroupMean") || IsGroupSeries != groupMode;
            ReleaseSpatialProjection();
            _displayMode = value;
            _spatialSeries = projection;
            _spatialSelectedCounts = projection == null ? Array.Empty<int>() : new int[projection.Count];
            if (projection != null)
            {
                // The source bitset may have changed while the asynchronous
                // index was preparing. Derive the new raster from the CURRENT
                // selection, not a stale snapshot captured at request start.
                for (int group = 0; group < _selectedMembers.Length; group++)
                {
                    if (_groupSelectedCounts[group] == 0) continue;
                    var ids = _index.Groups.Ids(group);
                    for (int i = 0; i < ids.Count; i++)
                        if (_selectedMembers[group][i] && projection.TryGetPixelSlotFromSource(_index.BinById[ids[i]],
                            new GroupComparisonIndex.MemberLocation(group, i), out _, out int slot))
                            _spatialSelectedCounts[slot]++;
                }
            }
            if (wasSpatial || projection != null) RebuildFocusCounts();
            long renderStart = trace ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;
            RenderBase();
            long renderEnd = trace ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;
            if (changeProjection)
            {
                if (_active) { PopulateSelectionLayer(); PublishSelection(); }
                else _selectionNeedsPublish = true;
            }
            long selectionEnd = trace ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;
            NotifyAxes(legendChanged: wasGroupSeries != groupMode);
            if (trace)
            {
                var elapsed = System.Diagnostics.Stopwatch.GetElapsedTime(selectionEnd).TotalMilliseconds;
                double stateMs = System.Diagnostics.Stopwatch.GetElapsedTime(begin, renderStart).TotalMilliseconds;
                double renderMs = System.Diagnostics.Stopwatch.GetElapsedTime(renderStart, renderEnd).TotalMilliseconds;
                double selectionMs = System.Diagnostics.Stopwatch.GetElapsedTime(renderEnd, selectionEnd).TotalMilliseconds;
                Console.WriteLine(FormattableString.Invariant(
                    $"MMS_CHART_MODE {value} {stateMs:F3} {renderMs:F3} {selectionMs:F3} {elapsed:F3}"));
            }
        }
        #endregion

        // 표현만 전환한다. 각 픽셀의 실제 ID와 선택 계층은 동일하게 유지한다.
        // Line/DigitalLine은 화면 X 버킷별 가중 평균이며 모든 원시점은 아래에 표시한다.
        private void RenderBase()
        {
            var bitmap = _baseSurface ??= NewBitmap();
            Array.Fill(bitmap.Pixels, RasterColor.FromRgb(0xf8f7f2u));
            int grid = RasterColor.FromRgb(0xd5d7c9u);
            int point = RasterColor.FromRgb(0x687e68u);
            for (int y = 25; y <= 205; y += 45)
            {
                for (int x = 35; x < Width - 15; x++)
                {
                    bitmap.Pixels[y * Width + x] = grid;
                }
            }

            if (IsGroupComparison)
            {
                var groups = _index.Groups;
                var layout = new GroupComparisonLayout(groups);
                int ink = RasterColor.FromRgb(0x285d89u);
                for (int slot = 0; slot < groups.Count; slot++)
                {
                    var group = groups[slot];
                    int x = layout.Center(slot);
                    int top = DistributionIndex.PixelY(group.Maximum), bottom = DistributionIndex.PixelY(group.Minimum);
                    int cap = Math.Min(4, Math.Max(1, (layout.SlotRight(slot) - layout.SlotLeft(slot) - 2) / 2));
                    DrawLine(bitmap, x, top, x, bottom, ink);
                    DrawLine(bitmap, x - cap, top, x + cap, top, ink);
                    DrawLine(bitmap, x - cap, bottom, x + cap, bottom, ink);
                    Draw(bitmap, DistributionIndex.PixelY(group.Mean) * Width + x, 2, point);
                    DrawLine(bitmap, layout.SlotLeft(slot) + 1, 218, layout.SlotRight(slot) - 2, 218, grid);
                }
            }
            else if (IsGroupSeries)
            {
                var series = _index.GroupSeries;
                if (_focusSlot == -1)
                    foreach (int key in ActiveSeriesKeys) Draw(bitmap, key, 1, point);
                else
                    foreach (int key in VisibleSeriesKeys()) Draw(bitmap, key, 1, point);
                for (int slot = 0; slot < _index.Groups.Count; slot++)
                {
                    if (!IncludesGroup(slot)) continue;
                    int ink = RasterColor.FromRgb(GroupSeriesIndex.SeriesColor(_index.Groups[slot].Key));
                    int previousX = -1, previousY = 0;
                    foreach (var column in IsSpatialSeries ? _spatialSeries.ColumnSpan(slot) : series.ColumnSpan(slot))
                    {
                        int y = DistributionIndex.PixelY(column.Mean);
                        if (previousX >= 0) DrawLine(bitmap, previousX, previousY, column.X, y, ink);
                        Draw(bitmap, y * Width + column.X, 0, ink);
                        previousX = column.X;
                        previousY = y;
                    }
                    if (IsSpatialSeries)
                    {
                        var spatialTrend = _spatialSeries.TrendAt(slot, _trendDegree);
                        if (_showTrend && spatialTrend.Degree != 0)
                        {
                            int first = _spatialSeries.PixelX(spatialTrend.Minimum), last = _spatialSeries.PixelX(spatialTrend.Maximum);
                            for (int x = first; x <= last; x += 10)
                            {
                                int end = Math.Min(last, x + 4);
                                double a = Math.Clamp(_spatialSeries.ValueAtPixel(x), spatialTrend.Minimum, spatialTrend.Maximum);
                                double b = Math.Clamp(_spatialSeries.ValueAtPixel(end), spatialTrend.Minimum, spatialTrend.Maximum);
                                DrawLine(bitmap, x, DistributionIndex.PixelY(spatialTrend.Evaluate(a)), end,
                                    DistributionIndex.PixelY(spatialTrend.Evaluate(b)), ink);
                            }
                        }
                        continue;
                    }
                    int count = _index.Groups[slot].Count;
                    if (_showTrend && count > _trendDegree)
                    {
                        var trend = series.TrendAt(slot);
                        var polynomial = _trendDegree == 1 ? default : series.PolynomialAt(slot, _trendDegree);
                        if (_trendDegree != 1 && polynomial.Degree == 0) continue;
                        int left = series.PixelX(0), right = series.PixelX(count - 1);
                        // Trend is derived from all raw group samples, not the rasterized means.
                        for (int x = left; x <= right; x += 10)
                        {
                            int end = Math.Min(right, x + 4);
                            double domain = Math.Max(1, right - left);
                            double Value(int px)
                            {
                                double fraction = (px - left) / domain;
                                return _trendDegree == 1 ? trend.Start + (trend.End - trend.Start) * fraction :
                                    polynomial.Evaluate(2*fraction - 1);
                            }
                            int y1 = DistributionIndex.PixelY(Value(x));
                            int y2 = DistributionIndex.PixelY(Value(end));
                            DrawLine(bitmap, x, y1, end, y2, ink);
                        }
                    }
                }
            }
            else if (IsHistogram)
            {
                var histogram = _index.Histogram;
                for (int slot = 0; slot < histogram.BinCount; slot++)
                    DrawHistogramBar(bitmap, slot, histogram.Frequency(slot), point);
            }
            else
            {
                if (_displayMode != "Point")
                {
                    int previous = -1, previousY = 0;
                    int ink = RasterColor.FromRgb(0x285d89u);
                    for (int x = 0; x < Width; x++)
                    {
                        double mean = _index.ColumnMean(x);
                        if (double.IsNaN(mean)) continue;
                        // 원시 CD 평균을 마지막 단계에서만 좌표로 변환한다.
                        int y = DistributionIndex.PixelY(mean);
                        if (_displayMode == "Impuls")
                            DrawLine(bitmap, x, Height - 18, x, y, ink);
                        else if (previous >= 0)
                        {
                            if (_displayMode == "DigitalLine")
                            {
                                DrawLine(bitmap, previous, previousY, x, previousY, ink);
                                DrawLine(bitmap, x, previousY, x, y, ink);
                            }
                            else DrawLine(bitmap, previous, previousY, x, y, ink);
                        }
                        previous = x;
                        previousY = y;
                    }
                }
                foreach (var key in _index.Bins.PixelKeys)
                {
                    Draw(bitmap, key, 1, point);
                }

                if (_showTrend && HasTrend && !IsGroupSeries)
                {
                    var s = _index.Summary;
                    DrawLine(bitmap, DistributionIndex.PixelX(0, s.Count), DistributionIndex.PixelY(s.TrendStart),
                        DistributionIndex.PixelX(s.Count - 1, s.Count), DistributionIndex.PixelY(s.TrendEnd),
                        RasterColor.FromRgb(0xb45309u));
                }
            }
            bitmap.Publish();
            bitmap.DiscardPixels();
            BaseBuilds++;
            OnPropertyChanged(nameof(Image));
            OnPropertyChanged(nameof(BaseBuilds));
        }

        public void SetActive(bool active)
        {
            if (_disposed || _active == active)
            {
                return;
            }

            _active = active;
            if (!active)
            {
                _baseSurface?.DiscardPixels();
                _selectionSurface?.DiscardPixels();
                _coverage = null;
            }
            else if (_selectionNeedsPublish)
            {
                PopulateSelectionLayer();
                PublishSelection();
            }
        }

        public void RenderSelection(IReadOnlySet<int> selected)
        {
            Array.Clear(_selectedCounts, 0, _selectedCounts.Length);
            Array.Clear(_histogramSelectedCounts, 0, _histogramSelectedCounts.Length);
            Array.Clear(_groupSelectedCounts, 0, _groupSelectedCounts.Length);
            Array.Clear(_seriesSelectedCounts, 0, _seriesSelectedCounts.Length);
            Array.Clear(_spatialSelectedCounts, 0, _spatialSelectedCounts.Length);
            _focusedSeriesCounts?.Clear();
            foreach (var membership in _selectedMembers) membership.SetAll(false);
            if (selected != null)
            {
                foreach (int id in selected)
                {
                    ChangeSelection(id, 1, false);
                }
            }

            PublishGroupStatistics();
            if (_active)
            {
                PopulateSelectionLayer();
                PublishSelection();
            }
            else
            {
                _selectionNeedsPublish = true;
            }
        }

        public void ApplySelection(SelectionDelta delta)
        {
            if (_disposed || !delta.HasSelectionChanges)
            {
                return;
            }

            // The state owns selection. Reset every derived representation together,
            // including hidden groups and the current spatial projection.
            if (delta.ClearedAllSelection && delta.Added.Count == 0 &&
                delta.Removed.Count >= ChartSelectionRaster.DenseThreshold)
            {
                if (Array.Exists(_groupSelectedCounts, count => count != 0))
                    RenderSelection(null);
                return;
            }

            bool render = _active;
            bool rebuild = delta.Added.Count + delta.Removed.Count >= ChartSelectionRaster.DenseThreshold;
            bool renderDelta = render && IsPointProjection && !rebuild;
            if (renderDelta && (_coverage == null || _selectionSurface?.HasPixels != true))
            {
                PopulateSelectionLayer();
            }

            bool changed = false;
            foreach (int id in delta.Removed)
            {
                changed |= ChangeSelection(id, -1, renderDelta);
            }

            foreach (int id in delta.Added)
            {
                changed |= ChangeSelection(id, 1, renderDelta);
            }

            // 여러 원시 ID가 같은 시리즈 픽셀을 공유할 때 픽셀의 점유 여부는
            // 그대로여도 그룹별 선택 건수는 달라질 수 있다.
            if (IsGroupSeries) PublishGroupStatistics();
            if (changed)
            {
                if (!IsGroupSeries) PublishGroupStatistics();
                if (render)
                {
                    if (!renderDelta) PopulateSelectionLayer();
                    PublishSelection();
                }
                else
                {
                    _selectionNeedsPublish = true;
                }
            }
        }

        private void PopulateSelectionLayer()
        {
            _selectionSurface ??= NewBitmap();
            if (!IsPointProjection) Array.Clear(_selectionSurface.Pixels, 0, _selectionSurface.Pixels.Length);
            if (IsGroupComparison)
            {
                _coverage = null;
                var layout = new GroupComparisonLayout(_index.Groups);
                int ink = RasterColor.FromRgb(0x7c3aedu);
                for (int slot = 0; slot < _groupSelectedCounts.Length; slot++)
                {
                    int selected = _groupSelectedCounts[slot];
                    if (selected == 0) continue;
                    int left = layout.SlotLeft(slot) + 1, right = layout.SlotRight(slot) - 1;
                    int length = Math.Max(1, (int)Math.Ceiling((right - left) * (double)selected / _index.Groups[slot].Count));
                    for (int y = 216; y <= 220; y++)
                        Array.Fill(_selectionSurface.Pixels, ink, y * Width + left, length);
                }
                return;
            }
            if (IsHistogram)
            {
                _coverage = null;
                for (int slot = 0; slot < _histogramSelectedCounts.Length; slot++)
                    DrawHistogramBar(_selectionSurface, slot, _histogramSelectedCounts[slot], RasterColor.FromRgb(0x7c3aedu));
                return;
            }
            _coverage ??= new byte[Width * Height];
            var pixels = _selectionSurface.Pixels;
            if (IsGroupSeries && _focusSlot != -1)
                _focusedSeriesCounts.Render(pixels, _coverage, Width, Height, ActiveSeriesKeys);
            else
                ChartSelectionRaster.Rebuild(pixels, _coverage, Width, Height,
                    IsGroupSeries ? ActiveSeriesKeys : _index.Bins.PixelKeys,
                    IsGroupSeries ? ActiveSeriesCounts : _selectedCounts);
        }

        private bool ChangeSelection(int id, int direction, bool render)
        {
            if (!_index.BinById.TryGetValue(id, out int key) || !_index.Bins.TryGetSlot(key, out int slot))
            {
                return false;
            }

            if (!_index.Histogram.TryGetSlot(id, out byte histogramSlot))
                throw new InvalidOperationException("Histogram index is out of sync.");
            int histogramCount = _histogramSelectedCounts[histogramSlot] + direction;
            if (histogramCount < 0 || histogramCount > _index.Histogram.Frequency(histogramSlot))
                throw new InvalidOperationException("Histogram selection is out of sync.");
            _histogramSelectedCounts[histogramSlot] = histogramCount;
            if (!_index.Groups.TryGetLocation(id, out var location))
                throw new InvalidOperationException("Group index is out of sync.");
            int groupSlot = location.Slot;
            bool selecting = direction > 0;
            if (_selectedMembers[groupSlot][location.Ordinal] == selecting)
                throw new InvalidOperationException("Group member selection is out of sync.");
            _selectedMembers[groupSlot][location.Ordinal] = selecting;
            int groupCount = _groupSelectedCounts[groupSlot] + direction;
            if (groupCount < 0 || groupCount > _index.Groups[groupSlot].Count)
                throw new InvalidOperationException("Group selection is out of sync.");
            _groupSelectedCounts[groupSlot] = groupCount;
            if (!_index.GroupSeries.TryGetPixelSlotFromSource(key, location.Ordinal, out int seriesKey, out int seriesSlot))
                throw new InvalidOperationException("Group series index is out of sync.");
            int oldSeriesCount = _seriesSelectedCounts[seriesSlot];
            int seriesCount = oldSeriesCount + direction;
            if (seriesCount < 0) throw new InvalidOperationException("Group series selection is out of sync.");
            _seriesSelectedCounts[seriesSlot] = seriesCount;
            bool visibleSpatial = true;
            if (IsSpatialSeries)
            {
                visibleSpatial = _spatialSeries.TryGetPixelSlotFromSource(key, location, out seriesKey, out seriesSlot);
                if (visibleSpatial)
                {
                    oldSeriesCount = _spatialSelectedCounts[seriesSlot];
                    seriesCount = oldSeriesCount + direction;
                    if (seriesCount < 0) throw new InvalidOperationException("Spatial selection is out of sync.");
                    _spatialSelectedCounts[seriesSlot] = seriesCount;
                }
            }
            int oldFocusedCount = 0, focusedCount = 0;
            if (visibleSpatial && _focusSlot != -1 && IncludesGroup(groupSlot))
            {
                _focusedSeriesCounts.Change(seriesSlot, direction, out oldFocusedCount, out focusedCount);
            }
            int oldCount = _selectedCounts[slot];
            int count = oldCount + direction;
            if (count < 0)
            {
                throw new InvalidOperationException("Selection index is out of sync.");
            }

            _selectedCounts[slot] = count;

            if (!IsPointProjection) return true;
            if (IsGroupSeries)
            {
                if (!visibleSpatial || !IncludesGroup(groupSlot)) return false;
                key = seriesKey;
                oldCount = _focusSlot == -1 ? oldSeriesCount : oldFocusedCount;
                count = _focusSlot == -1 ? seriesCount : focusedCount;
            }
            if ((oldCount == 0) == (count == 0))
            {
                return false;
            }

            if (render)
            {
                PaintSelection(key, count == 0 ? -1 : 1);
            }
            return true;
        }

        // 겹치는 5×5 강조 표시를 참조 개수로 관리한다. 한 버킷 해제 시 이웃 버킷을 지우지 않는다.
        private void PaintSelection(int key, int pixelDelta)
        {
            ChartSelectionRaster.Paint(_selectionSurface.Pixels, _coverage, Width, Height, key, pixelDelta);

        }

        private void PublishSelection()
        {
            _selectionSurface.Publish();
            _selectionNeedsPublish = false;
            SelectionBuilds++;
            OnPropertyChanged(nameof(SelectionImage));
            OnPropertyChanged(nameof(SelectionBuilds));
        }

        public int[] Hit(double x, double y, double endX, double endY) => !CanHit ? Array.Empty<int>() : IsGroupComparison
            ? new GroupComparisonLayout(_index.Groups).Hit(x, y, endX, endY)
            : IsHistogram ? new HistogramLayout(_index.Histogram).Hit(x, y, endX, endY)
            : IsSpatialSeries ? _spatialSeries.Hit(x, y, endX, endY, _focusSlot, _visibleGroups)
            : IsGroupSeries ? _index.GroupSeries.Hit(x, y, endX, endY, _focusSlot, _visibleGroups)
            : _index.Hit(x, y, endX, endY);

        private void DrawHistogramBar(RasterSurface bitmap, int slot, int count, int color)
        {
            if (count == 0) return;
            var layout = new HistogramLayout(_index.Histogram);
            int left = layout.BarLeft(slot), right = layout.BarRight(slot);
            for (int y = layout.BarTop(count); y < HistogramLayout.Baseline; y++)
                Array.Fill(bitmap.Pixels, color, y * Width + left, right - left);
        }

        private static RasterSurface NewBitmap() => new RasterSurface(Width, Height);

        private static void DrawLine(RasterSurface bitmap, int x0, int y0, int x1, int y1, int color)
        {
            int dx = Math.Abs(x1 - x0), sx = x0 < x1 ? 1 : -1;
            int dy = -Math.Abs(y1 - y0), sy = y0 < y1 ? 1 : -1;
            int error = dx + dy;
            while (true)
            {
                if (x0 >= 0 && x0 < Width && y0 >= 0 && y0 < Height)
                    bitmap.Pixels[y0 * Width + x0] = color;
                if (x0 == x1 && y0 == y1) break;
                int twice = 2 * error;
                if (twice >= dy) { error += dy; x0 += sx; }
                if (twice <= dx) { error += dx; y0 += sy; }
            }
        }

        private static void Draw(RasterSurface bitmap, int key, int radius, int color)
        {
            int cx = key % Width, cy = key / Width;
            int left = Math.Max(0, cx - radius), right = Math.Min(Width - 1, cx + radius);
            int bottom = Math.Min(Height - 1, cy + radius);
            var pixels = bitmap.Pixels;
            for (int y = Math.Max(0, cy - radius); y <= bottom; y++)
            {
                int offset = y * Width + left, end = y * Width + right;
                for (; offset <= end; offset++) pixels[offset] = color;
            }
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }
            _disposed = true;
            CancelSpatialPreparation();
            ReleaseSpatialProjection();
            _index = new DistributionIndex();
            _selectedCounts = Array.Empty<int>();
            _histogramSelectedCounts = Array.Empty<int>();
            _groupSelectedCounts = Array.Empty<int>();
            _seriesSelectedCounts = Array.Empty<int>();
            _selectedMembers = Array.Empty<BitArray>();
            _focusedSeriesCounts = null;
            _focusChoices = new[] { AllGroups };
            _customFocusChoices = Array.Empty<string>();
            _visibleGroups = null;
            _focusSlot = -1;
            _visibleCount = 0;
            foreach (var entry in _seriesLegend) entry.Detach();
            _groupLabels = Array.Empty<string>();
            _seriesLegend = Array.Empty<SeriesLegendEntry>();
            GroupStatistics = string.Empty;
            _coverage = null;
            _baseSurface?.Dispose();
            _baseSurface = null;
            _selectionSurface?.Dispose();
            _selectionSurface = null;
        }
        #endregion
    }
}
