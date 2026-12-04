using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Windows.Input;
using IndependentDemo.Core;
using IndependentDemo.Desktop;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    // 검색 조건/미리보기/분석 탭 요청을 독립 ViewModel이 소유한다.
    public sealed class LotVariablePreviewModel : BaseViewModel
    {
#region Fields
        private const double CardWidth = 198;
        private int _columns = 3;
        private static readonly string[] Fields =
        {
            "LOT",
            "DEVICE",
            "STEP",
            "EQUIP",
            "VARIABLE",
            "PPID"
        };
        private readonly PreviewMetadata[] _metadata = Enumerable.Range(0, 720).Select(i => new PreviewMetadata(i)).ToArray();
        private readonly Action<PreviewMetadata> _openReport;
        private PreviewMapCache _cache = new PreviewMapCache(12);
        private int _page;
        private double _minimum = 27, _maximum = 35;
#endregion
#region Properties
        public LotStandardDataFinderViewModel[] Finders { get; }

        private Preview[] _previews = Array.Empty<Preview>();
        public Preview[] Previews { get => _previews; private set => SetPropertyChanged(ref _previews, value); }

        private Preview[][] _previewRows = Array.Empty<Preview[]>();
        public Preview[][] PreviewRows
        {
            get => _previewRows;
            private set => SetPropertyChanged(ref _previewRows, value);
        }

        private Preview[] _previewFocus;
        public Preview[] PreviewFocus
        {
            get => _previewFocus;
            private set => SetPropertyChanged(ref _previewFocus, value);
        }

        public string PreviewStatus => $"검색 {Previews.Length:N0} / 생성 {_cache.Created:N0} / 캐시 {_cache.Count} / 보간 {_cache.Maps.Sum(map => map.FieldBuilds)} / 색상 {_cache.Maps.Sum(map => map.ColorBuilds)}";

        public string[] Palettes { get; } = new[]
        {
            "Thermal",
            "Blue"
        };

        private string _palette = "Thermal";
        public string Palette
        {
            get => _palette;
            set
            {
                if (value == null || _palette == value)
                {
                    return;
                }

                _palette = value;
                OnPropertyChanged();
                foreach (var map in _cache.Maps)
                {
                    map.Options.Palette = value;
                }

                OnPropertyChanged(nameof(PreviewStatus));
            }
        }

        private string _minimumText = "27";
        public string MinimumText { get => _minimumText; set => SetPropertyChanged(ref _minimumText, value); }

        private string _maximumText = "35";
        public string MaximumText { get => _maximumText; set => SetPropertyChanged(ref _maximumText, value); }

        private string _rangeError;
        public string RangeError { get => _rangeError; private set => SetPropertyChanged(ref _rangeError, value); }
#endregion
#region Commands
        private ICommand _searchCommand;
        public ICommand SearchCommand => _searchCommand ??= CreateCommand(Search);

        private ICommand _previousCommand;
        public ICommand PreviousCommand => _previousCommand ??= CreateCommand(() => MovePage(-1));

        private ICommand _nextCommand;
        public ICommand NextCommand => _nextCommand ??= CreateCommand(() => MovePage(1));

        private ICommand _itemAppliedCommand;
        public ICommand ItemAppliedCommand => _itemAppliedCommand ??= CreateCommand<Preview[]>(row =>
        {
            foreach (var preview in row)
            {
                preview.SetView();
            }
        });

        private ICommand _itemReleasedCommand;
        public ICommand ItemReleasedCommand => _itemReleasedCommand ??= CreateCommand<Preview[]>(row =>
        {
            foreach (var preview in row)
            {
                preview.ReleaseView();
            }
        });

        private ICommand _openReportCommand;
        public ICommand OpenReportCommand => _openReportCommand ??= CreateCommand<PreviewMetadata>(OpenReport);

        private ICommand _applyRangeCommand;
        public ICommand ApplyRangeCommand => _applyRangeCommand ??= CreateCommand(ApplyRange);
#endregion
#region Constructors
        public LotVariablePreviewModel(Action<PreviewMetadata> openReport)
        {
            _openReport = openReport;
            Finders = Fields.Select((name, index) => new LotStandardDataFinderViewModel(CurrentGUID, name, _metadata.Select(x => x.Values[index]))).ToArray();
            foreach (var finder in Finders)
            {
                Subscriptions.Add(finder);
            }

            Search();
        }
#endregion
#region Methods
        private void OpenReport(PreviewMetadata metadata)
        {
            if (metadata != null)
            {
                _openReport(metadata);
            }
        }

        public void Search()
        {
            var filters = Finders.Select(x => x.GetSearchDatas()).Select(x => x == null ? null : new HashSet<string>(x)).ToArray();
            var previous = Previews;
            var previousCache = _cache;
            var cache = _cache = new PreviewMapCache(12);
            _page = 0;
            PreviewFocus = null;
            Previews = _metadata.Where(m => Matches(m, filters)).Select(m => new Preview(m, () => Acquire(cache, m), () => Release(cache, m.Key), OpenReportCommand)).ToArray();
            RebuildRows();
            foreach (var preview in previous)
            {
                preview.Dispose();
            }

            previousCache.Dispose();
            OnPropertyChanged(nameof(PreviewStatus));
        }

        private static bool Matches(PreviewMetadata metadata, HashSet<string>[] filters)
        {
            for (int i = 0; i < filters.Length; i++)
            {
                if (filters[i] != null && !filters[i].Contains(metadata.Values[i]))
                {
                    return false;
                }
            }

            return true;
        }

        // 줄바꿈은 뷰포트 폭에 따라 계산하고 가상화 단위는 한 행으로 유지한다.
        public void ResizeViewport(double width)
        {
            if (!double.IsFinite(width) || width <= 0)
            {
                return;
            }

            int columns = Math.Max(1, (int)(width / CardWidth));
            if (columns == _columns)
            {
                return;
            }

            int anchor = _page * _columns;
            _columns = columns;
            _page = anchor / _columns;
            RebuildRows();
        }

        private void RebuildRows()
        {
            PreviewFocus = null;
            PreviewRows = Previews.Chunk(_columns).ToArray();
            if (PreviewRows.Length > 0)
            {
                _page = Math.Min(_page, PreviewRows.Length - 1);
                PreviewFocus = PreviewRows[_page];
            }
        }

        private void MovePage(int offset)
        {
            if (PreviewRows.Length == 0)
            {
                return;
            }

            int next = Math.Max(0, Math.Min(PreviewRows.Length - 1, _page + offset * 2));
            if (next == _page)
            {
                return;
            }

            _page = next;
            PreviewFocus = PreviewRows[_page];
        }

        private WaferMapViewModel Acquire(PreviewMapCache cache, PreviewMetadata metadata)
        {
            var map = cache.Acquire(metadata.Key, () =>
            {
                var created = new WaferMapViewModel(isPreview: true);
                var state = new AnalysisState(metadata.Count, metadata.Seed);
                created.Options.Mode = "CDU";
                created.Options.Palette = Palette;
                created.Build(state.DetailRows.Where(x => x.Lot == 0), _minimum, _maximum);
                return created;
            });
            OnPropertyChanged(nameof(PreviewStatus));
            return map;
        }

        private void Release(PreviewMapCache cache, string key)
        {
            cache.Release(key);
            OnPropertyChanged(nameof(PreviewStatus));
        }

        private void ApplyRange()
        {
            if (!double.TryParse(MinimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out double min) || !double.TryParse(MaximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out double max) || !double.IsFinite(min) || !double.IsFinite(max) || min >= max)
            {
                RangeError = "최소값은 최대값보다 작아야 합니다.";
                return;
            }

            _minimum = min;
            _maximum = max;
            RangeError = null;
            foreach (var map in _cache.Maps)
            {
                map.Colorize(min, max);
            }

            OnPropertyChanged(nameof(PreviewStatus));
        }

        protected override void DisposeManagedObjects()
        {
            foreach (var preview in Previews)
            {
                preview.Dispose();
            }

            _cache.Dispose();
            PreviewRows = Array.Empty<Preview[]>();
            Previews = Array.Empty<Preview>();
        }
#endregion
    }
}
