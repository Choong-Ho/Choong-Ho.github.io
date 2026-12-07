using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interactivity;
using System.Windows.Media;
using IndependentDemo.Core;

namespace MmsWebLab
{
    public enum PointerGestureStart { Ignore, Capture }

    // The host interprets coordinates and modifiers. The behavior alone owns mouse capture.
    public interface IPointerGestureTarget
    {
        PointerGestureStart BeginGesture(Point position, ModifierKeys modifiers);
        void MoveGesture(Point position);
        void CompleteGesture(Point position, PointerGestureKind kind);
        void CancelGesture();
    }

    public interface IPointerWheelTarget
    {
        bool WheelGesture(Point position, ModifierKeys modifiers, int delta);
    }

    public sealed class PointerGestureBehavior : Behavior<FrameworkElement>
    {
        private IPointerGestureTarget _active;
        private bool _listening;
        private readonly PointerGestureSequence _sequence = new PointerGestureSequence();

        public PointerGestureBehavior() => VisualLifetimeProbe.Track("PointerGestureBehavior", this);

        protected override void OnAttached()
        {
            base.OnAttached();
            AssociatedObject.Loaded += OnLoaded;
            AssociatedObject.Unloaded += OnUnloaded;
            if (AssociatedObject.IsLoaded) StartListening();
        }

        protected override void OnDetaching()
        {
            StopListening();
            AssociatedObject.Loaded -= OnLoaded;
            AssociatedObject.Unloaded -= OnUnloaded;
            base.OnDetaching();
        }

        private void OnLoaded(object sender, RoutedEventArgs e) => StartListening();
        private void OnUnloaded(object sender, RoutedEventArgs e) => StopListening();

        private void StartListening()
        {
            if (_listening) return;
            _listening = true;
            AssociatedObject.MouseLeftButtonDown += OnPress;
            AssociatedObject.MouseMove += OnMove;
            AssociatedObject.MouseLeftButtonUp += OnRelease;
            AssociatedObject.LostMouseCapture += OnCaptureLost;
            AssociatedObject.SizeChanged += OnSizeChanged;
            AssociatedObject.MouseWheel += OnWheel;
        }

        private void StopListening()
        {
            if (!_listening) return;
            _listening = false;
            var element = AssociatedObject;
            // Unsubscribe first: ReleaseMouseCapture can synchronously raise LostMouseCapture.
            element.MouseLeftButtonDown -= OnPress;
            element.MouseMove -= OnMove;
            element.MouseLeftButtonUp -= OnRelease;
            element.LostMouseCapture -= OnCaptureLost;
            element.SizeChanged -= OnSizeChanged;
            element.MouseWheel -= OnWheel;
            CancelCore(true);
        }

        private T FindHost<T>() where T : class
        {
            // Do not retain a View after a cached tab unloads. Resolve only on a new input.
            DependencyObject current = AssociatedObject;
            while (current != null)
            {
                if (current is T host) return host;
                current = VisualTreeHelper.GetParent(current);
            }
            return null;
        }

        private void OnPress(object sender, MouseButtonEventArgs e)
        {
            if (_active != null) CancelCore(true);
            var host = FindHost<IPointerGestureTarget>();
            var point = e.GetPosition(AssociatedObject);
            var modifiers = Keyboard.Modifiers;
            if (host == null || host.BeginGesture(point, modifiers) == PointerGestureStart.Ignore)
            {
                _sequence.Cancel();
                return;
            }
            e.Handled = true;
            // Use the same physical input serial as the thumbnail controls; no timer or DOM owner is retained.
            long serial = (long)OpenSilver.Interop.ExecuteJavaScriptGetResult<double>("window.__mmsInputSequence || 0");
            _sequence.Begin(point.X, point.Y, (int)modifiers, e.ClickCount, serial);
            if (AssociatedObject.CaptureMouse()) _active = host;
            else
            {
                _sequence.Cancel();
                host.CancelGesture();
            }
        }

        private void OnMove(object sender, MouseEventArgs e)
        {
            if (_active == null) return;
            var position = e.GetPosition(AssociatedObject);
            _sequence.Move(position.X, position.Y);
            _active.MoveGesture(position);
        }

        private void OnRelease(object sender, MouseButtonEventArgs e)
        {
            var host = _active;
            if (host == null) return;
            var end = e.GetPosition(AssociatedObject);
            e.Handled = true;
            var kind = _sequence.Complete(end.X, end.Y);
            // Release is not cancellation. Remove ownership before the synchronous capture-loss event.
            _active = null;
            try { AssociatedObject.ReleaseMouseCapture(); }
            catch
            {
                _sequence.Cancel();
                host.CancelGesture();
                throw;
            }
            host.CompleteGesture(end, kind);
        }

        private void OnCaptureLost(object sender, MouseEventArgs e)
        {
            if (_active != null) CancelCore(false);
        }
        private void OnSizeChanged(object sender, SizeChangedEventArgs e) => CancelCore(true);
        private void OnWheel(object sender, MouseWheelEventArgs e)
        {
            if (FindHost<IPointerWheelTarget>()?.WheelGesture(e.GetPosition(AssociatedObject), Keyboard.Modifiers, e.Delta) == true)
                e.Handled = true;
        }

        private void CancelCore(bool release)
        {
            var host = _active;
            _active = null;
            _sequence.Cancel();
            if (host == null) return;
            try { if (release) AssociatedObject.ReleaseMouseCapture(); }
            finally { host.CancelGesture(); }
        }

        // Model replacement, camera reset and View unload share the same cancel path.
        public static void Cancel(FrameworkElement element)
        {
            if (element == null) return;
            foreach (var behavior in Interaction.GetBehaviors(element))
                if (behavior is PointerGestureBehavior gesture) gesture.CancelCore(true);
        }

        public static void ShowRegion(Border region, Point start, Point end)
        {
            Canvas.SetLeft(region, Math.Min(start.X, end.X));
            Canvas.SetTop(region, Math.Min(start.Y, end.Y));
            region.Width = Math.Abs(end.X - start.X);
            region.Height = Math.Abs(end.Y - start.Y);
            region.Visibility = Visibility.Visible;
        }
    }
}
