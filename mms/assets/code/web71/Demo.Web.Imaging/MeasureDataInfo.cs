using System.Windows.Media.Imaging;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Input;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace IndependentDemo.Imaging
{
    // 이미지마다 무거운 ViewModel을 만들지 않고 가벼운 메타데이터를 유지한다.
    public sealed class MeasureDataInfo : NotifyPropertyChanged
    {
        #region Fields
        private ThumbnailImageStore _store;
        #endregion

        #region Properties
        public Measurement Data
        {
            get;
        }

        public ThumbnailViewModel Owner
        {
            get;
            internal set;
        }

        public ICommand DetailInputCommand
        {
            get;
            private set;
        }

        private bool _excluded;
        public bool IsDataExcluded
        {
            get => _excluded;
            set
            {
                if (_excluded == value)
                {
                    return;
                }

                _excluded = value;
                ResourceCleanup.RunAll(
                    () => OnPropertyChanged(nameof(IsDataExcluded)),
                    () => OnPropertyChanged(nameof(DetailOpacity)));
            }
        }

        public double DetailOpacity => IsDataExcluded ? 0.55 : 1.0;

        public string Label => Data.Label;

        public int JobID => Data.JobID;

        public string LotName => Data.Lot == 0 ? "LOT A" : "LOT B";

        public int Seq => Data.Seq;

        public bool NoImageInfo => Data.NoImageInfo;

        public bool HasImageInfo => !Data.NoImageInfo;

        // Immutable metadata controls presentation; unavailable images expose no action.
        public System.Windows.Visibility OriginalActionVisibility => HasImageInfo
            ? System.Windows.Visibility.Visible : System.Windows.Visibility.Collapsed;

        public System.Windows.Visibility MissingImageVisibility => NoImageInfo
            ? System.Windows.Visibility.Visible : System.Windows.Visibility.Collapsed;

        public string ImageName => $"M-{Data.Id}";

        public double CDValue => Data.CD;

        public string CDText => $"{Data.CD:F3}";

        public string PatternName => SyntheticPixel.PatternName(Data);
        public string ImageCaption => NoImageInfo ? $"{CDText} · 이미지 없음" : $"{CDText} · {PatternName}";

        private bool _selected;

        public bool IsDataSelected
        {
            get => _selected;
            set => SetPropertyChanged(ref _selected, value);
        }

        private bool _keyboardTarget;

        public bool IsKeyboardTarget
        {
            get => _keyboardTarget;
            set => SetPropertyChanged(ref _keyboardTarget, value);
        }

        // 이미지 정보가 없는 항목은 요청하지 않는다. 표시 시점에만 Source를 평가한다.
        public BitmapSource Placeholder => _store?.Placeholder;

        public int ImageSize => _store?.Size ?? 0;
        #endregion

        #region Events
        public event System.Action ImageModeChanged
        {
            add
            {
                if (_store != null)
                {
                    _store.ModeChanged += value;
                }
            }
            remove
            {
                if (_store != null)
                {
                    _store.ModeChanged -= value;
                }
            }
        }
        #endregion

        #region Constructors
        public MeasureDataInfo(Measurement data, ThumbnailImageStore store, ICommand detailInputCommand)
        {
            Data = data;
            _store = store;
            DetailInputCommand = detailInputCommand;
        }
        #endregion

        #region Methods
        // 종료된 Report의 지연된 바인딩이 이미지 저장소와 그룹을 붙잡지 않도록 참조를 끊는다.
        // 이후 Unloaded/조회 호출은 안전하게 무시된다. 저장소는 Report가 독립적으로 drain/해제한다.
        internal void Detach()
        {
            Owner = null;
            DetailInputCommand = null;
            _store = null;
            ClearPropertyChangedHandlers();
        }

        public void Realize() => _store?.Realize();

        public void Release() => _store?.Release();

        public Task<BitmapSource> GetImageAsync(int size, CancellationToken token) =>
            _store?.GetAsync(Data, size, token) ?? Task.FromResult<BitmapSource>(null);
        #endregion
    }
}
