using System;
using System.Collections.Generic;
using System.Globalization;
using System.Windows;
using System.Windows.Data;
using System.Windows.Media;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 범례는 실제 래스터의 색상 변환을 샘플링한다. View 자원만 캐시하며 모델이나 픽셀 버퍼는 소유하지 않는다.
    public sealed class ColorScaleBrushConverter : IValueConverter
    {
        #region Fields
        private readonly Dictionary<string, Brush> _brushes = new Dictionary<string, Brush>();
        #endregion

        #region Methods
        public object Convert(object value, Type targetType, object parameter, CultureInfo culture)
        {
            string palette = value as string;
            if (palette == "CDU") palette = "Thermal";
            if (palette != "Heat" && palette != "Thermal" && palette != "Blue") return null;
            if (_brushes.TryGetValue(palette, out var existing)) return existing;

            var brush = new LinearGradientBrush
            {
                StartPoint = new Point(0, 0.5),
                EndPoint = new Point(1, 0.5)
            };
            for (int i = 0; i <= 16; i++)
            {
                double t = i / 16.0;
                int color = palette == "Heat" ? RasterColor.Heat(t) : RasterColor.Cdu(t, palette == "Blue");
                brush.GradientStops.Add(new GradientStop
                {
                    Offset = t,
                    Color = Color.FromArgb(255, (byte)(color & 255), (byte)((color >> 8) & 255), (byte)((color >> 16) & 255))
                });
            }
            _brushes.Add(palette, brush);
            return brush;
        }

        public object ConvertBack(object value, Type targetType, object parameter, CultureInfo culture) =>
            throw new NotSupportedException();
        #endregion
    }
}
