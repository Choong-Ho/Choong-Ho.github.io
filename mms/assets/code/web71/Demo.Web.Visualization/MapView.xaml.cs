using System;
using System.ComponentModel;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 카메라/히트 테스트는 View. 선택·필터 판단은 ReportSession의 ReactiveCommand로 넘긴다.
    public partial class MapView : UserControl
    {
        #region Fields
        private Point _start, _last;
        private bool _dragging;
        private bool _dragPan;
        private bool _dragZoom;
        private bool _dragToggle;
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
        public MapView()
        {
            InitializeComponent();
            VisualLifetimeProbe.Track("MapView", this);
            Viewport.LostMouseCapture += (sender, args) => CancelInput(false);
            Loaded += (s, e) =>
            {
                _loaded = true;
                Attach();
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

            MapStatus.Text = _attached?.Status;
            LocationStatus.Text = _attached?.LocationSummary;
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

        private void CancelInput(bool releaseCapture = true)
        {
            bool captured = _dragging;
            _dragging = false;
            if (DragBox != null)
            {
                DragBox.Visibility = Visibility.Collapsed;
            }

            if (captured && releaseCapture)
            {
                Viewport.ReleaseMouseCapture();
            }
        }

        private void BeginInput(object sender, MouseButtonEventArgs e)
        {
            if (!_loaded || _attached == null)
            {
                return;
            }

            CancelInput();
            _start = _last = ClampPoint(e.GetPosition(Viewport));
            // Shift 이동은 선택/확대 영역 모드에서도 일시적으로 우선한다.
            _dragPan = IsPanning || Keyboard.Modifiers.HasFlag(ModifierKeys.Shift);
            _dragZoom = !_dragPan && ModeSelector.SelectedIndex == 2;
            _dragToggle = Keyboard.Modifiers.HasFlag(ModifierKeys.Control);
            if (!IsDie && !_dragPan && !_dragZoom && Model?.Options.Mode == "Image" && Keyboard.Modifiers == ModifierKeys.Control && OriginalImageCommand != null)
            {
                var point = ToModel(_start);
                Execute(OriginalImageCommand, (point.X, point.Y, Lot));
                e.Handled = true;
                return;
            }

            if (e.ClickCount == 2 && !IsDie && !_dragPan && !_dragZoom)
            {
                var point = ToModel(_start);
                Execute(FocusCommand, (point.X, point.Y, Lot));
                return;
            }

            _dragging = Viewport.CaptureMouse();
            e.Handled = true;
        }

        private void ContinueInput(object sender, MouseEventArgs e)
        {
            if (!_dragging)
            {
                return;
            }

            var point = e.GetPosition(Viewport);
            if (_dragPan)
            {
                Translation.X += point.X - _last.X;
                Translation.Y += point.Y - _last.Y;
                ClampPan();
                QueueLabels();
            }
            else
            {
                point = ClampPoint(point);
                DragBox.Visibility = Visibility.Visible;
                Canvas.SetLeft(DragBox, Math.Min(_start.X, point.X));
                Canvas.SetTop(DragBox, Math.Min(_start.Y, point.Y));
                DragBox.Width = Math.Abs(point.X - _start.X);
                DragBox.Height = Math.Abs(point.Y - _start.Y);
            }

            _last = point;
        }

        private void EndInput(object sender, MouseButtonEventArgs e)
        {
            if (!_dragging)
            {
                return;
            }

            // 좌표를 캡처가 해제되기 전에 확보한다. 마지막 move 없이 up이 전달되는 경우도 반영한다.
            var end = e.GetPosition(Viewport);
            CancelInput();
            e.Handled = true;
            if (_dragPan)
            {
                Translation.X += end.X - _last.X;
                Translation.Y += end.Y - _last.Y;
                ClampPan();
                QueueLabels();
                return;
            }

            var point = ClampPoint(end);
            if (_dragZoom)
            {
                double width = Math.Abs(point.X - _start.X), height = Math.Abs(point.Y - _start.Y);
                bool click = width + height < 5;
                double factor = click ? 1.3 : Math.Min(_size / Math.Max(15, width), _size / Math.Max(15, height));
                Zoom(factor, new Point((_start.X + point.X) / 2, (_start.Y + point.Y) / 2), !click);
                return;
            }

            var a = ToModel(_start);
            var b = ToModel(point);
            bool toggle = _dragToggle;
            if (Math.Abs(point.X - _start.X) + Math.Abs(point.Y - _start.Y) < 5)
            {
                Execute(PointCommand, (b.X, b.Y, IsDie, Lot, toggle));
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

        private void Wheel(object sender, MouseWheelEventArgs e)
        {
            // 일반 휠은 문서 스크롤에 맡긴다. 의도적인 Ctrl+휠만 맵 확대에 사용한다.
            if (!Keyboard.Modifiers.HasFlag(ModifierKeys.Control))
            {
                return;
            }
            Zoom(e.Delta > 0 ? 1.3 : 1 / 1.3, e.GetPosition(Viewport));
            e.Handled = true;
        }

        private void ZoomInClick(object sender, RoutedEventArgs e) => ZoomIn();

        private void ZoomOutClick(object sender, RoutedEventArgs e) => ZoomOut();

        private void ResetClick(object sender, RoutedEventArgs e) => Reset();

        public void ZoomIn() => Zoom(1.3, new Point(_size / 2, _size / 2));

        public void ZoomOut() => Zoom(1 / 1.3, new Point(_size / 2, _size / 2));

        public void Reset()
        {
            CancelInput();
            Scale.ScaleX = Scale.ScaleY = 1;
            Translation.X = Translation.Y = 0;
            UpdateZoomText();
            RenderLabels();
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
            Translation.X = camera.X;
            Translation.Y = camera.Y;
            Scale.ScaleX = Scale.ScaleY = camera.Scale;
            UpdateZoomText();
            RenderLabels();
        }

        private void UpdateZoomText() => ZoomPercent.Text = $"{Scale.ScaleX * 100:0}%";
        #endregion
    }
}
