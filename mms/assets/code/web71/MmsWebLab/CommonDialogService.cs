using System;
using System.Windows.Controls;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    public sealed class CommonDialogService : IDisposable
    {
        private ChildWindow _window;

        public void Show<T>(T model, Action<T> confirm)
            where T : DialogBaseViewModel
        {
            _window?.Close();
            var view = (UserControl)Activator.CreateInstance(model.ViewType);
            view.DataContext = model;
            var window = new ChildWindow
            {
                Title = model.Title,
                Width = 400,
                Height = 360,
                Content = view
            };
            _window = window;
            Action close = () => System.Windows.Threading.Dispatcher.CurrentDispatcher.BeginInvoke(new Action(window.Close));
            model.CloseRequested += close;
            window.Closed += (sender, args) =>
            {
                model.CloseRequested -= close;
                if (ReferenceEquals(_window, window))
                {
                    _window = null;
                }

                try
                {
                    confirm(model);
                }
                finally
                {
                    view.DataContext = null;
                    window.Content = null;
                    model.Dispose();
                }
            };
            window.Show();
        }

        public void Dispose()
        {
            _window?.Close();
            _window = null;
        }
    }
}
