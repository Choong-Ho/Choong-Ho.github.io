using System;
using System.Globalization;
using System.Windows.Data;
using System.Windows.Media;

namespace MmsWebLab
{
    public sealed class ThumbnailSelectionBrushConverter : IValueConverter
    {
        public Brush SelectedBrush
        {
            get;
            set;
        }
        public Brush NormalBrush
        {
            get;
            set;
        }

        public object Convert(object value, Type targetType, object parameter, CultureInfo culture)
        {
            return value is true ? SelectedBrush : NormalBrush;
        }

        public object ConvertBack(object value, Type targetType, object parameter, CultureInfo culture)
        {
            throw new NotSupportedException();
        }
    }
}
