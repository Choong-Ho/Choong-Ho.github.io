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
                var keys = Keyboard.Modifiers;
                if ((keys & ModifierKeys.Control) != 0)
                {
                    modifiers |= SelectionModifiers.Toggle;
                }
                if ((keys & ModifierKeys.Shift) != 0)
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
