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
