using MmsWebLab;
using IndependentDemo.Imaging;
using System;
using System.Collections;
using System.Linq;
using System.Windows.Input;
using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    public sealed class DetailedMeasureViewModel : AnalysisPanelViewModel
    {
#region Fields
        private readonly AnalysisState _state;
        private readonly string _mean;
#endregion
#region Properties
        public Measurement[] Rows => _state.DetailRows;

        public MeasureDataInfo[] Items { get; }

        public string SummaryText => $"전체 {Rows.Length:N0} | 선택 {_state.SelectionCount:N0} | 제외 {_state.ExclusionCount:N0} | 평균 {_mean}";
#endregion
#region Commands
        private ICommand _keyInputCommand;
        public ICommand KeyInputCommand => _keyInputCommand ??= CreateCommand<KeyEventArgs>(HandleKeyInput);

        private ICommand _selectionChangedCommand;
        public ICommand SelectionChangedCommand => _selectionChangedCommand ?? (_selectionChangedCommand = CreateCommand<IList>(ChangeSelection, onError: OnSelectionFailed));

        private ICommand _selectAllCommand;
        public ICommand SelectAllCommand => _selectAllCommand ?? (_selectAllCommand = CreateCommand(SelectAll, onError: OnSelectionFailed));

        private ICommand _clearCommand;
        public ICommand ClearCommand => _clearCommand ?? (_clearCommand = CreateCommand(_state.Clear, onError: OnSelectionFailed));
#endregion
#region Constructors
        public DetailedMeasureViewModel(string parent, AnalysisState state, MeasureDataInfo[] items) : base(parent, typeof(DetailPanelView), "Details", true)
        {
            _state = state;
            Items = items;
            _mean = Rows.Length == 0 ? "—" : Rows.Average(row => row.CD).ToString("F3");
        }
#endregion
#region Methods
        internal void RefreshSummary() => OnPropertyChanged(nameof(SummaryText));

        private void ChangeSelection(IList selected)
        {
            if (selected == null)
            {
                return;
            }

            var ids = new int[selected.Count];
            for (int index = 0; index < ids.Length; index++)
            {
                ids[index] = ((Measurement)selected[index]).Id;
            }

            Select(ids, false);
        }

        private void OnSelectionFailed(Exception error) => System.Diagnostics.Debug.WriteLine(error);

        private void HandleKeyInput(KeyEventArgs e)
        {
            if (e.Key == Key.A && Keyboard.Modifiers.HasFlag(ModifierKeys.Control))
            {
                SelectAll();
            }
            else if (e.Key == Key.Escape)
            {
                _state.Clear();
            }
            else
            {
                return;
            }

            e.Handled = true;
        }

        private void SelectAll()
        {
            Select(Rows.Select(row => row.Id).ToArray(), false);
        }
#endregion
    }
}
