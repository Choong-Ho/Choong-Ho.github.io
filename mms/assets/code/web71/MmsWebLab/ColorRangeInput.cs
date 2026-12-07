using System.Globalization;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // Both editors validate once per text change. Keep parsed values separate from applied settings.
    internal readonly struct ColorRangeInput
    {
        public double Minimum
        {
            get;
        }
        public double Maximum
        {
            get;
        }
        public string Error
        {
            get;
        }
        public bool IsValid => Error == null;

        private ColorRangeInput(double minimum, double maximum, string error)
        {
            Minimum = minimum;
            Maximum = maximum;
            Error = error;
        }

        public static ColorRangeInput Parse(string minimumText, string maximumText)
        {
            if (!double.TryParse(minimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var minimum) ||
                !double.TryParse(maximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var maximum) ||
                !double.IsFinite(minimum) || !double.IsFinite(maximum))
                return new ColorRangeInput(0, 0, "유한한 숫자를 입력하세요.");

            if (minimum >= maximum)
                return new ColorRangeInput(minimum, maximum, "최소값은 최대값보다 작아야 합니다.");

            return new ColorRangeInput(minimum, maximum, RasterColor.IsValidRange(minimum, maximum)
                ? null : "색상 범위의 폭이 너무 큽니다.");
        }
    }
}
