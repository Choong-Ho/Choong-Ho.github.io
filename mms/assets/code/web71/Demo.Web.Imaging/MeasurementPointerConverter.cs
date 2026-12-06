using System;
using System.Globalization;
using System.Windows.Data;
using System.Windows.Input;
using IndependentDemo.Imaging;
using IndependentDemo.Core;

namespace MmsWebLab
{
    public sealed class MeasurementPointerConverter : IValueConverter
    {
        public object Convert(object value, Type targetType, object parameter, CultureInfo culture)
        {
            if (value is MouseButtonEventArgs args && parameter is MeasureDataInfo item)
            {
                var modifiers = SelectionModifiers.None;
                if (Keyboard.Modifiers.HasFlag(ModifierKeys.Control))
                {
                    modifiers |= SelectionModifiers.Toggle;
                }
                if (Keyboard.Modifiers.HasFlag(ModifierKeys.Shift))
                {
                    modifiers |= SelectionModifiers.Extend;
                }
                return (item, modifiers, args.ClickCount);
            }

            return null;
        }

        public object ConvertBack(object value, Type targetType, object parameter, CultureInfo culture)
        {
            throw new NotSupportedException();
        }
    }
}
