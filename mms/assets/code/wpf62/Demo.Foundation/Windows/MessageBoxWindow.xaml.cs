using System.Windows.Input;
using System.Windows;

namespace IndependentDemo.Foundation
{
    public sealed partial class MessageBoxWindow : CWindow
    {
        #region Properties
        public MessageBoxResult Result { get; private set; } = MessageBoxResult.No;

        public string Message { get; }

        public bool IsYesDefault { get; }

        public bool IsNoDefault => !IsYesDefault;
        #endregion

        #region Commands
        public static readonly RoutedUICommand YesCommand =
            new RoutedUICommand("Yes", nameof(YesCommand), typeof(MessageBoxWindow));
        public static readonly RoutedUICommand NoCommand =
            new RoutedUICommand("No", nameof(NoCommand), typeof(MessageBoxWindow));
        #endregion

        #region Constructors
        public MessageBoxWindow(string text, MessageBoxResult defaultResult)
        {
            Message = text;
            IsYesDefault = defaultResult == MessageBoxResult.Yes;
            InitializeComponent();
        }
        #endregion

        #region Methods
        private void ChooseYes(object sender, ExecutedRoutedEventArgs e)
        {
            Result = MessageBoxResult.Yes;
            Close();
        }

        private void ChooseNo(object sender, ExecutedRoutedEventArgs e)
        {
            Result = MessageBoxResult.No;
            Close();
        }
        #endregion
    }
}
