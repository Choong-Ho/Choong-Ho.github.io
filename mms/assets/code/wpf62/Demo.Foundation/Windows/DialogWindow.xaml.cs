using System;
using System.Windows.Input;
using System.Windows;

namespace IndependentDemo.Foundation
{
    public sealed partial class DialogWindow : CWindow
    {
        #region Fields
        private readonly ICommand _confirm;
        private readonly MessageBoxButton _buttons;
        #endregion

        #region Properties
        public MessageBoxResult Result { get; private set; } = MessageBoxResult.Cancel;

        public string AcceptText => _buttons == MessageBoxButton.YesNo ? "Yes" : "OK";

        public string CancelText => _buttons == MessageBoxButton.YesNo ? "No" : "Cancel";
        #endregion

        #region Commands
        public static readonly RoutedUICommand AcceptCommand =
            new RoutedUICommand("Confirm", nameof(AcceptCommand), typeof(DialogWindow));
        public static readonly RoutedUICommand CancelWindowCommand =
            new RoutedUICommand("Cancel", nameof(CancelWindowCommand), typeof(DialogWindow));
        #endregion

        #region Constructors
        public DialogWindow(DialogBaseViewModel model, string title, MessageBoxButton buttons)
        {
            if (model == null)
            {
                throw new ArgumentNullException(nameof(model));
            }
            _buttons = buttons;
            _confirm = model.ConfirmCommand ?? throw new InvalidOperationException("ConfirmCommand is required.");
            InitializeComponent();

            Title = title ?? model.Title;
            DataContext = model;

            // 실제 업무 View만 런타임에 선택하고, 화면 배치와 바인딩은 XAML에 둔다.
            var view = Activator.CreateInstance(model.ViewType) as FrameworkElement
                ?? throw new InvalidOperationException("Dialog ViewType must be a FrameworkElement.");
            BodyHost.Content = view;
            _confirm.CanExecuteChanged += ConfirmCanExecuteChanged;
        }
        #endregion

        #region Methods
        private void ConfirmCanExecuteChanged(object sender, EventArgs e)
        {
            CommandManager.InvalidateRequerySuggested();
        }

        private void CanAccept(object sender, CanExecuteRoutedEventArgs e)
        {
            e.CanExecute = _confirm != null && _confirm.CanExecute(null);
            e.Handled = true;
        }

        private void Accept(object sender, ExecutedRoutedEventArgs e)
        {
            if (!_confirm.CanExecute(null))
            {
                return;
            }

            _confirm.Execute(null);
            Result = _buttons == MessageBoxButton.YesNo ? MessageBoxResult.Yes : MessageBoxResult.OK;
            Close();
            e.Handled = true;
        }

        private void Cancel(object sender, ExecutedRoutedEventArgs e)
        {
            Result = _buttons == MessageBoxButton.YesNo ? MessageBoxResult.No : MessageBoxResult.Cancel;
            Close();
        }

        protected override void OnClosed(EventArgs e)
        {
            _confirm.CanExecuteChanged -= ConfirmCanExecuteChanged;
            base.OnClosed(e);
        }

        internal void ReleaseView()
        {
            _confirm.CanExecuteChanged -= ConfirmCanExecuteChanged;
            BodyHost.Content = null;
            DataContext = null;
        }
        #endregion
    }
}
