using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Globalization;
using System.Linq;
using System.Threading.Tasks;
using System.Threading;
using System.Windows.Input;
using System.Windows.Media.Imaging;
using System.Windows.Media;
using System.Windows;
using IndependentDemo.Core;

namespace IndependentDemo.Visualization
{
    // 계측 위치, 기본 비트맵, 선택 상태와 화면 이동을 서로 다른 갱신 경계로 관리한다.
    public sealed class PlotView : FrameworkElement
    {
        private sealed class DefectPoint
        {
            public Point Position;
            public int[] Ids;
            public double Value;
        }

        private sealed class PointGroup
        {
            public Point Position;
            public Rect Bounds;
            public DefectPoint[] Defects;
            public int[] Ids;
            public int ImageId;
            public int Die;
            public double Value;
        }

        private sealed class MapRegion
        {
            public int Lot;
            public Rect Bounds;
        }

        private static readonly Typeface ValueTypeface = new Typeface("Consolas");
        private static readonly Brush[] HeatBrushes = CreateHeatBrushes();
        private readonly Dictionary<int, BitmapSource> _tiles = new Dictionary<int, BitmapSource>();
        private AnalysisState _state;
        private WaferMapViewModel _mapModel;
        private PointGroup[] _points = Array.Empty<PointGroup>();
        private MapRegion[] _regions = Array.Empty<MapRegion>();
        private BitmapSource _base;
        private (int? Lot, int? Die, int Exclusions, double Width, double Height,
            bool Chart, bool Detail, string Mode, double Minimum,
            double Maximum, int Resolution, bool Defects)? _baseKey;
        private CancellationTokenSource _load;
        private int _generation;
        private double _zoom = 1;
        private Vector _pan;
        private Point? _start;
        private Vector _panStart;
        private bool _moving;

        public bool IsChart { get; set; }
        public bool IsDie { get; set; }
        public Func<int, BitmapSource> ImageLoader { get; set; }
        public int BaseBuilds { get; private set; }
        public int OverlayDraws { get; private set; }

        #region DependencyProperties
        public static readonly DependencyProperty SelectionCommandProperty = DependencyProperty.Register(
            nameof(SelectionCommand), typeof(ICommand), typeof(PlotView));
        public ICommand SelectionCommand
        {
            get => (ICommand)GetValue(SelectionCommandProperty);
            set => SetValue(SelectionCommandProperty, value);
        }

        public static readonly DependencyProperty DieFocusCommandProperty = DependencyProperty.Register(
            nameof(DieFocusCommand), typeof(ICommand), typeof(PlotView));
        public ICommand DieFocusCommand
        {
            get => (ICommand)GetValue(DieFocusCommandProperty);
            set => SetValue(DieFocusCommandProperty, value);
        }

        public static readonly DependencyProperty MoveModeProperty = DependencyProperty.Register(
            nameof(MoveMode), typeof(bool), typeof(PlotView), new PropertyMetadata(false));
        public bool MoveMode
        {
            get => (bool)GetValue(MoveModeProperty);
            set => SetValue(MoveModeProperty, value);
        }

        public static readonly DependencyProperty ShowDefectsProperty = DependencyProperty.Register(
            nameof(ShowDefects), typeof(bool), typeof(PlotView),
            new PropertyMetadata(true, (source, args) => ((PlotView)source).InvalidateBase()));
        public bool ShowDefects
        {
            get => (bool)GetValue(ShowDefectsProperty);
            set => SetValue(ShowDefectsProperty, value);
        }

        public static readonly DependencyProperty ViewportRevisionProperty = DependencyProperty.Register(
            nameof(ViewportRevision), typeof(int), typeof(PlotView),
            new PropertyMetadata(0, (source, args) => ((PlotView)source).ResetViewport()));
        public int ViewportRevision
        {
            get => (int)GetValue(ViewportRevisionProperty);
            set => SetValue(ViewportRevisionProperty, value);
        }
        #endregion

        private static void ExecuteCommand(ICommand command, object parameter)
        {
            if (command?.CanExecute(parameter) == true)
            {
                command.Execute(parameter);
            }
        }

        public WaferMapViewModel MapModel
        {
            get => _mapModel;
            set
            {
                if (ReferenceEquals(_mapModel, value))
                {
                    return;
                }

                if (_mapModel != null)
                {
                    _mapModel.Options.PropertyChanged -= OptionChanged;
                }

                _mapModel = value;
                if (_mapModel != null)
                {
                    _mapModel.Options.PropertyChanged += OptionChanged;
                }

                InvalidateBase();
            }
        }

        private OptionViewModel Options => _mapModel?.Options;

        private static Brush[] CreateHeatBrushes()
        {
            return Enumerable.Range(0, 256).Select(index =>
            {
                double t = index / 255.0;
                var brush = new SolidColorBrush(Color.FromRgb(
                    (byte)(40 + t * 200), (byte)(160 - t * 60), (byte)(220 - t * 170)));
                brush.Freeze();
                return (Brush)brush;
            }).ToArray();
        }

        private void OptionChanged(object sender, PropertyChangedEventArgs e)
        {
            if (e.PropertyName == nameof(OptionViewModel.Digits))
            {
                InvalidateVisual();
                return;
            }

            InvalidateBase();
        }

        private void InvalidateBase()
        {
            _baseKey = null;
            InvalidateVisual();
        }

        public void SetData(AnalysisState state)
        {
            if (!ReferenceEquals(_state, state))
            {
                CancelTiles();
                _tiles.Clear();
                _base = null;
                _baseKey = null;
                _points = Array.Empty<PointGroup>();
                _regions = Array.Empty<MapRegion>();
                _zoom = 1;
                _pan = new Vector();
                _state = state;
            }

            // 선택 메시지는 동일 데이터 집합을 전달한다. 기본 비트맵을 무효화하지 않는다.
            InvalidateVisual();
        }

        public void ResetViewport()
        {
            _zoom = 1;
            _pan = new Vector();
            InvalidateVisual();
        }

        private void CancelTiles()
        {
            _generation++;
            var previous = _load;
            _load = null;
            previous?.Cancel();
        }

        private Matrix Camera
        {
            get
            {
                double zoom = IsChart ? 1 : _zoom;
                double x = ActualWidth * (1 - zoom) / 2 + _pan.X;
                double y = ActualHeight * (1 - zoom) / 2 + _pan.Y;
                return new Matrix(zoom, 0, 0, zoom, x, y);
            }
        }

        private Point ToMap(Point screen)
        {
            var inverse = Camera;
            inverse.Invert();
            return inverse.Transform(screen);
        }

        protected override void OnRender(DrawingContext dc)
        {
            var bounds = new Rect(0, 0, ActualWidth, ActualHeight);
            dc.DrawRectangle(Brushes.WhiteSmoke, null, bounds);
            if (_state == null || ActualWidth < 30 || ActualHeight < 30)
            {
                return;
            }

            var key = (_state.Lot, IsChart || IsDie ? _state.Die : null,
                _state.ExclusionVersion, ActualWidth, ActualHeight, IsChart, IsDie,
                Options?.Mode ?? "Heat",
                Options?.Minimum ?? 27, Options?.Maximum ?? 35,
                Options?.Resolution ?? 72, ShowDefects);

            // 이동·확대·선택은 이 키에 포함하지 않는다. 기존 장면을 다시 사용한다.
            if (_base == null || !_baseKey.HasValue || !_baseKey.Value.Equals(key))
            {
                Rebuild();
                _baseKey = key;
            }

            ClampPan();
            dc.PushClip(new RectangleGeometry(bounds));
            dc.PushTransform(new MatrixTransform(Camera));
            dc.DrawImage(_base, bounds);
            dc.Pop();

            DrawLabels(dc);
            DrawSelection(dc);
            dc.Pop();
        }

        private void DrawSelection(DrawingContext dc)
        {
            var pen = (Pen)FindResource("SelectionPen");
            var camera = Camera;
            foreach (var group in _points)
            {
                if (!IsChart && !IsDie && _state.Die.HasValue && group.Die == _state.Die.Value)
                {
                    var outline = (Pen)FindResource("WaferOutline");
                    dc.DrawRectangle(null, outline, new Rect(camera.Transform(group.Bounds.TopLeft),
                        camera.Transform(group.Bounds.BottomRight)));
                }

                if (!group.Ids.Any(_state.IsSelected))
                {
                    continue;
                }

                if (IsChart)
                {
                    dc.DrawEllipse(null, pen, group.Position, 4, 4);
                    continue;
                }

                if (!ShowDefects)
                {
                    dc.DrawRectangle(null, pen, new Rect(camera.Transform(group.Bounds.TopLeft),
                        camera.Transform(group.Bounds.BottomRight)));
                    continue;
                }

                foreach (var defect in group.Defects)
                {
                    if (!defect.Ids.Any(_state.IsSelected))
                    {
                        continue;
                    }

                    // 선택 표시는 화면 좌표에서 그려 확대해도 선 두께와 강조 크기를 일정하게 유지한다.
                    var point = camera.Transform(defect.Position);
                    dc.DrawLine(pen, new Point(point.X - 5, point.Y), new Point(point.X + 5, point.Y));
                    dc.DrawLine(pen, new Point(point.X, point.Y - 5), new Point(point.X, point.Y + 5));
                }
            }

            if (!_moving && _start.HasValue && IsMouseCaptured)
            {
                dc.DrawRectangle(null, pen, new Rect(_start.Value, Mouse.GetPosition(this)));
            }

            OverlayDraws++;
        }

        private void Rebuild()
        {
            CancelTiles();
            var rows = _state.All.Where(row => !_state.IsExcluded(row.Id) &&
                (!_state.Lot.HasValue || row.Lot == _state.Lot.Value) &&
                (!(IsChart || IsDie) || row.Die == (_state.Die ?? 0) ||
                    (IsChart && !_state.Die.HasValue))).ToArray();

            if (IsChart)
            {
                BuildChart(rows);
            }
            else
            {
                BuildMap(rows);
            }

            RenderBase();
            if (!IsChart && Options?.Mode == "Image" && ImageLoader != null)
            {
                var ids = _points.Select(point => point.ImageId).Distinct()
                    .Where(id => !_tiles.ContainsKey(id)).ToArray();
                if (ids.Length > 0)
                {
                    LoadTiles(ids);
                }
            }
        }

        private void BuildChart(Measurement[] rows)
        {
            double width = ActualWidth - 26;
            double height = ActualHeight - 26;
            int count = Math.Max(1, rows.Length - 1);
            _points = rows.Select((row, index) => new
            {
                Row = row,
                X = (int)(index * width / count),
                Y = (int)((36 - row.CD) * height / 14)
            }).GroupBy(point => new { point.X, point.Y })
              .Select(group => new PointGroup
              {
                  Position = new Point(13 + group.Key.X, 13 + group.Key.Y),
                  Ids = group.Select(point => point.Row.Id).ToArray(),
                  Value = group.Average(point => point.Row.CD)
              }).ToArray();
        }

        private void BuildMap(Measurement[] rows)
        {
            int[] lots = _state.Lot.HasValue ? new[] { _state.Lot.Value } : new[] { 0, 1 };
            double diameter = Math.Max(1, Math.Min(ActualWidth / lots.Length - 26, ActualHeight - 26));
            _regions = lots.Select((lot, index) => new MapRegion
            {
                Lot = lot,
                Bounds = new Rect(ActualWidth * (index + 0.5) / lots.Length - diameter / 2,
                    (ActualHeight - diameter) / 2, diameter, diameter)
            }).ToArray();

            var regions = _regions.ToDictionary(region => region.Lot);
            _points = rows.GroupBy(row => new
            {
                row.Lot,
                Region = MapCoordinates.Region(row, IsDie)
            }).Select(group =>
            {
                var bounds = regions[group.Key.Lot].Bounds;
                var position = ToScreen(group.Key.Region, bounds);
                double cell = MapCoordinates.CellSize(IsDie) * bounds.Width / 2;
                double size = Math.Max(1, cell - 2);
                var first = group.First();
                return new PointGroup
                {
                    Position = position,
                    Bounds = new Rect(position.X - size / 2, position.Y - size / 2, size, size),
                    Ids = group.Select(row => row.Id).ToArray(),
                    Defects = group.GroupBy(row => MapCoordinates.Defect(row, IsDie))
                        .Select(defect => new DefectPoint
                        {
                            Position = ToScreen(defect.Key, bounds),
                            Ids = defect.Select(row => row.Id).ToArray(),
                            Value = defect.Average(row => row.CD)
                        }).ToArray(),
                    ImageId = first.Id,
                    Die = first.Die,
                    Value = group.Average(row => row.CD)
                };
            }).ToArray();
        }

        private static Point ToScreen(MapPosition position, Rect bounds)
        {
            return new Point(bounds.X + (position.X + 1) * bounds.Width / 2,
                bounds.Y + (position.Y + 1) * bounds.Height / 2);
        }

        private void RenderBase()
        {
            var visual = new DrawingVisual();
            using (var dc = visual.RenderOpen())
            {
                dc.DrawRectangle(Brushes.WhiteSmoke, null, new Rect(0, 0, ActualWidth, ActualHeight));
                string mode = Options?.Mode ?? "Heat";
                if (!IsChart)
                {
                    DrawMapBackground(dc, mode);
                }

                var defectBrush = (Brush)FindResource("DefectBrush");
                var defectOutline = (Pen)FindResource("DefectOutline");
                foreach (var group in _points)
                {
                    var brush = GetHeatBrush(group.Value);
                    if (IsChart)
                    {
                        dc.DrawEllipse(brush, null, group.Position, 2, 2);
                        continue;
                    }

                    if (mode != "CDU")
                    {
                        dc.DrawRectangle(mode == "Heat" ? brush : Brushes.LightGray, null, group.Bounds);
                    }

                    if (mode == "Image" && _tiles.TryGetValue(group.ImageId, out var tile) && tile != null)
                    {
                        dc.DrawImage(tile, group.Bounds);
                    }

                    if (ShowDefects)
                    {
                        foreach (var defect in group.Defects)
                        {
                            dc.DrawEllipse(defectBrush, defectOutline, defect.Position, 2, 2);
                        }
                    }


                }
            }

            // RenderTargetBitmap 자체를 Freeze하여 불필요한 전체 비트맵 복사를 피한다.
            var target = new RenderTargetBitmap(
                Math.Max(1, (int)Math.Ceiling(ActualWidth)),
                Math.Max(1, (int)Math.Ceiling(ActualHeight)), 96, 96, PixelFormats.Pbgra32);
            target.Render(visual);
            target.Freeze();
            _base = target;
            BaseBuilds++;
        }

        private void DrawMapBackground(DrawingContext dc, string mode)
        {
            var outline = (Pen)FindResource("WaferOutline");
            foreach (var region in _regions)
            {
                if (mode == "CDU" && _mapModel != null)
                {
                    // 미리보기에서 사용한 동일한 Map ViewModel의 수치 필드·색상 캐시를 사용한다.
                    var bitmap = _mapModel.GetCduBitmap(_state, region.Lot, IsDie ? (_state.Die ?? 0) : (int?)null);
                    dc.DrawImage(bitmap, region.Bounds);
                }

                var bounds = region.Bounds;
                if (IsDie)
                {
                    dc.DrawRectangle(null, outline, bounds);
                }
                else
                {
                    dc.DrawEllipse(null, outline, new Point(bounds.X + bounds.Width / 2,
                        bounds.Y + bounds.Height / 2), bounds.Width / 2, bounds.Height / 2);
                }
            }
        }

        private Brush GetHeatBrush(double value)
        {
            double minimum = Options?.Minimum ?? 27;
            double maximum = Options?.Maximum ?? 35;
            double t = Math.Max(0, Math.Min(1, (value - minimum) / (maximum - minimum)));
            return HeatBrushes[(int)Math.Round(t * 255)];
        }

        // 수치 표기는 화면 좌표에 그린다. 확대하면 개별 계측값이 나타나며,
        // 자릿수 변경은 보간·기본 비트맵의 재생성을 요구하지 않는다.
        private void DrawLabels(DrawingContext dc)
        {
            int digits = Options?.Digits ?? 2;
            if (IsChart || digits < 0)
            {
                return;
            }

            var camera = Camera;
            var viewport = new Rect(0, 0, ActualWidth, ActualHeight);
            foreach (var group in _points)
            {
                var bounds = new Rect(camera.Transform(group.Bounds.TopLeft),
                    camera.Transform(group.Bounds.BottomRight));
                if (!viewport.IntersectsWith(bounds))
                {
                    continue;
                }

                if (ShowDefects && bounds.Width >= (IsDie ? 110 : 210))
                {
                    foreach (var defect in group.Defects)
                    {
                        var point = camera.Transform(defect.Position);
                        if (viewport.Contains(point))
                        {
                            DrawNumber(dc, defect.Value, digits, new Point(point.X + 4, point.Y - 12));
                        }
                    }
                }
                else if (bounds.Width > 35)
                {
                    DrawNumber(dc, group.Value, digits, new Point(bounds.X + 2, bounds.Bottom - 13));
                }
            }
        }

        private static void DrawNumber(DrawingContext dc, double value, int digits, Point position)
        {
            var text = new FormattedText(value.ToString($"F{digits}", CultureInfo.InvariantCulture),
                CultureInfo.InvariantCulture, FlowDirection.LeftToRight,
                ValueTypeface, 10, Brushes.Black, 1.0);
            dc.DrawRectangle(Brushes.WhiteSmoke, null,
                new Rect(position.X, position.Y, text.Width + 2, text.Height));
            dc.DrawText(text, position);
        }

        private async void LoadTiles(int[] ids)
        {
            int generation = _generation;
            var cancel = new CancellationTokenSource();
            _load = cancel;
            var loader = ImageLoader;

            try
            {
                foreach (int id in ids)
                {
                    cancel.Token.ThrowIfCancellationRequested();
                    var result = await Task.Run(() => loader(id), cancel.Token);
                    if (cancel.IsCancellationRequested || generation != _generation || _state == null)
                    {
                        return;
                    }

                    _tiles[id] = result;
                }

                if (!cancel.IsCancellationRequested && generation == _generation && _state != null)
                {
                    RenderBase();
                    InvalidateVisual();
                }
            }
            catch (OperationCanceledException)
            {
                // 데이터 또는 표시 모드가 바뀐 요청은 최신 화면에 반영하지 않는다.
            }
            catch (Exception ex)
            {
                System.Diagnostics.Debug.WriteLine(ex);
            }
            finally
            {
                if (ReferenceEquals(_load, cancel))
                {
                    _load = null;
                }

                cancel.Dispose();
            }
        }

        protected override void OnMouseWheel(MouseWheelEventArgs e)
        {
            if (IsChart)
            {
                return;
            }

            double old = _zoom;
            _zoom = Math.Max(1, Math.Min(4, _zoom * (e.Delta > 0 ? 1.15 : 1 / 1.15)));
            var offset = e.GetPosition(this) - new Point(ActualWidth / 2, ActualHeight / 2);
            _pan = offset - (offset - _pan) * (_zoom / old);
            ClampPan();
            InvalidateVisual();
            e.Handled = true;
        }

        private void ClampPan()
        {
            double x = ActualWidth * (_zoom - 1) / 2;
            double y = ActualHeight * (_zoom - 1) / 2;
            _pan = new Vector(Math.Max(-x, Math.Min(x, _pan.X)), Math.Max(-y, Math.Min(y, _pan.Y)));
        }

        protected override void OnMouseLeftButtonDown(MouseButtonEventArgs e)
        {
            if (_state == null)
            {
                return;
            }

            _start = e.GetPosition(this);
            _moving = !IsChart && (MoveMode || Keyboard.Modifiers.HasFlag(ModifierKeys.Shift));
            _panStart = _pan;
            CaptureMouse();
            InvalidateVisual();
        }

        protected override void OnMouseMove(MouseEventArgs e)
        {
            if (!_start.HasValue)
            {
                return;
            }

            if (_moving)
            {
                _pan = _panStart + (e.GetPosition(this) - _start.Value);
                ClampPan();
            }

            InvalidateVisual();
        }

        protected override void OnLostMouseCapture(MouseEventArgs e)
        {
            _start = null;
            _moving = false;
            InvalidateVisual();
        }

        protected override void OnMouseLeftButtonUp(MouseButtonEventArgs e)
        {
            if (!_start.HasValue)
            {
                return;
            }

            var start = _start.Value;
            var end = e.GetPosition(this);
            bool wasMoving = _moving;
            _start = null;
            _moving = false;
            ReleaseMouseCapture();

            if (!wasMoving)
            {
                SelectAt(start, end);
            }

            InvalidateVisual();
        }

        private void SelectAt(Point screenStart, Point screenEnd)
        {
            // 카메라의 역변환을 사용하여 확대·이동 이후에도 같은 계측 ID를 찾는다.
            var start = ToMap(screenStart);
            var end = ToMap(screenEnd);
            var area = new Rect(start, end);
            bool click = (screenEnd - screenStart).Length < 5;
            bool toggle = Keyboard.Modifiers.HasFlag(ModifierKeys.Control);

            if (!IsChart && ShowDefects)
            {
                var points = _points.SelectMany(group => group.Defects);
                var hits = click
                    ? points.Where(point => (point.Position - end).Length < 7 / _zoom)
                        .OrderBy(point => (point.Position - end).Length).Take(1)
                    : points.Where(point => area.Contains(point.Position));
                var ids = hits.SelectMany(point => point.Ids).Distinct().ToArray();
                if (ids.Length > 0)
                {
                    ExecuteCommand(SelectionCommand, (ids, toggle));
                    return;
                }
            }

            IEnumerable<PointGroup> groups;
            if (click)
            {
                groups = IsChart
                    ? _points.Where(group => (group.Position - end).Length < 9)
                        .OrderBy(group => (group.Position - end).Length).Take(1)
                    : _points.Where(group => group.Bounds.Contains(end)).Take(1);
            }
            else
            {
                groups = _points.Where(group => IsChart
                    ? area.Contains(group.Position) : area.IntersectsWith(group.Bounds));
            }

            if (!IsChart && !IsDie && click && !toggle)
            {
                var focused = groups.FirstOrDefault();
                if (focused != null)
                {
                    ExecuteCommand(DieFocusCommand, focused.Die);
                    return;
                }
            }

            ExecuteCommand(SelectionCommand, (groups.SelectMany(group => group.Ids).Distinct().ToArray(), toggle));
        }
    }
}
