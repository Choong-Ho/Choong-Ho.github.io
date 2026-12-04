using System.Windows;

namespace IndependentDemo.Foundation
{
    public sealed class DialogWindowService : IDialogWindow
    {
        public MessageBoxResult ShowDialog(Window owner, string title, MessageBoxButton buttons,
            DialogBaseViewModel model, ResizeMode mode = ResizeMode.NoResize)
        {
            // 호출자가 ViewModel을 소유하고 서비스가 모달 View를 관리한다. 종료 경로에서 참조를 해제한다.
            var window = new DialogWindow(model, title, buttons)
            {
                Owner = owner,
                ResizeMode = mode
            };
            try
            {
                window.ShowDialog();
                if (window.Result != MessageBoxResult.OK &&
                    window.Result != MessageBoxResult.Yes &&
                    model.CancelCommand?.CanExecute(null) == true)
                {
                    model.CancelCommand.Execute(null);
                }
                return window.Result;
            }
            finally
            {
                window.ReleaseView();
            }
        }
    }
}
