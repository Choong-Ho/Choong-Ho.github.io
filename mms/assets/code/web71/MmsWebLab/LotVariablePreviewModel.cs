using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices;
using System.Threading.Tasks;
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
        private readonly PreviewMapCache _cache = new PreviewMapCache(12);
        private bool _statusQueued;
        private Task _statusTask;
        private bool _active = true;
        private readonly HashSet<Preview> _realized = new HashSet<Preview>();
        private double _minimum = 27, _maximum = 35;
        private ColorRangeInput _editedRange = ColorRangeInput.Parse("27", "35");
        #endregion

        #region Properties
        public LotStandardDataFinderViewModel[] Finders
        {
            get;
        }

        private Preview[] _previews = Array.Empty<Preview>();
        public Preview[] Previews
        {
            get => _previews;
            private set => SetPropertyChanged(ref _previews, value);
        }

        public string PreviewStatus => $"검색 {Previews.Length:N0} / 생성 {_cache.Created:N0} / 캐시 {_cache.Count}" +
            $" / 보간 {_cache.Maps.Sum(map => map.FieldBuilds)} / 색상 {_cache.Maps.Sum(map => map.ColorBuilds)}" +
            $" / 표시 {_cache.VisibleCount} / 완료 {_cache.VisibleReady} / 계산 {_cache.VisiblePending} / 실패 {_cache.VisibleFailed}" +
            $" / 비가시 예상 {_cache.IdleBytes / 1024:N0}/{_cache.IdleByteBudget / 1024:N0} KiB" +
            $" / 표시 예상 {_cache.VisibleBytes / 1024:N0} KiB";

        // 첫 게시 결과가 있어야 분석 준비 완료라고 보고한다. 화면 크기만으로 판정하지 않는다.
        public string PreviewState => Previews.Length == 0 ? "empty" :
            _cache.VisibleReady > 0 ? "ready" :
            _cache.VisibleCount > 0 && _cache.VisiblePending == 0 && _cache.VisibleFailed > 0 ? "failed" : "pending";

        public string[] Palettes
        {
            get;
        } = new[]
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
                foreach (var map in _cache.VisibleMaps.ToArray())
                {
                    map.Options.Palette = value;
                }

                QueueStatusUpdate();
            }
        }

        private string _minimumText = "27";
        public string MinimumText
        {
            get => _minimumText;
            set => SetRangeText(ref _minimumText, value);
        }

        private string _maximumText = "35";
        public string MaximumText
        {
            get => _maximumText;
            set => SetRangeText(ref _maximumText, value);
        }

        public double AppliedMinimum => _minimum;

        public double AppliedMaximum => _maximum;

        public string RangeError => _editedRange.Error;
        public bool CanApplyRange => _editedRange.IsValid &&
            (_editedRange.Minimum != _minimum || _editedRange.Maximum != _maximum);
        #endregion

        #region Commands
        private ICommand _searchCommand;
        public ICommand SearchCommand => _searchCommand ??= CreateCommand(Search);

        private ICommand _itemAppliedCommand;
        public ICommand ItemAppliedCommand => _itemAppliedCommand ??= CreateCommand<Preview>(ApplyPreview);

        private ICommand _itemReleasedCommand;
        public ICommand ItemReleasedCommand => _itemReleasedCommand ??= CreateCommand<Preview>(ReleasePreview);

        private ICommand _openReportCommand;
        public ICommand OpenReportCommand => _openReportCommand ??= CreateCommand<PreviewMetadata>(OpenReport);

        private ICommand _applyRangeCommand;
        public ICommand ApplyRangeCommand => _applyRangeCommand ??= CreateCommand(ApplyRange, ObserveAvailability(nameof(CanApplyRange), () => CanApplyRange));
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
            var filters = Finders.Select(finder => finder.GetSearchDatas())
                .Select(values => values == null ? null : new HashSet<string>(values))
                .ToArray();
            var previous = Previews;
            var remaining = previous.ToDictionary(preview => preview.Metadata.Key);
            var result = new List<Preview>(previous.Length);
            bool changed = false;

            foreach (var metadata in _metadata)
            {
                if (!Matches(metadata, filters))
                {
                    continue;
                }
                if (!remaining.Remove(metadata.Key, out var preview))
                {
                    preview = new Preview(metadata, () => Acquire(_cache, metadata), () => Release(_cache, metadata.Key), OpenReportCommand);
                    changed = true;
                }
                if (result.Count >= previous.Length || !ReferenceEquals(previous[result.Count], preview))
                {
                    changed = true;
                }
                result.Add(preview);
            }
            if (!changed && remaining.Count == 0)
            {
                return;
            }
            Previews = result.ToArray();
            foreach (var preview in remaining.Values)
            {
                _realized.Remove(preview);
                preview.Dispose();
            }
            QueueStatusUpdate();
        }

        // 화면 실체화와 계산 완료가 연속 발생해도 한 프레임에 한 번만 통계를 갱신한다.
        private void QueueStatusUpdate()
        {
            if (_statusQueued || IsDisposed)
            {
                return;
            }
            _statusQueued = true;
            _statusTask = PublishStatusAsync();
        }

        private async Task PublishStatusAsync()
        {
            await Task.Delay(16);
            _statusQueued = false;
            _statusTask = null;
            if (!IsDisposed)
            {
                OnPropertyChanged(nameof(PreviewStatus));
                OnPropertyChanged(nameof(PreviewState));
            }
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

        private void ApplyPreview(Preview preview)
        {
            _realized.Add(preview);
            if (_active)
            {
                preview.SetView();
            }
        }

        private void ReleasePreview(Preview preview)
        {
            _realized.Remove(preview);
            preview.ReleaseView();
        }

        public void SetActive(bool active)
        {
            if (IsDisposed || _active == active)
            {
                return;
            }
            _active = active;
            foreach (var preview in _realized)
            {
                if (active)
                {
                    preview.SetView();
                }
                else
                {
                    preview.ReleaseView();
                }
            }
        }

        private WaferMapViewModel Acquire(PreviewMapCache cache, PreviewMetadata metadata)
        {
            var map = cache.Acquire(
                metadata.Key,
                () =>
                {
                    var created = new WaferMapViewModel(isPreview: true);
                    created.PreparePreview(Palette, _minimum, _maximum);
                    return created;
                },
                (created, token) => created.BuildPreviewAsync(metadata.Count, metadata.Seed, token),
                () =>
                {
                    if (!IsDisposed && ReferenceEquals(_cache, cache))
                    {
                        QueueStatusUpdate();
                    }
                });
            // 비가시 캐시에는 최신 옵션 적용을 지연한다. 재사용 시 값은 현재 설정과 일치한다.
            map.Options.Palette = Palette;
            map.Colorize(_minimum, _maximum);
            QueueStatusUpdate();
            return map;
        }

        private void Release(PreviewMapCache cache, string key)
        {
            cache.Release(key);
            QueueStatusUpdate();
        }

        private void SetRangeText(ref string field, string value, [CallerMemberName] string propertyName = null)
        {
            if (field == value) return;
            bool wasApplicable = CanApplyRange;
            string previousError = RangeError;
            field = value;
            _editedRange = ColorRangeInput.Parse(MinimumText, MaximumText);
            ResourceCleanup.RunAll(
                () => OnPropertyChanged(propertyName),
                () => { if (previousError != RangeError) OnPropertyChanged(nameof(RangeError)); },
                () => { if (wasApplicable != CanApplyRange) OnPropertyChanged(nameof(CanApplyRange)); });
        }

        private void ApplyRange()
        {
            if (!CanApplyRange) return;
            // Commit the already validated numeric values; do not rebuild for equivalent text edits.
            _minimum = _editedRange.Minimum;
            _maximum = _editedRange.Maximum;
            ResourceCleanup.RunAll(
                () => OnPropertyChanged(nameof(AppliedMinimum)),
                () => OnPropertyChanged(nameof(AppliedMaximum)),
                () => OnPropertyChanged(nameof(CanApplyRange)),
                () =>
                {
                    foreach (var map in _cache.VisibleMaps.ToArray())
                        map.Colorize(_minimum, _maximum);
                },
                QueueStatusUpdate);
        }

        public async Task CloseAsync()
        {
            var jobs = new Task[Finders.Length + 2];
            jobs[Finders.Length] = _statusTask ?? Task.CompletedTask;
            for (int i = 0; i < Finders.Length; i++)
            {
                jobs[i] = Finders[i].CloseAsync();
            }
            try
            {
                Dispose();
            }
            finally
            {
                jobs[jobs.Length - 1] = _cache.CloseAsync();
                await Task.WhenAll(jobs);
            }
        }

        protected override void DisposeManagedObjects()
        {
            foreach (var preview in Previews)
            {
                preview.Dispose();
            }

            _realized.Clear();
            _cache.Dispose();
            Previews = Array.Empty<Preview>();
        }
        #endregion
    }
}
