using MmsWebLab;
using System.Globalization;
using System.Windows.Input;
using System.Runtime.CompilerServices;
using IndependentDemo.Core;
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
            set => SetRangeText(ref _minimumText, value);
        }

        private string _maximumText;
        public string MaximumText
        {
            get => _maximumText;
            set => SetRangeText(ref _maximumText, value);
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

        private ColorRangeInput _editedRange;
        public string RangeError => _editedRange.Error;

        public double Minimum => _editedRange.Minimum;

        public double Maximum => _editedRange.Maximum;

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

        // Capture accepted values before closing: detaching the View can update TwoWay bindings.
        public (string Mode, int Digits, int Resolution, double Minimum, double Maximum)? ConfirmedOptions
        {
            get;
            private set;
        }
        #endregion

        #region Commands
        private ICommand _confirmCommand;
        public override ICommand ConfirmCommand => _confirmCommand ?? (_confirmCommand = CreateCommand(Confirm, ObserveAvailability(nameof(RangeError), () => RangeError == null)));
        #endregion

        #region Constructors
        public MapOptionsDialogViewModel(string mode, int digits, double minimum, double maximum, int resolution) : base(typeof(MapOptionsDialogView), "맵 표시 설정")
        {
            _mode = mode;
            _digits = digits;
            _minimumText = minimum.ToString(CultureInfo.InvariantCulture);
            _maximumText = maximum.ToString(CultureInfo.InvariantCulture);
            _resolution = resolution;
            _editedRange = ColorRangeInput.Parse(MinimumText, MaximumText);
        }
        #endregion

        #region Methods
        private void Confirm()
        {
            if (!_editedRange.IsValid) return;
            ConfirmedOptions = (Mode, Digits, Resolution, Minimum, Maximum);
            RequestClose();
        }

        // 입력 편집 시 한 번 검증하고 오류 표시와 CanExecute가 같은 결과를 사용한다.
        private void SetRangeText(ref string field, string value, [CallerMemberName] string propertyName = null)
        {
            if (field == value) return;
            field = value;
            string previous = RangeError;
            _editedRange = ColorRangeInput.Parse(MinimumText, MaximumText);
            if (previous == RangeError)
            {
                OnPropertyChanged(propertyName);
                return;
            }
            ResourceCleanup.RunAll(() => OnPropertyChanged(propertyName), () => OnPropertyChanged(nameof(RangeError)));
        }

        #endregion
    }
}
