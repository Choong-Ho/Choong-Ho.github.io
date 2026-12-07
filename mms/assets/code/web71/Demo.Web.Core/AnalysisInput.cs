using System;

namespace IndependentDemo.Core
{
    [Flags]
    public enum SelectionModifiers
    {
        None = 0,
        Toggle = 1,
        Extend = 2
    }

    // Native click count can span keyboard actions or different controls.
    // Accept a double click only when an uninterrupted pair belongs to this list.
    public sealed class PointerClickSequence
    {
        private bool _pending;
        private int _id;
        private SelectionModifiers _modifiers;
        private long _serial;

        public void Reset() => _pending = false;

        public int Register(int id, SelectionModifiers modifiers, int nativeCount, long serial)
        {
            // OpenSilver 3.3.3 already enforces the native 400ms/<5px interval.
            // A consecutive browser input serial disallows intervening physical
            // input without depending on transient focus and container recycling.
            bool paired = _pending && id == _id && modifiers == _modifiers &&
                nativeCount >= 2 && serial > 0 && _serial > 0 && serial - _serial == 1;
            if (paired)
            {
                Reset();
                return 2;
            }

            _id = id;
            _modifiers = modifiers;
            _serial = serial;
            _pending = true;
            return 1;
        }
    }

    public enum PointerGestureKind { Drag, Click, DoubleClick }

    // Native click counts describe presses, not completed clicks. Keep the physical input
    // sequence and the maximum excursion so even a drag returning to its origin is not a click.
    public sealed class PointerGestureSequence
    {
        private const double ClickDistance = 5;
        private bool _pressed, _dragged, _pair, _previousClick;
        private double _x, _y, _previousX, _previousY;
        private int _modifiers, _previousModifiers;
        private long _serial, _previousSerial;

        public void Begin(double x, double y, int modifiers, int nativeCount, long serial)
        {
            if (_pressed) Cancel();
            _pair = _previousClick && nativeCount >= 2 && serial > 0 && _previousSerial > 0 &&
                serial - _previousSerial == 1 && modifiers == _previousModifiers &&
                Distance(x, y, _previousX, _previousY) < ClickDistance;
            _previousClick = false;
            _pressed = true;
            _dragged = false;
            _x = x; _y = y; _modifiers = modifiers; _serial = serial;
        }

        public void Move(double x, double y)
        {
            if (_pressed && Distance(x, y, _x, _y) >= ClickDistance) _dragged = true;
        }

        public PointerGestureKind Complete(double x, double y)
        {
            if (!_pressed) throw new InvalidOperationException("No active pointer gesture.");
            Move(x, y);
            _pressed = false;
            if (_dragged) return PointerGestureKind.Drag;
            if (_pair) return PointerGestureKind.DoubleClick;
            _previousClick = true;
            _previousX = _x; _previousY = _y;
            _previousModifiers = _modifiers; _previousSerial = _serial;
            return PointerGestureKind.Click;
        }

        public void Cancel()
        {
            _pressed = false;
            _previousClick = false;
        }

        private static double Distance(double x, double y, double a, double b) => Math.Abs(x - a) + Math.Abs(y - b);
    }

    public enum ListNavigation
    {
        Previous,
        Next,
        First,
        Last,
        PagePrevious,
        PageNext,
        SelectAll,
        Clear,
        OpenOriginal,
        ToggleFocused
    }
}
