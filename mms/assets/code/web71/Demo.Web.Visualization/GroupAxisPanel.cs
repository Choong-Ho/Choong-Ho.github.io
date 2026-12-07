using System;
using System.Windows;
using System.Windows.Controls;

namespace MmsWebLab
{
    // Arrange each ordinal at the very same pixel coordinate as the data projection.
    // Labels that do not fit are clipped rather than displacing the axis coordinates.
    public sealed class OrdinalAxisPanel : Panel
    {
        protected override Size MeasureOverride(Size availableSize)
        {
            double height = 0;
            foreach (UIElement child in Children)
            {
                child.Measure(new Size(double.PositiveInfinity, availableSize.Height));
                height = Math.Max(height, child.DesiredSize.Height);
            }
            return new Size(double.IsInfinity(availableSize.Width) ? 0 : availableSize.Width, height);
        }

        protected override Size ArrangeOverride(Size finalSize)
        {
            double scale = finalSize.Width / DistributionIndex.Width;
            foreach (UIElement child in Children)
            {
                var tick = (child as ContentPresenter)?.Content as OrdinalAxisTick ??
                    (child as FrameworkElement)?.DataContext as OrdinalAxisTick;
                if (tick == null)
                {
                    child.Arrange(new Rect(0, 0, 0, 0));
                    continue;
                }
                double center = tick.Pixel * scale;
                double width = Math.Min(child.DesiredSize.Width, 2 * Math.Min(center, finalSize.Width - center));
                child.Arrange(new Rect(center - width / 2, 0, Math.Max(0, width), finalSize.Height));
            }
            return finalSize;
        }
    }

    public sealed class GroupAxisPanel : Panel
    {
        protected override Size MeasureOverride(Size availableSize)
        {
            double height = 0;
            foreach (UIElement child in Children)
            {
                child.Measure(new Size(double.PositiveInfinity, availableSize.Height));
                height = Math.Max(height, child.DesiredSize.Height);
            }
            return new Size(double.IsInfinity(availableSize.Width) ? 0 : availableSize.Width, height);
        }

        protected override Size ArrangeOverride(Size finalSize)
        {
            int count = Children.Count;
            double scale = finalSize.Width / DistributionIndex.Width;
            for (int slot = 0; slot < count; slot++)
            {
                int left = GroupComparisonLayout.Boundary(slot, count);
                int right = GroupComparisonLayout.Boundary(slot + 1, count);
                Children[slot].Arrange(new Rect(left * scale, 0, (right - left) * scale, finalSize.Height));
            }
            return finalSize;
        }
    }
}
