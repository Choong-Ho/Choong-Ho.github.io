using MmsWebLab;
using IndependentDemo.Imaging;
using System;
using System.Linq;
using System.Windows.Input;
using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    public sealed class DetailedMeasureViewModel : AnalysisPanelViewModel
    {
        #region Fields
        private AnalysisState _state;
        private readonly string _mean;
        private Measurement _anchor;
        #endregion
        #region Properties
        public Measurement[] Rows => _state?.DetailRows ?? Array.Empty<Measurement>();

        private MeasureDataList _items;
        public MeasureDataList Items
        {
            get => _items;
            private set => SetPropertyChanged(ref _items, value);
        }

        public string SortOrderText => Items == null ? string.Empty : $"정렬: {(Items.SortColumn == MeasurementSortColumn.ImageId ? "Image ID" : Items.SortColumn.ToString())} {(Items.Descending ? "↓" : "↑")}";

        public string SummaryText => _state == null ? string.Empty : $"전체 {Rows.Length:N0} | 선택 {_state.SelectionCount:N0} | 제외 {_state.ExclusionCount:N0} | 평균 {_mean}";
        #endregion
        #region Commands
        private ICommand _sortCommand;
        public ICommand SortCommand => _sortCommand ??= CreateCommand<string>(Sort);

        private ICommand _keyInputCommand;
        public ICommand KeyInputCommand => _keyInputCommand ??= CreateCommand<ListNavigation>(HandleKeyInput);

        private ICommand _toggleRowCommand;
        public ICommand ToggleRowCommand => _toggleRowCommand ??= CreateCommand<MeasureDataInfo>(item => SelectRow(item, SelectionModifiers.Toggle));

        private ICommand _rowInputCommand;
        public ICommand RowInputCommand => _rowInputCommand ??= CreateCommand<(MeasureDataInfo Item, SelectionModifiers Modifiers, int ClickCount)>(request => SelectRow(request.Item, request.Modifiers));
        #endregion
        #region Constructors
        public DetailedMeasureViewModel(string parent, AnalysisState state, MeasureDataList items, ReportMessageBus bus) : base(parent, typeof(DetailPanelView), "Details", bus)
        {
            _state = state;
            Items = items;
            _mean = Rows.Length == 0 ? "—" : Rows.Average(row => row.CD).ToString("F3");
        }
        #endregion
        #region Methods
        private void Sort(string column)
        {
            if (Items != null && Enum.TryParse(column, out MeasurementSortColumn sort))
            {
                Items = Items.Sort(sort);
                OnPropertyChanged(nameof(SortOrderText));
            }
        }

        private void SelectRow(MeasureDataInfo item, SelectionModifiers modifiers)
        {
            if (item == null || Items == null)
            {
                return;
            }

            var order = Items.Order;
            int index = order.IndexOf(item.Data);
            if (index < 0)
            {
                return;
            }

            int anchor = order.IndexOf(_anchor);
            bool extend = modifiers.HasFlag(SelectionModifiers.Extend) && anchor >= 0;
            if (!extend)
            {
                _anchor = item.Data;
                anchor = index;
            }

            SelectOrderedRange(order, Math.Min(anchor, index), Math.Max(anchor, index), modifiers.HasFlag(SelectionModifiers.Toggle));
        }

        internal void RefreshSummary() => OnPropertyChanged(nameof(SummaryText));

        private void HandleKeyInput(ListNavigation action)
        {
            if (IsDisposed)
            {
                return;
            }

            switch (action)
            {
                case ListNavigation.SelectAll:
                    SelectAll();
                    break;
                case ListNavigation.Clear:
                    _state.Clear();
                    break;
            }
        }

        private void SelectAll()
        {
            SelectEntireReport();
        }

        protected override void DisposeManagedObjects()
        {
            _anchor = null;
            Items = null;
            _state = null;
        }
        #endregion
    }
}
