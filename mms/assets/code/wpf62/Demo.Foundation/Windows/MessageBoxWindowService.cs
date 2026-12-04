using System;
using System.Windows;

namespace IndependentDemo.Foundation
{
    public sealed class MessageBoxWindowService : IMessageBoxWindow
    {
        public MessageBoxResult ShowQuestion(string text, MessageBoxButton buttons = MessageBoxButton.YesNo,
            MessageBoxResult defaultResult = MessageBoxResult.No)
        {
            if (buttons != MessageBoxButton.YesNo) throw new NotSupportedException("Demo supports YesNo questions.");
            var window = new MessageBoxWindow(text, defaultResult)
            {
                Owner = Application.Current.MainWindow,
                ResizeMode = ResizeMode.NoResize
            };
            window.ShowDialog();
            return window.Result;
        }
    }
}
