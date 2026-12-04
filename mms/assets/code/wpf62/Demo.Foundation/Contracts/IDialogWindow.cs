using System.Windows;

namespace IndependentDemo.Foundation
{
    public interface IDialogWindow
    {
        MessageBoxResult ShowDialog(Window owner, string title, MessageBoxButton buttons,
            DialogBaseViewModel model, ResizeMode mode = ResizeMode.NoResize);
    }
}
