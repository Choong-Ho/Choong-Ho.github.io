using IndependentDemo.Core;
using System.Windows.Controls;
using System.Windows;
using System.Windows.Input;
using System.Windows.Data;

namespace MmsWebLab
{
    public partial class DetailPanelView : UserControl
    {
        #region Properties
        public static readonly DependencyProperty InputCommandProperty = DependencyProperty.Register(
            nameof(InputCommand), typeof(ICommand), typeof(DetailPanelView), new PropertyMetadata(null));

        public ICommand InputCommand
        {
            get => (ICommand)GetValue(InputCommandProperty);
            set => SetValue(InputCommandProperty, value);
        }
        #endregion

        #region Constructors
        public DetailPanelView()
        {
            InitializeComponent();
            VisualLifetimeProbe.Track("DetailPanelView", this);
            SetBinding(InputCommandProperty, new Binding("KeyInputCommand") { Mode = BindingMode.OneWay });
        }
        #endregion

        #region Methods
        private void PreviousPageClick(object sender, RoutedEventArgs args) => Details.PreviousPage();

        private void NextPageClick(object sender, RoutedEventArgs args) => Details.NextPage();

        private void OnDetailKeyDown(object sender, KeyEventArgs e)
        {
            ListNavigation? action = e.Key == Key.Escape ? ListNavigation.Clear :
                e.Key == Key.A && Keyboard.Modifiers.HasFlag(ModifierKeys.Control) ? ListNavigation.SelectAll : null;
            if (action.HasValue && InputCommand?.CanExecute(action.Value) == true)
            {
                e.Handled = true;
                InputCommand.Execute(action.Value);
            }
        }
        #endregion
    }
}
