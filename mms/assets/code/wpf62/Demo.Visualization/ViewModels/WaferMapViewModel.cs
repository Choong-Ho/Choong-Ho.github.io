using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Media.Imaging;
using System.Windows.Media;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace IndependentDemo.Visualization
{
    // 독립적인 맵 객체. Report의 업무 어댑터와 미리보기에서 같은 타입을 사용한다.
    public sealed class WaferMapViewModel : BaseViewModel
    {
        private sealed class Surface
        {
            public CduField Field;
            public BitmapSource Bitmap;
            public double Minimum;
            public double Maximum;
        }

        #region Fields
        private readonly Dictionary<int, Surface> _surfaces = new Dictionary<int, Surface>();
        private AnalysisState _state;
        private int _exclusionVersion = -1;
        private int? _die;
        private int _resolution;
        #endregion

        #region Properties
        public OptionViewModel Options { get; }
        public int FieldBuilds { get; private set; }
        public int ColorBuilds { get; private set; }

        private BitmapSource _image;
        public BitmapSource Image
        {
            get => _image;
            private set => SetPropertyChanged(ref _image, value);
        }
        #endregion

        #region Constructors
        public WaferMapViewModel()
        {
            Options = new OptionViewModel(CurrentGUID);
            Subscriptions.Add(Options);
        }
        #endregion

        #region Methods
        // 데이터, 제외 범위, 상세 Die, 해상도가 변할 때만 보간을 무효화한다.
        public BitmapSource GetCduBitmap(AnalysisState state, int lot, int? die)
        {
            if (!ReferenceEquals(_state, state) || _exclusionVersion != state.ExclusionVersion ||
                _die != die || _resolution != Options.Resolution)
            {
                _surfaces.Clear();
                _state = state;
                _exclusionVersion = state.ExclusionVersion;
                _die = die;
                _resolution = Options.Resolution;
            }

            if (!_surfaces.TryGetValue(lot, out var surface))
            {
                var rows = state.All.Where(row => row.Lot == lot &&
                    (!die.HasValue || row.Die == die.Value) && !state.IsExcluded(row.Id));
                surface = new Surface
                {
                    Field = CduField.Create(rows, die.HasValue, Options.Resolution)
                };
                _surfaces.Add(lot, surface);
                FieldBuilds++;
            }

            // 색상 범위 변경은 수치 필드의 재계산을 요구하지 않는다.
            if (surface.Bitmap == null || surface.Minimum != Options.Minimum ||
                surface.Maximum != Options.Maximum)
            {
                var field = surface.Field;
                var pixels = field.Colorize(Options.Minimum, Options.Maximum);
                var bitmap = BitmapSource.Create(
                    field.Size, field.Size, 96, 96, PixelFormats.Bgra32,
                    null, pixels, field.Size * 4);
                bitmap.Freeze();

                surface.Bitmap = bitmap;
                surface.Minimum = Options.Minimum;
                surface.Maximum = Options.Maximum;
                ColorBuilds++;
            }

            return surface.Bitmap;
        }

        public void InitializePreview(AnalysisState state, int lot)
        {
            Options.Mode = "CDU";
            Image = GetCduBitmap(state, lot, null);
        }

        protected override void DisposeManagedObjects()
        {
            Image = null;
            _surfaces.Clear();
            _state = null;
        }
        #endregion
    }
}
