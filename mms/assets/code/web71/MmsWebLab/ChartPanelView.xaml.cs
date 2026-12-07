using IndependentDemo.Core;
using System;
using System.ComponentModel;
using System.Windows.Data;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;

namespace MmsWebLab
{
    public partial class ChartPanelView : UserControl, IPointerGestureTarget
    {
        #region Fields
        private Point _start;
        private bool _toggle;
        private bool _loaded;
        private DistributionPlot _plot;
        #endregion

        #region Properties
        public static readonly DependencyProperty PlotProperty = DependencyProperty.Register(
            nameof(Plot), typeof(DistributionPlot), typeof(ChartPanelView),
            new PropertyMetadata(null, (source, args) => ((ChartPanelView)source).AttachPlot()));

        public DistributionPlot Plot
        {
            get => (DistributionPlot)GetValue(PlotProperty);
            set => SetValue(PlotProperty, value);
        }

        public static readonly DependencyProperty HitCommandProperty = DependencyProperty.Register(
            nameof(HitCommand), typeof(ICommand), typeof(ChartPanelView), new PropertyMetadata(null, (source, args) => ((ChartPanelView)source).CancelInput()));

        public ICommand HitCommand
        {
            get => (ICommand)GetValue(HitCommandProperty);
            set => SetValue(HitCommandProperty, value);
        }
        #endregion

        #region Constructors
        public ChartPanelView()
        {
            InitializeComponent();
            VisualLifetimeProbe.Track("ChartPanelView", this);
            SetBinding(PlotProperty, new Binding("Plot") { Mode = BindingMode.OneWay });
            Loaded += (sender, args) =>
            {
                _loaded = true;
                AttachPlot();
            };
            Unloaded += (sender, args) =>
            {
                _loaded = false;
                CancelInput();
                AttachPlot();
            };
        }
        #endregion

        #region Methods
        private void AttachPlot()
        {
            var next = _loaded ? Plot : null;
            if (ReferenceEquals(_plot, next))
            {
                return;
            }

            CancelInput();
            if (_plot != null)
            {
                _plot.PropertyChanged -= OnPlotChanged;
            }
            _plot = next;
            if (_plot != null)
            {
                _plot.PropertyChanged += OnPlotChanged;
            }
        }

        private void OnPlotChanged(object sender, PropertyChangedEventArgs args)
        {
            if (string.IsNullOrEmpty(args.PropertyName) || args.PropertyName == nameof(DistributionPlot.Image) || args.PropertyName == nameof(DistributionPlot.CanHit))
            {
                CancelInput();
            }
        }

        private void CancelInput() => PointerGestureBehavior.Cancel(PlotSurface);

        void IPointerGestureTarget.CancelGesture()
        {
            if (Region != null) Region.Visibility = Visibility.Collapsed;
        }

        private Point ClampPoint(Point point) => new Point(
            Math.Max(0, Math.Min(PlotSurface.ActualWidth, point.X)),
            Math.Max(0, Math.Min(PlotSurface.ActualHeight, point.Y)));

        PointerGestureStart IPointerGestureTarget.BeginGesture(Point position, ModifierKeys modifiers)
        {
            if (!_loaded || _plot == null || !_plot.CanHit || PlotSurface.ActualWidth <= 0 || PlotSurface.ActualHeight <= 0)
                return PointerGestureStart.Ignore;
            _start = ClampPoint(position);
            _toggle = modifiers.HasFlag(ModifierKeys.Control);
            return PointerGestureStart.Capture;
        }

        void IPointerGestureTarget.MoveGesture(Point position) =>
            PointerGestureBehavior.ShowRegion(Region, _start, ClampPoint(position));

        void IPointerGestureTarget.CompleteGesture(Point position, PointerGestureKind kind)
        {
            if (Region != null) Region.Visibility = Visibility.Collapsed;
            var p = ClampPoint(position);
            if (HitCommand != null && _plot?.CanHit == true)
            {
                if (PlotSurface.ActualWidth <= 0 || PlotSurface.ActualHeight <= 0)
                {
                    return;
                }

                double xScale = DistributionPlot.Width / PlotSurface.ActualWidth;
                double yScale = DistributionPlot.Height / PlotSurface.ActualHeight;
                var request = (_start.X * xScale, _start.Y * yScale, p.X * xScale, p.Y * yScale, _toggle);
                if (HitCommand.CanExecute(request))
                {
                    HitCommand.Execute(request);
                }
            }
        }
        #endregion
    }

    // View-only container adaptation. The Plot remains the single display-selection authority.
    // Use the native CheckBox itself as the item container, not a presenter around a template.
    public sealed class SeriesLegendItemsControl : ItemsControl
    {
        protected override DependencyObject GetContainerForItemOverride()
        {
            var box = new CheckBox();
            VisualLifetimeProbe.Track("SeriesLegendCheckBox", box);
            return box;
        }

        protected override void PrepareContainerForItemOverride(DependencyObject element, object item)
        {
            base.PrepareContainerForItemOverride(element, item);
            if (element is CheckBox box && item is DistributionPlot.SeriesLegendEntry entry)
            {
                box.Content = entry;
                box.SetBinding(CheckBox.IsCheckedProperty, new Binding(nameof(DistributionPlot.SeriesLegendEntry.IsVisible))
                {
                    Source = entry,
                    Mode = BindingMode.TwoWay
                });
                BrowserAccessibility.SetName(box, entry.ToggleName);
            }
        }

        protected override void ClearContainerForItemOverride(DependencyObject element, object item)
        {
            if (element is CheckBox box)
            {
                // Remove the old two-way binding before clearing the content or checked state.
                BrowserAccessibility.SetName(box, string.Empty);
                box.ClearValue(CheckBox.IsCheckedProperty);
                box.ClearValue(ContentControl.ContentProperty);
            }
            base.ClearContainerForItemOverride(element, item);
        }
    }
}
