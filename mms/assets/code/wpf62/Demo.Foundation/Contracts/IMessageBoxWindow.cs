using System.Windows;

namespace IndependentDemo.Foundation
{
    public interface IMessageBoxWindow
    {
        MessageBoxResult ShowQuestion(string text, MessageBoxButton buttons = MessageBoxButton.YesNo,
            MessageBoxResult defaultResult = MessageBoxResult.No);
    }
}
