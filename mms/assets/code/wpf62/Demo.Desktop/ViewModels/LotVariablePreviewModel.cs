using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Input;
using IndependentDemo.Controls;
using IndependentDemo.Foundation;
using IndependentDemo.Search;

namespace IndependentDemo.Desktop
{
    public sealed class LotVariablePreviewModel : BaseViewModel
    {
        #region Fields
        private static readonly string[] Fields =
        {
            "LOT", "DEVICE", "STEP", "EQUIP", "VARIABLE", "PPID"
        };

        private readonly Action<PreviewMetadata> _openReport;
        private readonly Action<Exception> _onError;

        private readonly PreviewMetadata[] _metadata = Enumerable.Range(0, 720)
            .Select(index => new PreviewMetadata(index))
            .ToArray();
        #endregion

        #region Properties
        public StandardDataFinderViewModel[] Finders { get; }

        private Preview[] _previews = Array.Empty<Preview>();
        public Preview[] Previews
        {
            get => _previews;
            private set => SetPropertyChanged(ref _previews, value);
        }

        private int _createdMaps;
        public int CreatedMaps
        {
            get => _createdMaps;
            private set
            {
                if (_createdMaps == value)
                {
                    return;
                }

                SetPropertyChanged(ref _createdMaps, value);
                OnPropertyChanged(nameof(MetricsText));
            }
        }

        public string MetricsText => $"Metadata {Previews.Length:N0} | Created maps {CreatedMaps:N0}";
        #endregion

        #region Commands
        private ICommand _searchCommand;
        public ICommand SearchCommand
            => _searchCommand ?? (_searchCommand = CreateCommand(Search, onError: OnOperationFailed));

        private ICommand _itemLoadedCommand;
        public ICommand ItemLoadedCommand
            => _itemLoadedCommand ?? (_itemLoadedCommand = CreateCommand<ImageListBoxRoutedEventArgs>(ItemLoaded, onError: OnOperationFailed));

        private ICommand _openReportCommand;
        public ICommand OpenReportCommand
            => _openReportCommand ?? (_openReportCommand = CreateCommand<PreviewMetadata>(OpenReport, onError: OnOperationFailed));
        #endregion

        #region Constructors
        public LotVariablePreviewModel(Action<PreviewMetadata> openReport, Action<Exception> onError)
        {
            _openReport = openReport ?? throw new ArgumentNullException(nameof(openReport));
            _onError = onError ?? throw new ArgumentNullException(nameof(onError));
            Finders = Fields.Select((field, index) =>
                new LotStandardDataFinderViewModel(
                    CurrentGUID,
                    field,
                    _metadata.Select(metadata => metadata.Values[index])))
                .ToArray();

            foreach (var finder in Finders)
            {
                Subscriptions.Add(finder);
            }
        }
        #endregion

        #region Methods
        public void Search()
        {
            // 새 메타데이터를 먼저 구성하고 목록을 교체한 뒤 기존 맵을 해제한다.
            var filters = Finders.Select(f => f.GetSearchDatas())
                .Select(a => a == null ? null : new HashSet<string>(a)).ToArray();
            // 조건 집합은 한 번 구성하고 각 메타데이터의 일치 여부만 검사한다.
            // LINQ 중첩 열거자를 항목마다 만들지 않고 첫 불일치에서 종료한다.
            var next = _metadata.Where(metadata => Matches(metadata, filters))
                                .Select(metadata => new Preview(metadata))
                                .ToArray();
            var previous = Previews;
            CreatedMaps = 0;
            Previews = next;
            OnPropertyChanged(nameof(MetricsText));
            foreach (var preview in previous)
            {
                preview.Dispose();
            }
        }

        private static bool Matches(PreviewMetadata metadata, HashSet<string>[] filters)
        {
            for (int i = 0; i < filters.Length; i++)
            {
                var filter = filters[i];
                if (filter != null && !filter.Contains(metadata.Values[i]))
                {
                    return false;
                }
            }

            return true;
        }

        private void ItemLoaded(ImageListBoxRoutedEventArgs args)
        {
            if (args?.Data is Preview preview)
            {
                Applied(preview);
            }
        }

        private void OpenReport(PreviewMetadata data)
        {
            if (data != null)
            {
                _openReport(data);
            }
        }

        private void OnOperationFailed(Exception error) => _onError(error);

        private void Applied(Preview preview)
        {
            if (preview != null && preview.SetView())
            {
                CreatedMaps++;
            }
        }

        protected override void DisposeManagedObjects()
        {
            foreach (var preview in Previews)
            {
                preview.Dispose();
            }

            Previews = Array.Empty<Preview>();
        }
        #endregion
    }
}
