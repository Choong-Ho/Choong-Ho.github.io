using System;
using System.Collections.Generic;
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

        private string _palette = "Thermal";
        public string Palette
        {
            get => _palette;
            set => SetPropertyChanged(ref _palette, value);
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

        private static readonly string[] _modes =
        {
            "Heat",
            "Normal",
            "Image",
            "CDU"
        };
        public IReadOnlyList<string> Modes => _modes;

        private static readonly int[] _decimalPlaces =
        {
            -1,
            0,
            1,
            2,
            3,
            4
        };
        public IReadOnlyList<int> DecimalPlaces => _decimalPlaces;
        #endregion
        #region Constructors
        public OptionViewModel(string parent) : base(parent)
        {
        }
        #endregion
        #region Methods
        public void SetRange(double minimum, double maximum)
        {
            if (double.IsNaN(minimum) || double.IsInfinity(minimum) || double.IsNaN(maximum) || double.IsInfinity(maximum) || minimum >= maximum)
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
