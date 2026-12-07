using System;
using System.Windows;
using System.Windows.Controls;

namespace MmsWebLab
{
    // 제한된 개수의 카드에만 사용한다. 대량 목록의 가상화 패널과는 역할이 다르다.
    public sealed class ResponsiveColumnsPanel : Panel
    {
        #region Properties
        public static readonly DependencyProperty MinimumColumnWidthProperty = DependencyProperty.Register(
            nameof(MinimumColumnWidth), typeof(double), typeof(ResponsiveColumnsPanel),
            new PropertyMetadata(240d, OnLayoutChanged));

        public double MinimumColumnWidth
        {
            get => (double)GetValue(MinimumColumnWidthProperty);
            set => SetValue(MinimumColumnWidthProperty, value);
        }

        public static readonly DependencyProperty MaximumColumnsProperty = DependencyProperty.Register(
            nameof(MaximumColumns), typeof(int), typeof(ResponsiveColumnsPanel),
            new PropertyMetadata(2, OnLayoutChanged));

        public int MaximumColumns
        {
            get => (int)GetValue(MaximumColumnsProperty);
            set => SetValue(MaximumColumnsProperty, value);
        }

        public static readonly DependencyProperty GapProperty = DependencyProperty.Register(
            nameof(Gap), typeof(double), typeof(ResponsiveColumnsPanel),
            new PropertyMetadata(8d, OnLayoutChanged));

        public double Gap
        {
            get => (double)GetValue(GapProperty);
            set => SetValue(GapProperty, value);
        }
        #endregion

        #region Methods
        private static void OnLayoutChanged(DependencyObject sender, DependencyPropertyChangedEventArgs args)
        {
            ((ResponsiveColumnsPanel)sender).InvalidateMeasure();
        }

        private int VisibleCount()
        {
            int count = 0;
            foreach (UIElement child in Children)
            {
                if (child.Visibility == Visibility.Visible)
                {
                    count++;
                }
            }
            return count;
        }

        private double SafeGap => Math.Max(0, double.IsFinite(Gap) ? Gap : 0);

        private double MinimumWidth => Math.Max(1, double.IsFinite(MinimumColumnWidth) ? MinimumColumnWidth : 240);

        private int Columns(double width, int count) => Math.Max(1, Math.Min(count,
            Math.Min(Math.Max(1, MaximumColumns), (int)Math.Floor((width + SafeGap) / (MinimumWidth + SafeGap)))));

        protected override Size MeasureOverride(Size available)
        {
            int count = VisibleCount();
            if (count == 0)
            {
                return new Size();
            }

            double gap = SafeGap;
            int max = Math.Min(count, Math.Max(1, MaximumColumns));
            double width = double.IsFinite(available.Width) ? available.Width : max * MinimumWidth + (max - 1) * gap;
            int columns = Columns(width, count);
            double cell = Math.Max(0, (width - (columns - 1) * gap) / columns);
            double height = 0;
            double rowHeight = 0;
            int index = 0;
            foreach (UIElement child in Children)
            {
                if (child.Visibility != Visibility.Visible)
                {
                    continue;
                }
                child.Measure(new Size(cell, double.PositiveInfinity));
                rowHeight = Math.Max(rowHeight, child.DesiredSize.Height);
                index++;
                if (index % columns == 0 || index == count)
                {
                    height += rowHeight + (index == count ? 0 : gap);
                    rowHeight = 0;
                }
            }
            return new Size(width, height);
        }

        protected override Size ArrangeOverride(Size finalSize)
        {
            int count = VisibleCount();
            if (count == 0)
            {
                return finalSize;
            }
            int columns = Columns(finalSize.Width, count);
            double gap = SafeGap;
            double cell = Math.Max(0, (finalSize.Width - (columns - 1) * gap) / columns);
            // 동일 행 내 최대 높이를 구한 뒤 모든 카드에 같은 높이를 배정한다.
            int rowStart = 0;
            double y = 0;
            while (rowStart < Children.Count)
            {
                int end = rowStart;
                int visible = 0;
                double height = 0;
                while (end < Children.Count && visible < columns)
                {
                    var child = Children[end++];
                    if (child.Visibility == Visibility.Visible)
                    {
                        visible++;
                        height = Math.Max(height, child.DesiredSize.Height);
                    }
                }
                int column = 0;
                for (int i = rowStart; i < end; i++)
                {
                    var child = Children[i];
                    if (child.Visibility == Visibility.Visible)
                    {
                        child.Arrange(new Rect(column++ * (cell + gap), y, cell, height));
                    }
                }
                y += height + gap;
                rowStart = end;
            }
            return finalSize;
        }
        #endregion
    }
}
