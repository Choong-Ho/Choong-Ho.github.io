using System;
using System.Globalization;
using System.Windows.Data;
using System.Windows.Input;
using IndependentDemo.Imaging;

namespace MmsWebLab
{
    public sealed class ThumbnailInputConverter : IValueConverter
    {
#region Methods
        public object Convert(object value, Type targetType, object parameter, CultureInfo culture)
        {
            if (value is MouseButtonEventArgs args && parameter is MeasureDataInfo item)
            {
                return (item, Keyboard.Modifiers, args.ClickCount);
            }

            return null;
        }

        public object ConvertBack(object value, Type targetType, object parameter, CultureInfo culture)
        {
            throw new NotSupportedException();
        }
#endregion
    }
}
