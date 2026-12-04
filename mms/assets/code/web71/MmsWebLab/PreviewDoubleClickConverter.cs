using System;
using System.Globalization;
using System.Windows.Data;
using System.Windows.Input;

namespace MmsWebLab
{
    public sealed class PreviewDoubleClickConverter : IValueConverter
    {
#region Methods
        public object Convert(object value, Type targetType, object parameter, CultureInfo culture)
        {
            if (value is MouseButtonEventArgs e && e.ClickCount == 2 && parameter is Preview preview)
            {
                e.Handled = true;
                return preview.Metadata;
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
