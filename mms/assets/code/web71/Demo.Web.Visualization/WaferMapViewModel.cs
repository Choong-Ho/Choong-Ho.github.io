using System;
using System.Collections.Generic;
using System.Linq;
using System.Reactive.Disposables;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;
using IndependentDemo.Foundation;
using IndependentDemo.Visualization;

namespace MmsWebLab
{
    // 66차의 동일 Map VM 재사용, 수치 필드/색상/선택 레이어 분리. WPF Freeze 대신 브라우저 UI 스레드 내 공유.
    public sealed class WaferMapViewModel : BaseViewModel
    {
#region Fields
        private const int SurfaceSize = 256;
        private readonly bool _isPreview;
        private MapRegionSample[] _regions = Array.Empty<MapRegionSample>();
        private WriteableBitmap _baseBitmap;
        private Measurement[] _rows = Array.Empty<Measurement>();
        private MapSample[] _samples = Array.Empty<MapSample>();
        private CduField _field;
        private WriteableBitmap _cduBitmap;
        private bool _die;
        private double _minimum, _maximum;
        private int _fieldResolution;
        private double _colorMinimum, _colorMaximum;
        private string _colorPalette;
        private IReadOnlySet<int> _selected;
        private bool _building;
#endregion
#region Properties
        public OptionViewModel Options { get; }

        public WriteableBitmap Image { get; private set; }

        public WriteableBitmap SelectionImage { get; private set; }

        public int FieldBuilds { get; private set; }

        public int ColorBuilds { get; private set; }

        public int BaseBuilds { get; private set; }

        public int SelectionBuilds { get; private set; }

        public string Status => $"수치 필드 {FieldBuilds}회 / 색상 생성 {ColorBuilds}회 / 기본 {BaseBuilds}회 / 선택 {SelectionBuilds}회";

        public IReadOnlyList<MapSample> Samples => _samples;

        public IReadOnlyList<MapRegionSample> Regions => _regions;

        public double CellSize => MapCoordinates.CellSize(_die);

        private bool _showDefects = true;
        public bool ShowDefects
        {
            get => _showDefects;
            set
            {
                if (_showDefects == value)
                {
                    return;
                }

                _showDefects = value;
                RenderBase();
                RenderSelection(_selected);
                OnPropertyChanged(nameof(Samples));
            }
        }
#endregion
#region Constructors
        public WaferMapViewModel(bool isPreview = false)
        {
            _isPreview = isPreview;
            Options = new OptionViewModel(CurrentGUID);
            Subscriptions.Add(Options);
            Options.PropertyChanged += OptionsChanged;
            Subscriptions.Add(Disposable.Create(() => Options.PropertyChanged -= OptionsChanged));
        }
#endregion
#region Methods
        public void Build(IEnumerable<Measurement> rows, double min = 27, double max = 34, bool die = false)
        {
            _die = die;
            _rows = rows as Measurement[] ?? rows.ToArray();
            _samples = _rows.GroupBy(row => MapCoordinates.Defect(row, die)).Select(g => new MapSample(g.Key, g.First(), g.Average(row => row.CD), g.Select(row => row.Id).ToArray())).ToArray();
            _regions = _isPreview ? Array.Empty<MapRegionSample>() : _samples.GroupBy(sample => MapCoordinates.Region(sample.First, die)).Select(group => new MapRegionSample(group.Key, group.ToArray())).ToArray();
            _field = null;
            _cduBitmap = null;
            _building = true;
            try
            {
                Options.SetRange(min, max);
            }
            finally
            {
                _building = false;
            }

            RenderBase();
            if (!_isPreview)
            {
                RenderSelection(_selected);
            }

            OnPropertyChanged(nameof(Samples));
        }

        public void Colorize(double min, double max) => Options.SetRange(min, max);

        private void OptionsChanged(object sender, System.ComponentModel.PropertyChangedEventArgs args)
        {
            if (_building)
            {
                return;
            }

            if (args.PropertyName == nameof(Options.Digits))
            {
                OnPropertyChanged(nameof(Samples));
                return;
            }

            if (args.PropertyName == nameof(Options.Maximum) || args.PropertyName == nameof(Options.Minimum))
            {
                // SetRange가 두 통지를 보내더라도 동일 색상 키이면 한 번만 렌더링한다.
                if (_minimum == Options.Minimum && _maximum == Options.Maximum)
                {
                    return;
                }
            }

            RenderBase();
        }

        // 같은 수치 필드는 팔레트·범위가 변경되어도 보존한다.
        private void UpdateCduBitmap()
        {
            if (_field == null || _fieldResolution != Options.Resolution)
            {
                _field = CduField.Create(_rows, _die, Options.Resolution);
                _fieldResolution = Options.Resolution;
                _cduBitmap = null;
                FieldBuilds++;
            }

            if (_cduBitmap != null && _colorMinimum == _minimum && _colorMaximum == _maximum && _colorPalette == Options.Palette)
            {
                return;
            }

            var bgra = _field.Colorize(_minimum, _maximum, Options.Palette);
            var bitmap = _cduBitmap ?? NewBitmap(_field.Size);
            var pixels = bitmap.Pixels;
            for (int i = 0, j = 0; i < pixels.Length; i++, j += 4)
            {
                pixels[i] = unchecked((int)((uint)bgra[j + 2] | ((uint)bgra[j + 1] << 8) | ((uint)bgra[j] << 16) | ((uint)bgra[j + 3] << 24)));
            }

            bitmap.Invalidate();
            _cduBitmap = bitmap;
            _colorMinimum = _minimum;
            _colorMaximum = _maximum;
            _colorPalette = Options.Palette;
            ColorBuilds++;
        }

        private void RenderBase()
        {
            _minimum = Options.Minimum;
            _maximum = Options.Maximum;
            bool cdu = Options.Mode == "CDU";
            if (cdu)
            {
                UpdateCduBitmap();
            }

            // 미리보기는 색상 필드만 필요하다. Report 전용 영역/선택 비트맵을 생성하지 않는다.
            if (_isPreview && cdu)
            {
                Image = _cduBitmap;
            }
            else
            {
                var bitmap = _baseBitmap ??= NewBitmap(SurfaceSize);
                DrawMapBackground(bitmap, cdu);
                foreach (var region in _regions)
                {
                    if (!cdu)
                    {
                        DrawRegion(bitmap, region, Options.Mode);
                    }

                    if (ShowDefects)
                    {
                        foreach (var sample in region.Defects)
                        {
                            int x = Pixel(sample.Position.X, SurfaceSize);
                            int y = Pixel(sample.Position.Y, SurfaceSize);
                            DrawPoint(bitmap, x, y, unchecked((int)0xff354739u), 3, false);
                            DrawPoint(bitmap, x, y, unchecked((int)0xfff8f7f2u), 2, false);
                        }
                    }
                }

                bitmap.Invalidate();
                Image = bitmap;
                if (Options.Mode == "Heat")
                {
                    ColorBuilds++;
                }
            }

            BaseBuilds++;
            OnPropertyChanged(nameof(Image));
            OnPropertyChanged(nameof(Status));
        }

        private void DrawMapBackground(WriteableBitmap bitmap, bool cdu)
        {
            var pixels = bitmap.Pixels;
            int size = bitmap.PixelWidth;
            int fieldSize = cdu ? _cduBitmap.PixelWidth : 0;
            int[] field = cdu ? _cduBitmap.Pixels : null;
            for (int y = 0; y < size; y++)
            {
                double py = 2.0 * y / (size - 1) - 1;
                int sourceY = cdu ? y * fieldSize / size : 0;
                for (int x = 0; x < size; x++)
                {
                    double px = 2.0 * x / (size - 1) - 1;
                    double distance = px * px + py * py;
                    bool inside = _die || distance <= 1;
                    bool boundary = _die ? (x == 0 || y == 0 || x == size - 1 || y == size - 1) : distance >= 0.975 && distance <= 1;
                    pixels[y * size + x] = !inside ? 0 : boundary ? unchecked((int)0xff889586u) : cdu ? field[sourceY * fieldSize + x * fieldSize / size] : unchecked((int)0xffeff0e8u);
                }
            }
        }

        private int HeatColor(double value)
        {
            double t = Math.Max(0, Math.Min(1, (value - _minimum) / (_maximum - _minimum)));
            // 66차의 구획별 색상 표현. 실제 제품 측정 색상은 아니다.
            uint r = (uint)(50 + 200 * t);
            uint g = (uint)(180 + 40 * Math.Sin(t * Math.PI) - 90 * t);
            uint b = (uint)(125 * (1 - t));
            return unchecked((int)(0xff000000u | r << 16 | g << 8 | b));
        }

        private void DrawRegion(WriteableBitmap bitmap, MapRegionSample region, string mode)
        {
            int size = bitmap.PixelWidth;
            int half = Math.Max(1, (int)(CellSize * (size - 1) / 4) - 2);
            int cx = Pixel(region.Position.X, size);
            int cy = Pixel(region.Position.Y, size);
            int left = Math.Max(0, cx - half);
            int right = Math.Min(size - 1, cx + half);
            int top = Math.Max(0, cy - half);
            int bottom = Math.Min(size - 1, cy + half);
            int[] pixels = bitmap.Pixels;
            int color = mode == "Heat" ? HeatColor(region.Average) : unchecked((int)0xffd1d8d0u);
            var image = mode == "Image" ? region.Defects[0].First : null;
            for (int y = top; y <= bottom; y++)
            {
                for (int x = left; x <= right; x++)
                {
                    if (image != null)
                    {
                        int value = SyntheticPixel.Sample(image, x - left, y - top, half * 2 + 1);
                        pixels[y * size + x] = unchecked((int)(0xff000000u | (uint)(value * 0x010101)));
                    }
                    else
                    {
                        pixels[y * size + x] = color;
                    }
                }
            }
        }

        private static bool IsSelected(MapSample sample, IReadOnlySet<int> selected)
        {
            foreach (int id in sample.Ids)
            {
                if (selected.Contains(id))
                {
                    return true;
                }
            }

            return false;
        }

        public void RenderSelection(IReadOnlySet<int> selected)
        {
            if (_isPreview)
            {
                return;
            }

            _selected = selected;
            var bitmap = SelectionImage ?? NewBitmap(SurfaceSize);
            Array.Clear(bitmap.Pixels, 0, bitmap.Pixels.Length);
            if (selected != null && selected.Count != 0)
            {
                foreach (var region in _regions)
                {
                    if (ShowDefects)
                    {
                        foreach (var sample in region.Defects)
                        {
                            if (IsSelected(sample, selected))
                            {
                                DrawPoint(bitmap, Pixel(sample.Position.X, SurfaceSize), Pixel(sample.Position.Y, SurfaceSize), unchecked((int)0xfff2aa35u), 5, true);
                            }
                        }
                    }
                    else if (region.Defects.Any(sample => IsSelected(sample, selected)))
                    {
                        DrawRegionSelection(bitmap, region);
                    }
                }
            }

            bitmap.Invalidate();
            SelectionImage = bitmap;
            SelectionBuilds++;
            OnPropertyChanged(nameof(SelectionImage));
            OnPropertyChanged(nameof(Status));
        }

        private void DrawRegionSelection(WriteableBitmap bitmap, MapRegionSample region)
        {
            int size = bitmap.PixelWidth;
            int half = Math.Max(1, (int)(CellSize * (size - 1) / 4) - 2);
            int x = Pixel(region.Position.X, size);
            int y = Pixel(region.Position.Y, size);
            int left = Math.Max(0, x - half);
            int right = Math.Min(size - 1, x + half);
            int top = Math.Max(0, y - half);
            int bottom = Math.Min(size - 1, y + half);
            int color = unchecked((int)0xfff2aa35u);
            for (int i = left; i <= right; i++)
            {
                bitmap.Pixels[top * size + i] = bitmap.Pixels[bottom * size + i] = color;
            }

            for (int i = top; i <= bottom; i++)
            {
                bitmap.Pixels[i * size + left] = bitmap.Pixels[i * size + right] = color;
            }
        }

        private static WriteableBitmap NewBitmap(int size)
        {
            WriteableBitmap.UseSilverlightCompatibilityMode = false;
            return new WriteableBitmap(size, size);
        }

        private static int Pixel(double value, int size) => (int)Math.Round((value + 1) * (size - 1) / 2);

        private static void DrawPoint(WriteableBitmap bitmap, int x, int y, int color, int radius, bool ring)
        {
            int size = bitmap.PixelWidth;
            var pixels = bitmap.Pixels;
            for (int dy = -radius; dy <= radius; dy++)
            {
                for (int dx = -radius; dx <= radius; dx++)
                {
                    int distance = dx * dx + dy * dy;
                    if (distance > radius * radius || (ring && distance < (radius - 2) * (radius - 2)))
                    {
                        continue;
                    }

                    if (x + dx >= 0 && x + dx < size && y + dy >= 0 && y + dy < size)
                    {
                        pixels[(y + dy) * size + x + dx] = color;
                    }
                }
            }
        }

        public void Release()
        {
            _rows = Array.Empty<Measurement>();
            _samples = Array.Empty<MapSample>();
            _regions = Array.Empty<MapRegionSample>();
            _baseBitmap = null;
            _field = null;
            _cduBitmap = null;
            _selected = null;
            Image = SelectionImage = null;
            OnPropertyChanged(nameof(Image));
            OnPropertyChanged(nameof(SelectionImage));
        }

        protected override void DisposeManagedObjects() => Release();
#endregion
    }
}
