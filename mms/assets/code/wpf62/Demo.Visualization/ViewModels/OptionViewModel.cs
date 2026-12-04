using System;
using IndependentDemo.Foundation;

namespace IndependentDemo.Visualization
{
    public sealed class OptionViewModel : BaseItemViewModel
    {
        #region Properties
        private string _mode = "Heat";
        public string Mode
        {
            get => _mode;
            set => SetPropertyChanged(ref _mode, value);
        }

        private int _digits = 2;
        public int Digits
        {
            get => _digits;
            set => SetPropertyChanged(ref _digits, value);
        }

        private double _minimum = 27;
        public double Minimum => _minimum;

        private double _maximum = 35;
        public double Maximum => _maximum;

        private int _resolution = 72;
        public int Resolution
        {
            get => _resolution;
            set
            {
                if (value < 16 || value > 128)
                {
                    throw new ArgumentOutOfRangeException(nameof(value));
                }

                SetPropertyChanged(ref _resolution, value);
            }
        }

        public string[] Modes { get; } = new[] { "Heat", "Normal", "Image", "CDU" };
        public int[] DecimalPlaces { get; } = new[] { -1, 0, 1, 2, 3, 4 };
        #endregion

        #region Constructors
        public OptionViewModel(string parent) : base(parent)
        {
        }
        #endregion

        #region Methods
        public void SetRange(double minimum, double maximum)
        {
            if (double.IsNaN(minimum) || double.IsInfinity(minimum) ||
                double.IsNaN(maximum) || double.IsInfinity(maximum) || minimum >= maximum)
            {
                throw new ArgumentOutOfRangeException(nameof(minimum));
            }

            if (_minimum == minimum && _maximum == maximum)
            {
                return;
            }

            _minimum = minimum;
            _maximum = maximum;
            OnPropertyChanged(nameof(Minimum));
            OnPropertyChanged(nameof(Maximum));
        }
        #endregion
    }
}
