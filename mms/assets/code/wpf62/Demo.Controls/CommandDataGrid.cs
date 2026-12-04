using System.Windows.Controls;
using System.Windows.Input;
using System.Windows;

namespace IndependentDemo.Controls
{
    // 외부 선택을 화면에 적용할 때 사용자 입력 Command가 다시 실행되지 않도록 한다.
    public sealed class CommandDataGrid : DataGrid
    {
        #region DependencyProperties
        public static readonly DependencyProperty SelectionCommandProperty = DependencyProperty.Register(
            nameof(SelectionCommand), typeof(ICommand), typeof(CommandDataGrid));
        public ICommand SelectionCommand
        {
            get => (ICommand)GetValue(SelectionCommandProperty);
            set => SetValue(SelectionCommandProperty, value);
        }
        #endregion

        #region Properties
        public bool IsInputActive { get; set; }

        public bool IsApplyingSelection { get; set; }
        #endregion

        #region Methods
        protected override void OnSelectionChanged(SelectionChangedEventArgs e)
        {
            base.OnSelectionChanged(e);
            if (!IsInputActive || IsApplyingSelection)
            {
                return;
            }

            var command = SelectionCommand;
            if (command?.CanExecute(SelectedItems) == true)
            {
                command.Execute(SelectedItems);
            }
        }
        #endregion
    }
}
