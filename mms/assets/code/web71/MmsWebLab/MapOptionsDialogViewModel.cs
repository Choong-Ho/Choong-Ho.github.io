using MmsWebLab;
using System;
using System.ComponentModel;
using System.Globalization;
using System.Reactive.Linq;
using System.Windows.Input;
using IndependentDemo.Foundation;

namespace IndependentDemo.Desktop
{
    // 업무별 Dialog는 ViewType, 편집 상태, 확인 명령만 제공한다.
    public sealed class MapOptionsDialogViewModel : DialogBaseViewModel
    {
        #region Properties
        private string _mode;
        public string Mode
        {
            get => _mode;
            set => SetPropertyChanged(ref _mode, value);
        }

        private int _digits;
        public int Digits
        {
            get => _digits;
            set => SetPropertyChanged(ref _digits, value);
        }

        private string _minimumText;
        public string MinimumText
        {
            get => _minimumText;
            set => SetPropertyChanged(ref _minimumText, value);
        }

        private string _maximumText;
        public string MaximumText
        {
            get => _maximumText;
            set => SetPropertyChanged(ref _maximumText, value);
        }

        private int _resolution;
        public int Resolution
        {
            get => _resolution;
            set => SetPropertyChanged(ref _resolution, value);
        }

        public int[] Resolutions
        {
            get;
        } = new[]
        {
            48,
            72,
            96,
            128
        };

        public double Minimum => double.Parse(MinimumText, CultureInfo.InvariantCulture);

        public double Maximum => double.Parse(MaximumText, CultureInfo.InvariantCulture);

        public string[] Modes
        {
            get;
        } = new[]
        {
            "Heat",
            "Normal",
            "Image",
            "CDU"
        };

        public int[] DecimalPlaces
        {
            get;
        } = new[]
        {
            -1,
            0,
            1,
            2,
            3,
            4
        };

        public bool Confirmed
        {
            get;
            private set;
        }
        #endregion
        #region Commands
        private ICommand _confirmCommand;
        public override ICommand ConfirmCommand => _confirmCommand ?? (_confirmCommand = CreateCommand(Confirm, ObserveValidRange()));
        #endregion
        #region Constructors
        public MapOptionsDialogViewModel(string mode, int digits, double minimum, double maximum, int resolution) : base(typeof(MapOptionsDialogView), "Map display options")
        {
            _mode = mode;
            _digits = digits;
            _minimumText = minimum.ToString(CultureInfo.InvariantCulture);
            _maximumText = maximum.ToString(CultureInfo.InvariantCulture);
            _resolution = resolution;
        }
        #endregion
        #region Methods
        private void Confirm()
        {
            Confirmed = true;
            RequestClose();
        }

        // 입력값 변경을 관찰하여 유효한 범위에서만 확인 명령을 활성화한다.
        private IObservable<bool> ObserveValidRange()
        {
            return Observable.FromEventPattern<PropertyChangedEventHandler, PropertyChangedEventArgs>(
                    handler => PropertyChanged += handler,
                    handler => PropertyChanged -= handler)
                .Select(_ => IsValidRange())
                .StartWith(IsValidRange())
                .DistinctUntilChanged();
        }

        private bool IsValidRange()
        {
            return double.TryParse(MinimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var min) &&
                double.TryParse(MaximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var max) &&
                double.IsFinite(min) && double.IsFinite(max) && min < max;
        }
        #endregion
    }
}
