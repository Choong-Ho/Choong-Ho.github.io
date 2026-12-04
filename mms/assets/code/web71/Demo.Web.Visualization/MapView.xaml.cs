using System;
using System.ComponentModel;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;

namespace MmsWebLab
{
    // 카메라/히트 테스트는 View. 선택·필터 판단은 ReportSession의 ReactiveCommand로 넘긴다.
    public partial class MapView : UserControl
    {
        private Point _start, _last;
        private bool _dragging;
        private bool _loaded;
        private WaferMapViewModel _attached;
        private const double Size = 228;
        private readonly List<Rect> _labelBounds = new List<Rect>(48);
        public static readonly DependencyProperty ModelProperty = DependencyProperty.Register(nameof(Model), typeof(WaferMapViewModel), typeof(MapView), new PropertyMetadata(null, OnModelChanged));

        public WaferMapViewModel Model { get => (WaferMapViewModel)GetValue(ModelProperty); set => SetValue(ModelProperty, value); }

        public static readonly DependencyProperty PointCommandProperty = DependencyProperty.Register(nameof(PointCommand), typeof(ICommand), typeof(MapView), new PropertyMetadata(null));

        public ICommand PointCommand { get => (ICommand)GetValue(PointCommandProperty); set => SetValue(PointCommandProperty, value); }

        public static readonly DependencyProperty RegionCommandProperty = DependencyProperty.Register(nameof(RegionCommand), typeof(ICommand), typeof(MapView), new PropertyMetadata(null));

        public ICommand RegionCommand { get => (ICommand)GetValue(RegionCommandProperty); set => SetValue(RegionCommandProperty, value); }

        public static readonly DependencyProperty FocusCommandProperty = DependencyProperty.Register(nameof(FocusCommand), typeof(ICommand), typeof(MapView), new PropertyMetadata(null));

        public ICommand FocusCommand { get => (ICommand)GetValue(FocusCommandProperty); set => SetValue(FocusCommandProperty, value); }

        public static readonly DependencyProperty IsDieProperty = DependencyProperty.Register(nameof(IsDie), typeof(bool), typeof(MapView), new PropertyMetadata(false));

        public bool IsDie { get => (bool)GetValue(IsDieProperty); set => SetValue(IsDieProperty, value); }

        public static readonly DependencyProperty MoveModeProperty = DependencyProperty.Register(nameof(MoveMode), typeof(bool), typeof(MapView), new PropertyMetadata(false));

        public bool MoveMode { get => (bool)GetValue(MoveModeProperty); set => SetValue(MoveModeProperty, value); }

        public static readonly DependencyProperty LotProperty = DependencyProperty.Register(nameof(Lot), typeof(int), typeof(MapView), new PropertyMetadata(0));

        public int Lot { get => (int)GetValue(LotProperty); set => SetValue(LotProperty, value); }

#region Commands
        private ICommand _beginInputCommand;
        public ICommand BeginInputCommand => _beginInputCommand ??= new ViewCommand<MouseButtonEventArgs>(BeginInput);

        private ICommand _endInputCommand;
        public ICommand EndInputCommand => _endInputCommand ??= new ViewCommand<MouseButtonEventArgs>(EndInput);

        private ICommand _continueInputCommand;
        public ICommand ContinueInputCommand => _continueInputCommand ??= new ViewCommand<MouseEventArgs>(ContinueInput);

        private ICommand _wheelCommand;
        public ICommand WheelCommand => _wheelCommand ??= new ViewCommand<MouseWheelEventArgs>(Wheel);

        private ICommand _zoomInCommand;
        public ICommand ZoomInCommand => _zoomInCommand ??= new ViewCommand<RoutedEventArgs>(ZoomIn);

        private ICommand _zoomOutCommand;
        public ICommand ZoomOutCommand => _zoomOutCommand ??= new ViewCommand<RoutedEventArgs>(ZoomOut);

        private ICommand _resetCommand;
        public ICommand ResetCommand => _resetCommand ??= new ViewCommand<RoutedEventArgs>(Reset);
#endregion
        public MapView()
        {
            InitializeComponent();
            Loaded += (s, e) =>
            {
                _loaded = true;
                Attach();
            };
            Unloaded += (s, e) =>
            {
                _loaded = false;
                Attach();
            };
        }

        private static void OnModelChanged(DependencyObject source, DependencyPropertyChangedEventArgs args) => ((MapView)source).Attach();

        private void Attach()
        {
            var next = _loaded ? Model : null;
            if (ReferenceEquals(_attached, next))
            {
                return;
            }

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
            if (e == null || e.PropertyName == nameof(WaferMapViewModel.Samples))
            {
                RenderLabels();
            }
        }

        // 영역/계측점의 수치를 표시할 때도 현재 Viewport 안의 라벨만 실체화한다.
        // 화면 이동과 확대는 기본 비트맵을 다시 생성하지 않는다.
        private void RenderLabels()
        {
            if (_attached == null || _attached.Options.Digits < 0)
            {
                Labels.Children.Clear();
                Labels.Visibility = Visibility.Collapsed;
                return;
            }

            double zoom = Scale.ScaleX;
            double width = _attached.CellSize * Size / 2;
            bool defects = _attached.ShowDefects && width * zoom >= (IsDie ? 110 : 210);
            if (width * zoom < 31)
            {
                Labels.Children.Clear();
                Labels.Visibility = Visibility.Collapsed;
                return;
            }

            _labelBounds.Clear();
            int index = 0;
            string format = $"F{_attached.Options.Digits}";
            foreach (var region in _attached.Regions)
            {
                if (defects)
                {
                    foreach (var sample in region.Defects)
                    {
                        AddLabel(sample.Position, sample.Average, format, 2 / zoom, -9 / zoom, zoom, ref index);
                    }
                }
                else
                {
                    AddLabel(region.Position, region.Average, format, -width / 2 + 2 / zoom, width / 2 - 11 / zoom, zoom, ref index);
                }
            }

            while (Labels.Children.Count > index)
            {
                Labels.Children.RemoveAt(Labels.Children.Count - 1);
            }

            Labels.Visibility = Visibility.Visible;
        }

        private void AddLabel(IndependentDemo.Core.MapPosition position, double value, string format, double dx, double dy, double zoom, ref int index)
        {
            double x = (position.X + 1) * Size / 2 + dx;
            double y = (position.Y + 1) * Size / 2 + dy;
            double screenX = x * zoom + Translation.X;
            double screenY = y * zoom + Translation.Y;
            string text = value.ToString(format, System.Globalization.CultureInfo.InvariantCulture);
            // 숫자 길이까지 고려한 화면 좌표 경계로 겹침과 잘림을 방지한다.
            var bounds = new Rect(screenX, screenY, text.Length * 6.8 + 3, 13);
            if (bounds.Left < 0 || bounds.Right > Size || bounds.Top < 0 || bounds.Bottom > Size)
            {
                return;
            }

            foreach (var occupied in _labelBounds)
            {
                if (bounds.Left < occupied.Right && bounds.Right > occupied.Left && bounds.Top < occupied.Bottom && bounds.Bottom > occupied.Top)
                {
                    return;
                }
            }

            _labelBounds.Add(bounds);
            var label = index < Labels.Children.Count ? (TextBlock)Labels.Children[index] : null;
            if (label == null)
            {
                label = new TextBlock
                {
                    Foreground = Brushes.Black
                };
                Labels.Children.Add(label);
            }

            label.Text = text;
            label.FontSize = 10 / zoom;
            Canvas.SetLeft(label, x);
            Canvas.SetTop(label, y);
            index++;
        }

        private void BeginInput(MouseButtonEventArgs e)
        {
            _start = _last = e.GetPosition(Viewport);
            if (e.ClickCount == 2 && !IsDie && !MoveMode && ZoomRegion.IsChecked != true)
            {
                var point = ToModel(_start);
                Execute(FocusCommand, (point.X, point.Y, Lot));
                return;
            }

            _dragging = true;
            Viewport.CaptureMouse();
            e.Handled = true;
        }

        private void ContinueInput(MouseEventArgs e)
        {
            if (!_dragging)
            {
                return;
            }

            var point = e.GetPosition(Viewport);
            if (MoveMode)
            {
                Translation.X += point.X - _last.X;
                Translation.Y += point.Y - _last.Y;
                ClampPan();
                RenderLabels();
            }
            else
            {
                DragBox.Visibility = Visibility.Visible;
                Canvas.SetLeft(DragBox, Math.Min(_start.X, point.X));
                Canvas.SetTop(DragBox, Math.Min(_start.Y, point.Y));
                DragBox.Width = Math.Abs(point.X - _start.X);
                DragBox.Height = Math.Abs(point.Y - _start.Y);
            }

            _last = point;
        }

        private void EndInput(MouseButtonEventArgs e)
        {
            if (!_dragging)
            {
                return;
            }

            _dragging = false;
            Viewport.ReleaseMouseCapture();
            DragBox.Visibility = Visibility.Collapsed;
            if (MoveMode)
            {
                return;
            }

            var point = e.GetPosition(Viewport);
            if (ZoomRegion.IsChecked == true)
            {
                double width = Math.Abs(point.X - _start.X), height = Math.Abs(point.Y - _start.Y);
                double factor = width + height < 5 ? 1.3 : Math.Min(Size / Math.Max(15, width), Size / Math.Max(15, height));
                Zoom(factor, new Point((_start.X + point.X) / 2, (_start.Y + point.Y) / 2));
                return;
            }

            var a = ToModel(_start);
            var b = ToModel(point);
            bool toggle = Keyboard.Modifiers.HasFlag(ModifierKeys.Control);
            if (Math.Abs(point.X - _start.X) + Math.Abs(point.Y - _start.Y) < 5)
            {
                Execute(PointCommand, (b.X, b.Y, IsDie, Lot, toggle));
            }
            else
            {
                Execute(RegionCommand, (Math.Min(a.X, b.X), Math.Min(a.Y, b.Y), Math.Max(a.X, b.X), Math.Max(a.Y, b.Y), IsDie, Lot, toggle));
            }
        }

        private Point ToModel(Point p) => new Point((p.X - Translation.X) / Scale.ScaleX * 2 / Size - 1, (p.Y - Translation.Y) / Scale.ScaleY * 2 / Size - 1);

        private static void Execute(ICommand command, object parameter)
        {
            if (command?.CanExecute(parameter) == true)
            {
                command.Execute(parameter);
            }
        }

        private void Wheel(MouseWheelEventArgs e)
        {
            Zoom(e.Delta > 0 ? 1.3 : 1 / 1.3, e.GetPosition(Viewport));
            e.Handled = true;
        }

        private void ZoomIn(RoutedEventArgs e) => Zoom(1.3, new Point(Size / 2, Size / 2));

        private void ZoomOut(RoutedEventArgs e) => Zoom(1 / 1.3, new Point(Size / 2, Size / 2));

        private void Reset(RoutedEventArgs e)
        {
            Scale.ScaleX = Scale.ScaleY = 1;
            Translation.X = Translation.Y = 0;
            RenderLabels();
        }

        private void ClampPan()
        {
            double min = Size * (1 - Scale.ScaleX);
            Translation.X = Math.Max(min, Math.Min(0, Translation.X));
            Translation.Y = Math.Max(min, Math.Min(0, Translation.Y));
        }

        private void Zoom(double multiplier, Point center)
        {
            double old = Scale.ScaleX, next = Math.Max(1, Math.Min(8, old * multiplier));
            Translation.X = center.X - (center.X - Translation.X) * next / old;
            Translation.Y = center.Y - (center.Y - Translation.Y) * next / old;
            Scale.ScaleX = Scale.ScaleY = next;
            ClampPan();
            RenderLabels();
        }
    }
}
