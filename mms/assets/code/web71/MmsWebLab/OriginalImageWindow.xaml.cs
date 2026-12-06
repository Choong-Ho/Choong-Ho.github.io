using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;

namespace MmsWebLab
{
    public partial class OriginalImageWindow : ChildWindow
    {
        #region Fields
        private BrowserWindowInput _input;
        #endregion

        #region Dependency Properties
        public static readonly DependencyProperty NavigationCommandProperty = DependencyProperty.RegisterAttached(
            "NavigationCommand", typeof(ICommand), typeof(OriginalImageWindow), new PropertyMetadata(null));

        public static ICommand GetNavigationCommand(DependencyObject element) => (ICommand)element.GetValue(NavigationCommandProperty);

        public static void SetNavigationCommand(DependencyObject element, ICommand value) => element.SetValue(NavigationCommandProperty, value);
        #endregion

        #region Constructors
        public OriginalImageWindow()
        {
            InitializeComponent();
            ReportLifetimeDiagnostics.Track("OriginalWindow", this);
        }
        #endregion

        #region Methods
        private void OnContentLoaded(object sender, RoutedEventArgs e)
        {
            _input ??= new BrowserWindowInput(WindowContent, OnBrowserKey);
        }

        private void OnContentUnloaded(object sender, RoutedEventArgs e) => DetachInput();

        internal void DetachInput()
        {
            var input = _input;
            _input = null;
            input?.Dispose();
        }

        private void OnImageEnter(object sender, MouseEventArgs args) => SetNavigationVisibility(Visibility.Visible);

        private void OnImageLeave(object sender, MouseEventArgs args) => SetNavigationVisibility(Visibility.Collapsed);

        private void SetNavigationVisibility(Visibility visibility)
        {
            PreviousButton.Visibility = visibility;
            NextButton.Visibility = visibility;
        }

        private void CloseClick(object sender, RoutedEventArgs args) => Close();

        private void OnBrowserKey(string key)
        {
            if (_input == null)
            {
                return;
            }

            if (key == "Escape")
            {
                // JS 콜백 실행 스택에서 해당 콜백 자체를 해제하지 않는다.
                Dispatcher.BeginInvoke(() =>
                {
                    if (_input != null)
                    {
                        Close();
                    }
                });
                return;
            }

            int delta = key == "ArrowLeft" ? -1 : key == "ArrowRight" ? 1 : 0;
            var command = GetNavigationCommand(this);
            if (delta != 0 && command?.CanExecute(delta) == true)
            {
                command.Execute(delta);
            }
        }
        #endregion
    }
}
