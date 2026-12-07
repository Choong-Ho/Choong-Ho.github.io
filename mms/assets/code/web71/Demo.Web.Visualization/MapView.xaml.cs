using System;
using System.ComponentModel;
using System.Diagnostics.CodeAnalysis;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 카메라/히트 테스트는 View. 선택·필터 판단은 ReportSession의 ReactiveCommand로 넘긴다.
    public partial class MapView : UserControl, IPointerGestureTarget, IPointerWheelTarget
    {
        #region Fields
        private Point _start, _last;
        private bool _dragPan;
        private bool _dragZoom;
        private bool _dragToggle;
        private bool _openOriginalOnClick;
        private bool _focusOnDoubleClick;
        private bool _labelsQueued;
        private bool _loaded;
        private WaferMapViewModel _attached;
        private double _size = 228;
        private readonly MapLabelLayout _labelLayout = new MapLabelLayout();
        private readonly Brush _labelBackground = new SolidColorBrush(Color.FromArgb(230, 250, 249, 245));
        private bool IsPanning => ModeSelector.SelectedIndex == 1;
        #endregion

        #region Properties
        public static readonly DependencyProperty ModelProperty = DependencyProperty.Register(nameof(Model), typeof(WaferMapViewModel), typeof(MapView), new PropertyMetadata(null, OnModelChanged));

        public WaferMapViewModel Model
        {
            get => (WaferMapViewModel)GetValue(ModelProperty);
            set => SetValue(ModelProperty, value);
        }

        public static readonly DependencyProperty PointCommandProperty = DependencyProperty.Register(nameof(PointCommand), typeof(ICommand), typeof(MapView), new PropertyMetadata(null));

        public ICommand PointCommand
        {
            get => (ICommand)GetValue(PointCommandProperty);
            set => SetValue(PointCommandProperty, value);
        }

        public static readonly DependencyProperty RegionCommandProperty = DependencyProperty.Register(nameof(RegionCommand), typeof(ICommand), typeof(MapView), new PropertyMetadata(null));

        public ICommand RegionCommand
        {
            get => (ICommand)GetValue(RegionCommandProperty);
            set => SetValue(RegionCommandProperty, value);
        }

        public static readonly DependencyProperty OriginalImageCommandProperty = DependencyProperty.Register(nameof(OriginalImageCommand), typeof(ICommand), typeof(MapView), new PropertyMetadata(null));

        public ICommand OriginalImageCommand
        {
            get => (ICommand)GetValue(OriginalImageCommandProperty);
            set => SetValue(OriginalImageCommandProperty, value);
        }

        public static readonly DependencyProperty FocusCommandProperty = DependencyProperty.Register(nameof(FocusCommand), typeof(ICommand), typeof(MapView), new PropertyMetadata(null));

        public ICommand FocusCommand
        {
            get => (ICommand)GetValue(FocusCommandProperty);
            set => SetValue(FocusCommandProperty, value);
        }

        public static readonly DependencyProperty IsDieProperty = DependencyProperty.Register(nameof(IsDie), typeof(bool), typeof(MapView), new PropertyMetadata(false));

        public bool IsDie
        {
            get => (bool)GetValue(IsDieProperty);
            set => SetValue(IsDieProperty, value);
        }

        public static readonly DependencyProperty LotProperty = DependencyProperty.Register(nameof(Lot), typeof(int), typeof(MapView), new PropertyMetadata(0));

        public int Lot
        {
            get => (int)GetValue(LotProperty);
            set => SetValue(LotProperty, value);
        }
        #endregion

        #region Constructors
        [DynamicDependency(nameof(ZoomIn), typeof(MapView))]
        [DynamicDependency(nameof(ZoomOut), typeof(MapView))]
        [DynamicDependency(nameof(Reset), typeof(MapView))]
        public MapView()
        {
            InitializeComponent();
            VisualLifetimeProbe.Track("MapView", this);
            Loaded += (s, e) =>
            {
                _loaded = true;
                Attach();
                UpdateCameraState();
                if (_attached == null)
                {
                    RenderLabels();
                }
            };
            Unloaded += (s, e) =>
            {
                _loaded = false;
                CancelInput();
                Attach();
            };
        }
        #endregion

        #region Methods
        private void OnMapSizeChanged(object sender, SizeChangedEventArgs args)
        {
            if (Viewport == null || args.NewSize.Width <= 0)
            {
                return;
            }
            double next = Math.Max(1, Math.Min(440, args.NewSize.Width));
            if (Math.Abs(next - _size) < 0.5)
            {
                return;
            }
            CancelInput();
            double ratio = next / _size;
            _size = next;
            Translation.X *= ratio;
            Translation.Y *= ratio;
            Viewport.Width = Viewport.Height = next;
            Surface.Width = Surface.Height = next;
            ViewportClip.Rect = new Rect(0, 0, next, next);
            ClampPan();
            QueueLabels();
        }

        private static void OnModelChanged(DependencyObject source, DependencyPropertyChangedEventArgs args) => ((MapView)source).Attach();

        private void Attach()
        {
            var next = _loaded ? Model : null;
            if (ReferenceEquals(_attached, next))
            {
                return;
            }

            CancelInput();
            if (_attached != null)
            {
                _attached.PropertyChanged -= Refresh;
            }

            _attached = next;
            if (_attached != null)
            {
                _attached.PropertyChanged += Refresh;
            }

            Refresh(null, null);
            if (_loaded) UpdateCameraState();
        }

        private void Refresh(object sender, PropertyChangedEventArgs e)
        {
            if (BaseImage == null)
            {
                return;
            }

            if (e == null || e.PropertyName == nameof(WaferMapViewModel.Image))
            {
                BaseImage.Source = _attached?.Image;
            }

            if (e == null || e.PropertyName == nameof(WaferMapViewModel.SelectionImage))
            {
                HighlightImage.Source = _attached?.SelectionImage;
            }

            // 상태 문자열은 실제 상태 통지에서만 읽는다. 선택/색상 이미지 통지마다
            // 동일한 문자열을 재생성하거나 공간 위치를 다시 순회하지 않는다.
            if (e == null || e.PropertyName == nameof(WaferMapViewModel.Status))
            {
                MapStatus.Text = _attached?.Status;
            }

            if (e == null || e.PropertyName == nameof(WaferMapViewModel.LocationSummary))
            {
                LocationStatus.Text = _attached?.LocationSummary;
            }

            if (e == null || e.PropertyName == nameof(WaferMapViewModel.Samples))
            {
                CancelInput();
                RenderLabels();
            }
        }

        // 영역/계측점의 수치를 표시할 때도 현재 Viewport 안의 라벨만 실체화한다.
        // 화면 이동과 확대는 기본 비트맵을 다시 생성하지 않는다.
        private void QueueLabels()
        {
            if (_labelsQueued)
            {
                return;
            }
            _labelsQueued = true;
            _ = RefreshLabelsAsync();
        }

        private async Task RefreshLabelsAsync()
        {
            await Task.Delay(16);
            _labelsQueued = false;
            if (_loaded)
            {
                RenderLabels();
            }
        }

        private void RenderLabels()
        {
            // OpenSilver marks the subtree as unloading before parent Unloaded.
            // Do not remove nested label children during that traversal.
            // The view owns only value labels; native detach releases their DOM.
            // A later load redraws/reuses them, or clears them when no model exists.
            if (!_loaded)
            {
                return;
            }

            if (_attached == null || _attached.Options.Digits < 0)
            {
                TrimLabels(0);
                Labels.Visibility = Visibility.Collapsed;
                return;
            }

            double zoom = Scale.ScaleX;
            double width = _attached.CellSize * _size / 2;
            bool defects = _attached.ShowDefects && width * zoom >= (IsDie ? 110 : 210);
            if (width * zoom < 31)
            {
                TrimLabels(0);
                Labels.Visibility = Visibility.Collapsed;
                return;
            }

            _labelLayout.Reset(_size);
            double radius = Math.Max(3, _size * zoom * 3 / 256);
            if (defects)
            {
                foreach (var sample in _attached.Samples)
                {
                    double x = (sample.Position.X + 1) * _size / 2 * zoom + Translation.X;
                    double y = (sample.Position.Y + 1) * _size / 2 * zoom + Translation.Y;
                    _labelLayout.MarkPoint(x, y, radius);
                }
            }

            int index = 0;
            string format = $"F{_attached.Options.Digits}";
            foreach (var region in _attached.Regions)
            {
                if (defects)
                {
                    foreach (var sample in region.Defects)
                    {
                        AddLabel(sample.Position, sample.Average, format, zoom, radius + 2, true, ref index);
                    }
                }
                else
                {
                    AddLabel(region.Position, region.Average, format, zoom, Math.Max(0, width * zoom / 2 - 16), false, ref index);
                }
            }

            TrimLabels(index);

            Labels.Visibility = Visibility.Visible;
        }

        private void TrimLabels(int count)
        {
            while (Labels.Children.Count > count)
            {
                int last = Labels.Children.Count - 1;
                // This is an explicitly owned, discarded label, not an
                // arbitrary descendant or an element being unloaded.
                var badge = (Border)Labels.Children[last];
                badge.Background = null;
                Labels.Children.RemoveAt(last);
            }
        }

        private void AddLabel(IndependentDemo.Core.MapPosition position, double value, string format,
            double zoom, double offset, bool pointLabel, ref int index)
        {
            double centerX = (position.X + 1) * _size / 2 * zoom + Translation.X;
            double centerY = (position.Y + 1) * _size / 2 * zoom + Translation.Y;
            if (centerX < 0 || centerX > _size || centerY < 0 || centerY > _size)
            {
                return;
            }

            string text = value.ToString(format, System.Globalization.CultureInfo.InvariantCulture);
            double fontSize = pointLabel ? 10 : Math.Min(10, Math.Max(7, (_attached.CellSize * _size / 2 * zoom - 6) / (text.Length * 0.62)));
            double textWidth = Math.Ceiling(text.Length * fontSize * 0.62) + 4;
            const double textHeight = 14;
            if (!_labelLayout.TryPlace(centerX, centerY, textWidth, textHeight, offset, pointLabel, out var left, out var top))
            {
                return;
            }

            var badge = index < Labels.Children.Count ? (Border)Labels.Children[index] : null;
            if (badge == null)
            {
                badge = new Border
                {
                    Background = _labelBackground,
                    Child = new TextBlock
                    {
                        Foreground = Brushes.Black,
                        FontSize = 10,
                        HorizontalAlignment = HorizontalAlignment.Center,
                        VerticalAlignment = VerticalAlignment.Center
                    }
                };
                Labels.Children.Add(badge);
            }

            var label = (TextBlock)badge.Child;
            label.Text = text;
            label.FontSize = fontSize;
            badge.Width = textWidth;
            badge.Height = textHeight;
            Canvas.SetLeft(badge, left);
            Canvas.SetTop(badge, top);
            index++;
        }

        private void CancelInput() => PointerGestureBehavior.Cancel(Viewport);

        void IPointerGestureTarget.CancelGesture()
        {
            if (DragBox != null) DragBox.Visibility = Visibility.Collapsed;
        }

        PointerGestureStart IPointerGestureTarget.BeginGesture(Point position, ModifierKeys modifiers)
        {
            if (!_loaded || _attached == null) return PointerGestureStart.Ignore;
            _start = _last = ClampPoint(position);
            // Shift 이동은 선택/확대 영역 모드에서도 일시적으로 우선한다.
            _dragPan = IsPanning || modifiers.HasFlag(ModifierKeys.Shift);
            _dragZoom = !_dragPan && ModeSelector.SelectedIndex == 2;
            _dragToggle = modifiers.HasFlag(ModifierKeys.Control);
            // Decide click intent now, but execute only after the behavior classifies a completed gesture.
            // Ctrl+drag in Image mode must still toggle a region; a second press after a drag is not a double click.
            _openOriginalOnClick = !IsDie && !_dragPan && !_dragZoom && Model?.Options.Mode == "Image" && modifiers == ModifierKeys.Control && OriginalImageCommand != null;
            _focusOnDoubleClick = !IsDie && !_dragPan && !_dragZoom && modifiers == ModifierKeys.None;

            return PointerGestureStart.Capture;
        }

        void IPointerGestureTarget.MoveGesture(Point point)
        {
            if (_dragPan)
            {
                MoveCamera(point.X - _last.X, point.Y - _last.Y);
            }
            else
            {
                point = ClampPoint(point);
                PointerGestureBehavior.ShowRegion(DragBox, _start, point);
            }

            _last = point;
        }

        void IPointerGestureTarget.CompleteGesture(Point end, PointerGestureKind kind)
        {
            if (DragBox != null) DragBox.Visibility = Visibility.Collapsed;
            // The behavior captures the final position before releasing ownership.
            if (_dragPan)
            {
                MoveCamera(end.X - _last.X, end.Y - _last.Y);
                return;
            }

            var point = ClampPoint(end);
            if (_dragZoom)
            {
                double width = Math.Abs(point.X - _start.X), height = Math.Abs(point.Y - _start.Y);
                bool click = kind != PointerGestureKind.Drag;
                double factor = click ? 1.3 : Math.Min(_size / Math.Max(15, width), _size / Math.Max(15, height));
                Zoom(factor, new Point((_start.X + point.X) / 2, (_start.Y + point.Y) / 2), !click);
                return;
            }

            var a = ToModel(_start);
            var b = ToModel(point);
            bool toggle = _dragToggle;
            if (kind != PointerGestureKind.Drag)
            {
                if (_openOriginalOnClick) Execute(OriginalImageCommand, (b.X, b.Y, Lot));
                else if (kind == PointerGestureKind.DoubleClick && _focusOnDoubleClick) Execute(FocusCommand, (b.X, b.Y, Lot));
                else Execute(PointCommand, (b.X, b.Y, IsDie, Lot, toggle));
            }
            else
            {
                Execute(RegionCommand, (Math.Min(a.X, b.X), Math.Min(a.Y, b.Y), Math.Max(a.X, b.X), Math.Max(a.Y, b.Y), IsDie, Lot, toggle));
            }
        }

        private Point ClampPoint(Point p) => new Point(MapCamera.ClampPoint(_size, p.X), MapCamera.ClampPoint(_size, p.Y));

        private Point ToModel(Point p) => new Point((p.X - Translation.X) / Scale.ScaleX * 2 / _size - 1, (p.Y - Translation.Y) / Scale.ScaleY * 2 / _size - 1);

        private static void Execute(ICommand command, object parameter)
        {
            if (command?.CanExecute(parameter) == true)
            {
                command.Execute(parameter);
            }
        }

        bool IPointerWheelTarget.WheelGesture(Point position, ModifierKeys modifiers, int delta)
        {
            // 일반 휠은 문서 스크롤에 맡긴다. 의도적인 Ctrl+휠만 맵 확대에 사용한다.
            if (!modifiers.HasFlag(ModifierKeys.Control)) return false;
            CancelInput();
            Zoom(delta > 0 ? 1.3 : 1 / 1.3, position);
            return true;
        }

        public void ZoomIn() => Zoom(1.3, new Point(_size / 2, _size / 2));

        public void ZoomOut() => Zoom(1 / 1.3, new Point(_size / 2, _size / 2));

        public void Reset()
        {
            CancelInput();
            SetCamera(MapCamera.MinimumScale, 0, 0);
        }

        // 확대하지 않은 맵을 이동하거나 한계에서 반복 확대해도 라벨을 다시 만들지 않는다.
        private void MoveCamera(double dx, double dy)
        {
            double x = MapCamera.ClampOffset(_size, Scale.ScaleX, Translation.X + dx);
            double y = MapCamera.ClampOffset(_size, Scale.ScaleY, Translation.Y + dy);
            if (x == Translation.X && y == Translation.Y) return;
            Translation.X = x;
            Translation.Y = y;
            QueueLabels();
        }

        private void ClampPan()
        {
            Translation.X = MapCamera.ClampOffset(_size, Scale.ScaleX, Translation.X);
            Translation.Y = MapCamera.ClampOffset(_size, Scale.ScaleY, Translation.Y);
        }

        private void Zoom(double multiplier, Point center, bool centerRegion = false)
        {
            CancelInput();
            var camera = MapCamera.Zoom(_size, Scale.ScaleX, Translation.X, Translation.Y,
                multiplier, center.X, center.Y, centerRegion);
            SetCamera(camera.Scale, camera.X, camera.Y);
        }

        private void SetCamera(double scale, double x, double y)
        {
            if (Scale.ScaleX == scale && Translation.X == x && Translation.Y == y) return;
            Translation.X = x;
            Translation.Y = y;
            if (Scale.ScaleX != scale) Scale.ScaleX = Scale.ScaleY = scale;
            UpdateCameraState();
            RenderLabels();
        }

        // View의 실제 변환이 유일한 카메라 상태다. ViewModel 명령/상태를 추가하지 않는다.
        private void UpdateCameraState()
        {
            if (ZoomPercent == null) return;
            double scale = Scale.ScaleX;
            ZoomPercent.Text = $"{scale * 100:0}%";
            bool attached = _loaded && _attached != null;
            ZoomInButton.IsEnabled = attached && scale < MapCamera.MaximumScale;
            ZoomOutButton.IsEnabled = attached && scale > MapCamera.MinimumScale;
            ResetButton.IsEnabled = attached && scale > MapCamera.MinimumScale;
        }
        #endregion
    }
}
