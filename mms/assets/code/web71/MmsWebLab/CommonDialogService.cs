using System;
using System.Windows.Controls;
using IndependentDemo.Foundation;
using IndependentDemo.Desktop;

namespace MmsWebLab
{
    public sealed class CommonDialogService : IDialogService
    {
        #region Fields
        private readonly OwnedChildWindow _owner = new OwnedChildWindow();
        #endregion

        #region Methods
        public void Show<T>(T model, Action<T> confirm, double width = 400, double height = 360) where T : DialogBaseViewModel
        {
            UserControl view;
            ChildWindow window;
            try
            {
                _owner.Close();
                view = model switch
                {
                    ConfirmationDialogViewModel confirmation when confirmation.ViewType == typeof(ConfirmationDialogView) =>
                        new ConfirmationDialogView(),
                    MapOptionsDialogViewModel options when options.ViewType == typeof(MapOptionsDialogView) =>
                        new MapOptionsDialogView(),
                    _ => throw new InvalidOperationException("Unregistered dialog view.")
                };
                view.DataContext = model;
                window = new ChildWindow
                {
                    Title = model.Title,
                    Width = width,
                    Height = height,
                    IsModal = true,
                    Content = view
                };
            }
            catch (Exception error)
            {
                try
                {
                    model.Dispose();
                }
                catch (Exception cleanup)
                {
                    throw new AggregateException(error, cleanup);
                }

                throw;
            }

            // Command 실행 중 자신을 해제하지 않도록 창 닫기는 Dispatcher에 양보한다.
            Action close = () => System.Windows.Threading.Dispatcher.CurrentDispatcher.BeginInvoke(new Action(window.Close));
            model.CloseRequested += close;
            _owner.Show(window, model, () =>
            {
                model.CloseRequested -= close;
                view.DataContext = null;
            }, () => confirm(model));
        }

        public void Dispose()
        {
            _owner.Dispose();
        }
        #endregion
    }
}
