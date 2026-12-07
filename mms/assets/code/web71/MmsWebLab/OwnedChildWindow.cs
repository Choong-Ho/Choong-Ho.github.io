using System;
using System.Windows;
using IndependentDemo.Core;
using System.Windows.Controls;

namespace MmsWebLab
{
    // 실제 창의 Closed를 관찰하는 유일한 소유자. 업무 VM은 창을 참조하지 않는다.
    internal sealed class OwnedChildWindow : IDisposable
    {
        #region Fields
        private ChildWindow _window;
        private IDisposable _model;
        private Action _detach;
        private Action _completed;
        private bool _disposed;
        #endregion

        #region Methods
        public void Show(ChildWindow window, IDisposable model, Action detach = null, Action completed = null)
        {
            if (_disposed || _window != null)
            {
                ResourceCleanup.RunAll(
                    () => throw new InvalidOperationException("Window owner is unavailable."),
                    () => detach?.Invoke(), () => ClearWindow(window), model.Dispose);
                return;
            }

            _window = window;
            _model = model;
            _detach = detach;
            _completed = completed;
            window.Closed += OnClosed;
            window.LayoutUpdated += OnWindowLayoutUpdated;
            try
            {
                window.Show();
            }
            catch (Exception error)
            {
                try { Release(false); }
                catch (Exception cleanup) { throw new AggregateException(error, cleanup); }
                throw;
            }
        }

        public void Close()
        {
            _window?.Close();
        }

        private void OnWindowLayoutUpdated(object sender, EventArgs args)
        {
            var window = _window;
            if (window?.Content is not FrameworkElement content || !content.IsLoaded || content.ActualHeight <= 0)
            {
                return;
            }

            window.LayoutUpdated -= OnWindowLayoutUpdated;
            if (window is not OriginalImageWindow)
                BrowserViewport.Reveal(content);
        }

        private void OnClosed(object sender, EventArgs args)
        {
            Release(true);
        }

        private void Release(bool completed)
        {
            var window = _window;
            if (window == null)
            {
                return;
            }

            var model = _model;
            var detach = _detach;
            var callback = _completed;
            // 재진입하더라도 동일 창과 모델을 두 번 해제하지 않는다.
            _window = null;
            _model = null;
            _detach = null;
            _completed = null;
            window.Closed -= OnClosed;
            window.LayoutUpdated -= OnWindowLayoutUpdated;
            ResourceCleanup.RunAll(
                () => detach?.Invoke(),
                () =>
                {
                    if (completed && !_disposed)
                    {
                        callback?.Invoke();
                    }
                },
                () => ClearWindow(window),
                model.Dispose);
        }

        private static void ClearWindow(ChildWindow window) =>
            ResourceCleanup.RunAll(() => window.DataContext = null, () => window.Content = null);

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            ResourceCleanup.RunAll(Close, () => Release(false));
        }
        #endregion
    }
}
