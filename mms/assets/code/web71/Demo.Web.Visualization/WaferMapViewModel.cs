using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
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
        private MapSelectionRaster _selectionRaster;
        private MapRegionSample[] _regions = Array.Empty<MapRegionSample>();
        private RasterSurface _baseSurface;
        private RasterSurface _selectionSurface;
        private MapSample[] _samples = Array.Empty<MapSample>();
        private int _weakPointCount;
        private CduField _field;
        private int[] _cduPixels;
        private RasterSurface _previewSurface;
        private bool _die;
        private double _minimum, _maximum;
        private int _fieldResolution;
        private double _colorMinimum, _colorMaximum;
        private string _colorPalette;
        private PagedIdIndex<MapSample> _sampleById = new PagedIdIndex<MapSample>();
        private readonly Dictionary<MapSample, int> _sampleSelectionCounts = new Dictionary<MapSample, int>();
        private Dictionary<MapSample, MapRegionSample> _regionBySample = new Dictionary<MapSample, MapRegionSample>();
        private readonly Dictionary<MapRegionSample, int> _regionSelectionCounts = new Dictionary<MapRegionSample, int>();
        private CancellationTokenSource _fieldRequest;
        private Task _fieldTasks;
        private Task _close;
        private bool _active = true;
        private bool _building;
        private bool _selectionNeedsPublish;
        private bool _previewColorValid;
        #endregion

        #region Properties
        public OptionViewModel Options
        {
            get;
        }

        public BitmapSource Image
        {
            get;
            private set;
        }

        public BitmapSource SelectionImage
        {
            get;
            private set;
        }

        public int FieldBuilds
        {
            get;
            private set;
        }

        public int ColorBuilds
        {
            get;
            private set;
        }

        public int BaseBuilds
        {
            get;
            private set;
        }

        public int SelectionBuilds
        {
            get;
            private set;
        }

        public int RetainedRasterBytes => (_baseSurface?.RetainedPixelBytes ?? 0) +
            (_selectionSurface?.RetainedPixelBytes ?? 0) + (_previewSurface?.RetainedPixelBytes ?? 0) +
            (_selectionRaster?.RetainedBytes ?? 0) + (_isPreview ? 0 : (_cduPixels?.Length ?? 0) * sizeof(int));

        public long PreviewCacheBytes => !_isPreview ? 0 :
            (_field == null ? 0L : (long)_field.Size * _field.Size * sizeof(float)) +
            (_previewSurface == null ? 0L : (long)_previewSurface.PixelWidth * _previewSurface.PixelHeight * 4 +
                _previewSurface.PublishedEncodedBytes + _previewSurface.RetainedPixelBytes);

        private string _previewMessage = "보간 준비 / 계산 중";
        public string PreviewMessage
        {
            get => _previewMessage;
            private set => SetPropertyChanged(ref _previewMessage, value);
        }

        public void MarkPreviewFailed() => PreviewMessage = "보간 실패 · 페이지 이동 후 재시도";

        public string Status => $"수치 필드 {FieldBuilds}회 / 색상 생성 {ColorBuilds}회 / 기본 {BaseBuilds}회 / 선택 {SelectionBuilds}회";

        public IReadOnlyList<MapSample> Samples => _samples;

        public string LocationSummary => $"계측 위치 {_samples.Length:N0} · 합성 주의 {_weakPointCount:N0}";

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
                DrawSelectionLayer();
                OnPropertyChanged(nameof(Samples));
            }
        }
        #endregion

        #region Constructors
        public WaferMapViewModel(bool isPreview = false)
        {
            _isPreview = isPreview;
            _building = isPreview;
            Options = new OptionViewModel(CurrentGUID);
            Subscriptions.Add(Options);
            Options.PropertyChanged += OptionsChanged;
            Subscriptions.Add(Disposable.Create(() => Options.PropertyChanged -= OptionsChanged));
        }
        #endregion

        #region Methods
        // 생성자 및 컨테이너 실체화에서는 옵션만 준비하고 실제 계산은 별도로 요청한다.
        public void PreparePreview(string palette, double minimum, double maximum)
        {
            Options.Mode = "CDU";
            Options.Palette = palette;
            Options.SetRange(minimum, maximum);
        }

        public async Task BuildPreviewAsync(int count, int seed, CancellationToken token)
        {
            int resolution = Options.Resolution;
            var field = await CduField.CreatePreviewAsync(count, seed, resolution, token);
            token.ThrowIfCancellationRequested();
            if (IsDisposed)
            {
                return;
            }

            _field = field;
            _fieldResolution = resolution;
            _cduPixels = null;
            _previewColorValid = false;
            FieldBuilds++;
            _building = false;
            // 비트맵 할당 및 게시만 UI 컨텍스트에서 실행한다. 계산 중 변경된 최신 색상을 사용한다.
            RenderBase();
            PreviewMessage = string.Empty;
        }

        public sealed class PreparedMap
        {
            internal MapSampleBuilder Data
            {
                get;
            }

            internal PreparedMap(MapSampleBuilder data)
            {
                Data = data;
            }
        }

        public static async Task<PreparedMap> PrepareAsync(IEnumerable<Measurement> rows, bool die, CancellationToken token)
            => new PreparedMap(await MapSampleBuilder.BuildAsync(rows, die, token));

        public void CommitPrepared(PreparedMap prepared, bool die, IReadOnlySet<int> selected)
        {
            if (!IsDisposed)
            {
                CommitMap(prepared.Data, Options.Minimum, Options.Maximum, die, selected);
            }
        }

        public void RefreshSelection(IReadOnlySet<int> selected)
        {
            if (!IsDisposed)
            {
                RebuildSelectionIndex(selected);
            }
        }

        public void Build(IEnumerable<Measurement> rows, double min = 27, double max = 34, bool die = false, IReadOnlySet<int> selected = null)
        {
            var prepared = MapSampleBuilder.Build(rows, die);
            CommitMap(prepared, min, max, die, selected);
        }

        public async Task BuildAsync(IEnumerable<Measurement> rows, double min, double max,
            bool die, IReadOnlySet<int> selected, CancellationToken token)
        {
            var prepared = await MapSampleBuilder.BuildAsync(rows, die, token);
            token.ThrowIfCancellationRequested();
            if (!IsDisposed)
            {
                CommitMap(prepared, min, max, die, selected);
            }
        }

        private void CommitMap(MapSampleBuilder prepared, double min, double max, bool die, IReadOnlySet<int> selected)
        {
            CancelField();
            _die = die;
            _samples = prepared.Samples;
            _weakPointCount = 0;
            foreach (var sample in _samples)
            {
                if (sample.First.IsWeakPoint)
                {
                    _weakPointCount++;
                }
            }
            _regions = _isPreview ? Array.Empty<MapRegionSample>() : prepared.Regions;
            _field = null;
            _cduPixels = null;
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
                _sampleById = prepared.SampleById;
                _regionBySample = prepared.RegionBySample;
                RebuildSelectionIndex(selected);
            }

            OnPropertyChanged(nameof(LocationSummary));
            OnPropertyChanged(nameof(Samples));
        }

        public void Colorize(double min, double max) => Options.SetRange(min, max);

        public void ApplyOptions(string mode, int digits, int resolution, double minimum, double maximum)
        {
            bool labelChanged = Options.Digits != digits;
            bool renderChanged = Options.Mode != mode || (mode == "CDU" && Options.Resolution != resolution)
                || Options.Minimum != minimum || Options.Maximum != maximum;
            if (!labelChanged && !renderChanged && Options.Resolution == resolution)
            {
                return;
            }

            bool fieldChanged = Options.Resolution != resolution || (Options.Mode == "CDU" && mode != "CDU");
            if (fieldChanged)
            {
                CancelField();
            }

            _building = true;
            try
            {
                Options.Mode = mode;
                Options.Digits = digits;
                Options.Resolution = resolution;
                Options.SetRange(minimum, maximum);
            }
            finally
            {
                _building = false;
            }

            if (renderChanged)
            {
                RenderBase();
            }

            if (labelChanged)
            {
                OnPropertyChanged(nameof(Samples));
            }
        }

        private void OptionsChanged(object sender, System.ComponentModel.PropertyChangedEventArgs args)
        {
            if (_building)
            {
                return;
            }

            if (args.PropertyName == nameof(Options.Resolution)
                || (args.PropertyName == nameof(Options.Mode) && Options.Mode != "CDU"))
            {
                CancelField();
            }

            if (args.PropertyName == nameof(Options.Resolution) && Options.Mode != "CDU")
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

        // 비가시 Report는 편집용 버퍼만 버린다. 게시 이미지와 수치 필드, 카메라/선택 상태는 보존한다.
        public void SetActive(bool active)
        {
            if (_active == active || IsDisposed)
            {
                return;
            }
            _active = active;
            if (!active)
            {
                CancelField();
                if (!_isPreview)
                {
                    _baseSurface?.DiscardPixels();
                    _selectionSurface?.DiscardPixels();
                    _selectionRaster = null;
                    _cduPixels = null;
                }
                return;
            }

            if (Options.Mode == "CDU" && (_field == null || _fieldResolution != Options.Resolution))
            {
                RenderBase();
            }
            if (_selectionNeedsPublish)
            {
                DrawSelectionLayer();
            }
        }

        // 변경된 데이터나 해상도만 수치 계산을 다시 요청한다. 색상 변경은 기존 필드를 재사용한다.
        private bool TryUpdateCduBitmap()
        {
            if (_field == null || _fieldResolution != Options.Resolution)
            {
                if (_active && _fieldRequest == null)
                {
                    var request = _fieldRequest = new CancellationTokenSource();
                    var job = BuildFieldAsync(Options.Resolution, request);
                    _fieldTasks = _fieldTasks == null || _fieldTasks.IsCompleted ? job : Task.WhenAll(_fieldTasks, job);
                }

                return false;
            }

            if ((_cduPixels != null || (_isPreview && _previewColorValid)) && _colorMinimum == _minimum && _colorMaximum == _maximum && _colorPalette == Options.Palette)
            {
                return true;
            }

            if (_isPreview)
            {
                if (_previewSurface == null || _previewSurface.PixelWidth != _field.Size)
                {
                    _previewSurface?.Dispose();
                    _previewSurface = NewBitmap(_field.Size);
                }

                _cduPixels = _previewSurface.Pixels;
            }
            else
            {
                // Report의 내부 수치 필드는 최종 합성 맵의 입력일 뿐, 별도의 PNG가 아니다.
                _cduPixels ??= new int[_field.Size * _field.Size];
            }

            _field.ColorizeTo(_cduPixels, _minimum, _maximum, Options.Palette);
            if (_isPreview)
            {
                _previewSurface.Publish();
                _previewSurface.DiscardPixels();
                _cduPixels = null;
                _previewColorValid = true;
            }
            _colorMinimum = _minimum;
            _colorMaximum = _maximum;
            _colorPalette = Options.Palette;
            ColorBuilds++;
            return true;
        }

        private async Task BuildFieldAsync(int resolution, CancellationTokenSource request)
        {
            // 기존 MapSample의 좌표 집계 결과를 그대로 사용한다. UI 경로에서 보간 모델 준비와 필드 계산을 비동기로 수행한다.
            try
            {
                var samples = _samples.Select(sample => (sample.Position, sample.Average)).ToArray();
                var field = await CduField.CreateAsync(samples, _die, resolution, request.Token);
                if (IsDisposed || !ReferenceEquals(_fieldRequest, request) || request.IsCancellationRequested)
                {
                    return;
                }

                _field = field;
                _fieldResolution = resolution;
                _cduPixels = null;
                FieldBuilds++;
                _fieldRequest = null;
                if (Options.Mode == "CDU")
                {
                    RenderBase();
                }
            }
            catch (OperationCanceledException) when (request.IsCancellationRequested)
            {
            }
            catch (Exception error)
            {
                Console.Error.WriteLine(error);
            }
            finally
            {
                if (ReferenceEquals(_fieldRequest, request))
                {
                    _fieldRequest = null;
                }

                request.Dispose();
            }
        }

        private void CancelField()
        {
            var request = _fieldRequest;
            _fieldRequest = null;
            request?.Cancel();
        }

        private void RenderBase()
        {
            _minimum = Options.Minimum;
            _maximum = Options.Maximum;
            bool cdu = Options.Mode == "CDU";
            if (cdu && !TryUpdateCduBitmap())
            {
                // 현재 데이터에 대한 계산이 완료될 때까지 이전 CDU 결과를 표시하지 않는다.
                Image = null;
                OnPropertyChanged(nameof(Image));
                return;
            }

            // 미리보기는 색상 필드만 필요하다. Report 전용 영역/선택 비트맵을 생성하지 않는다.
            if (_isPreview && cdu)
            {
                Image = _previewSurface.Source;
            }
            else
            {
                var bitmap = _baseSurface ??= NewBitmap(SurfaceSize);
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
                            // 계측점 자체를 결함으로 표현하지 않는다. 합성 주의 위치만 별도 색상/크기로 구분한다.
                            bool weak = sample.First.IsWeakPoint;
                            DrawPoint(bitmap, x, y, RasterColor.FromRgb(weak ? 0x963c23u : 0x536879u), weak ? 4 : 2, false);
                            DrawPoint(bitmap, x, y, RasterColor.FromRgb(weak ? 0xf7b75cu : 0xf8fafcu), weak ? 2 : 1, false);
                        }
                    }
                }

                bitmap.Publish();
                if (!_isPreview)
                {
                    bitmap.DiscardPixels();
                }
                Image = bitmap.Source;
                if (Options.Mode == "Heat")
                {
                    ColorBuilds++;
                }
            }

            BaseBuilds++;
            OnPropertyChanged(nameof(Image));
            OnPropertyChanged(nameof(Status));
        }

        private void DrawMapBackground(RasterSurface bitmap, bool cdu)
        {
            var pixels = bitmap.Pixels;
            int size = bitmap.PixelWidth;
            int fieldSize = cdu ? _field.Size : 0;
            int[] field = cdu ? _cduPixels : null;
            int outline = RasterColor.FromRgb(0x889586u);
            int background = RasterColor.FromRgb(0xeff0e8u);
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
                    pixels[y * size + x] = !inside ? 0 : boundary ? outline : cdu ? field[sourceY * fieldSize + x * fieldSize / size] : background;
                }
            }
        }

        private int HeatColor(double value)
        {
            double t = Math.Max(0, Math.Min(1, (value - _minimum) / (_maximum - _minimum)));
            // 66차의 구획별 색상 표현. 실제 제품 측정 색상은 아니다.
            return RasterColor.Heat(t);
        }

        private void DrawRegion(RasterSurface bitmap, MapRegionSample region, string mode)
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
            int color = mode == "Heat" ? HeatColor(region.Average) : RasterColor.FromRgb(0xd1d8d0u);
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

        private void RebuildSelectionIndex(IReadOnlySet<int> selected)
        {
            _sampleSelectionCounts.Clear();
            _regionSelectionCounts.Clear();

            if (selected != null)
            {
                foreach (int id in selected)
                {
                    ChangeSelection(id, 1);
                }
            }

            DrawSelectionLayer();
        }

        // 중첩된 계측 ID가 같은 시각 요소를 가리키더라도 첫 선택/마지막 해제 때만 화면이 변한다.
        private bool ChangeSelection(int id, int direction, bool render = false)
        {
            if (!_sampleById.TryGetValue(id, out var sample))
            {
                return false;
            }

            _sampleSelectionCounts.TryGetValue(sample, out int oldCount);
            int count = oldCount + direction;
            if (count < 0)
            {
                throw new InvalidOperationException("Selection index is out of sync.");
            }

            if (count == 0)
            {
                _sampleSelectionCounts.Remove(sample);
            }
            else
            {
                _sampleSelectionCounts[sample] = count;
            }

            if ((oldCount == 0) == (count == 0))
            {
                return false;
            }

            var region = _regionBySample[sample];
            _regionSelectionCounts.TryGetValue(region, out int oldRegionCount);
            int regionCount = oldRegionCount + (count == 0 ? -1 : 1);
            if (regionCount == 0)
            {
                _regionSelectionCounts.Remove(region);
            }
            else
            {
                _regionSelectionCounts[region] = regionCount;
            }

            if (!render)
            {
                // 현재 표시 모드에서 보이는 선택의 변화만 게시 대상으로 기록한다.
                return ShowDefects || (oldRegionCount == 0) != (regionCount == 0);
            }

            if (ShowDefects)
            {
                return _selectionRaster.Ring(_selectionSurface.Pixels, Pixel(sample.Position.X, SurfaceSize),
                    Pixel(sample.Position.Y, SurfaceSize), count == 0 ? -1 : 1);
            }

            return (oldRegionCount == 0) != (regionCount == 0)
                && RasterRegion(_selectionSurface.Pixels, region, regionCount == 0 ? -1 : 1);
        }

        public void ApplySelection(SelectionDelta delta)
        {
            if (_isPreview || IsDisposed)
            {
                return;
            }

            if (!delta.HasSelectionChanges)
            {
                return;
            }

            // Large explicit Report clears can discard derived counts in one operation.
            // Small changes keep the incremental raster path; 1024 is a cost heuristic.
            if (delta.ClearedAllSelection && delta.Added.Count == 0 && delta.Removed.Count >= 1024)
            {
                if (_sampleSelectionCounts.Count != 0)
                    RebuildSelectionIndex(null);
                return;
            }

            bool render = _active;
            if (render && (_selectionRaster == null || _selectionSurface?.HasPixels != true))
            {
                PopulateSelectionLayer();
            }

            bool changed = false;
            foreach (int id in delta.Removed)
            {
                changed |= ChangeSelection(id, -1, render);
            }

            foreach (int id in delta.Added)
            {
                changed |= ChangeSelection(id, 1, render);
            }

            if (changed)
            {
                if (render)
                {
                    PublishSelection(_selectionSurface);
                }
                else
                {
                    _selectionNeedsPublish = true;
                }
            }
        }

        private void DrawSelectionLayer()
        {
            if (_isPreview)
            {
                return;
            }

            if (!_active)
            {
                _selectionNeedsPublish = true;
                return;
            }

            PopulateSelectionLayer();
            PublishSelection(_selectionSurface);
        }

        private void PopulateSelectionLayer()
        {
            var bitmap = _selectionSurface ??= NewBitmap(SurfaceSize);
            _selectionRaster ??= new MapSelectionRaster(SurfaceSize);
            _selectionRaster.Clear(bitmap.Pixels);
            if (ShowDefects)
            {
                foreach (var sample in _sampleSelectionCounts.Keys)
                {
                    _selectionRaster.Ring(bitmap.Pixels, Pixel(sample.Position.X, SurfaceSize),
                        Pixel(sample.Position.Y, SurfaceSize), 1);
                }
            }
            else
            {
                foreach (var region in _regionSelectionCounts.Keys)
                {
                    RasterRegion(bitmap.Pixels, region, 1);
                }
            }

        }

        private void PublishSelection(RasterSurface bitmap)
        {
            bitmap.Publish();
            _selectionNeedsPublish = false;
            SelectionImage = bitmap.Source;
            SelectionBuilds++;
            OnPropertyChanged(nameof(SelectionImage));
            OnPropertyChanged(nameof(Status));
        }

        private bool RasterRegion(int[] pixels, MapRegionSample region, int direction)
        {
            int half = Math.Max(1, (int)(CellSize * (SurfaceSize - 1) / 4) - 2);
            return _selectionRaster.Border(pixels, Pixel(region.Position.X, SurfaceSize),
                Pixel(region.Position.Y, SurfaceSize), half, direction);
        }

        private static RasterSurface NewBitmap(int size) => new RasterSurface(size, size);

        private static int Pixel(double value, int size) => (int)Math.Round((value + 1) * (size - 1) / 2);

        private static void DrawPoint(RasterSurface bitmap, int x, int y, int color, int radius, bool ring)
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

        public Task CloseAsync() => ResourceCleanup.RunOnceAsync(ref _close, () => ResourceCleanup.CompleteAfterAsync(
            DisposeAndWaitAsync(), () => _fieldTasks ?? Task.CompletedTask));

        public void Release()
        {
            var baseSurface = _baseSurface;
            var selectionSurface = _selectionSurface;
            var previewSurface = _previewSurface;
            _baseSurface = _selectionSurface = _previewSurface = null;
            _sampleById = new PagedIdIndex<MapSample>();
            _sampleSelectionCounts.Clear();
            _regionBySample = new Dictionary<MapSample, MapRegionSample>();
            _regionSelectionCounts.Clear();
            _samples = Array.Empty<MapSample>();
            _weakPointCount = 0;
            _regions = Array.Empty<MapRegionSample>();
            _selectionRaster = null;
            _field = null;
            _cduPixels = null;
            _previewColorValid = false;
            Image = SelectionImage = null;
            ResourceCleanup.RunAll(
                CancelField,
                () => baseSurface?.Dispose(),
                () => selectionSurface?.Dispose(),
                () => previewSurface?.Dispose(),
                () => OnPropertyChanged(nameof(Image)),
                () => OnPropertyChanged(nameof(SelectionImage)),
                () => OnPropertyChanged(nameof(LocationSummary)),
                () => OnPropertyChanged(nameof(Samples)));
        }

        protected override void DisposeManagedObjects() => Release();
        #endregion
    }
}
