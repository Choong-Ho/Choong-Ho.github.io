using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using IndependentDemo.Desktop;

namespace MmsWebLab
{
    public partial class ChartPanelView : UserControl
    {
        private Point _start;
        private bool _dragging;
#region Commands
        private ICommand _beginCommand;
        public ICommand BeginCommand => _beginCommand ??= new ViewCommand<MouseButtonEventArgs>(Begin);

        private ICommand _moveCommand;
        public ICommand MoveCommand => _moveCommand ??= new ViewCommand<MouseEventArgs>(Move);

        private ICommand _endCommand;
        public ICommand EndCommand => _endCommand ??= new ViewCommand<MouseButtonEventArgs>(End);
#endregion
        public ChartPanelView()
        {
            InitializeComponent();
        }

        private void Begin(MouseButtonEventArgs e)
        {
            _start = e.GetPosition(PlotSurface);
            _dragging = true;
            PlotSurface.CaptureMouse();
            e.Handled = true;
        }

        private void Move(MouseEventArgs e)
        {
            if (!_dragging)
            {
                return;
            }

            var p = e.GetPosition(PlotSurface);
            Canvas.SetLeft(Region, Math.Min(_start.X, p.X));
            Canvas.SetTop(Region, Math.Min(_start.Y, p.Y));
            Region.Width = Math.Abs(_start.X - p.X);
            Region.Height = Math.Abs(_start.Y - p.Y);
            Region.Visibility = Visibility.Visible;
        }

        private void End(MouseButtonEventArgs e)
        {
            if (!_dragging)
            {
                return;
            }

            _dragging = false;
            PlotSurface.ReleaseMouseCapture();
            Region.Visibility = Visibility.Collapsed;
            if (DataContext is GroupingLineChartViewModel model)
            {
                var p = e.GetPosition(PlotSurface);
                if (PlotSurface.ActualWidth <= 0 || PlotSurface.ActualHeight <= 0)
                {
                    return;
                }

                double xScale = DistributionPlot.Width / PlotSurface.ActualWidth;
                double yScale = DistributionPlot.Height / PlotSurface.ActualHeight;
                var ids = model.Plot.Hit(_start.X * xScale, _start.Y * yScale, p.X * xScale, p.Y * yScale);
                var args = (ids, Keyboard.Modifiers.HasFlag(ModifierKeys.Control));
                if (model.SelectCommand.CanExecute(args))
                {
                    model.SelectCommand.Execute(args);
                }
            }
        }
    }
}
