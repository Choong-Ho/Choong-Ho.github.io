using System;
using System.Collections.Specialized;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Media;

namespace MmsWebLab
{
    // 균일한 미리보기 카드의 줄바꿈과 개별 항목 가상화를 담당한다.
    public sealed class VirtualizingWrapPanel : VirtualizingPanel, IScrollInfo
    {
        #region Fields
        private int _columns = 1;
        private int _itemCount;
        private double _verticalOffset;
        private double _viewportWidth;
        private double _viewportHeight;
        private double _extentHeight;
        private ScrollViewer _scrollOwner;
        #endregion

        #region DependencyProperties
        public static readonly DependencyProperty ItemWidthProperty = DependencyProperty.Register(
            nameof(ItemWidth),
            typeof(double),
            typeof(VirtualizingWrapPanel),
            new PropertyMetadata(198d, OnItemSizeChanged));

        public double ItemWidth
        {
            get => (double)GetValue(ItemWidthProperty);
            set => SetValue(ItemWidthProperty, value);
        }

        public static readonly DependencyProperty ItemHeightProperty = DependencyProperty.Register(
            nameof(ItemHeight),
            typeof(double),
            typeof(VirtualizingWrapPanel),
            new PropertyMetadata(280d, OnItemSizeChanged));

        public double ItemHeight
        {
            get => (double)GetValue(ItemHeightProperty);
            set => SetValue(ItemHeightProperty, value);
        }
        #endregion

        #region Properties
        public bool CanHorizontallyScroll { get; set; }

        public bool CanVerticallyScroll { get; set; }

        public double ExtentWidth => _viewportWidth;

        public double ExtentHeight => _extentHeight;

        public double ViewportWidth => _viewportWidth;

        public double ViewportHeight => _viewportHeight;

        public double HorizontalOffset => 0;

        public double VerticalOffset => _verticalOffset;

        public ScrollViewer ScrollOwner
        {
            get => _scrollOwner;
            set
            {
                if (ReferenceEquals(_scrollOwner, value))
                {
                    return;
                }

                _scrollOwner = value;
                InvalidateMeasure();
            }
        }

        private double CardWidth => ValidSize(ItemWidth, 198);

        private double CardHeight => ValidSize(ItemHeight, 280);
        #endregion

        #region Methods
        private static double ValidSize(double value, double fallback)
            => double.IsFinite(value) && value > 0 ? value : fallback;

        private static void OnItemSizeChanged(DependencyObject sender, DependencyPropertyChangedEventArgs e)
        {
            ((VirtualizingWrapPanel)sender).InvalidateMeasure();
        }

        protected override Size MeasureOverride(Size availableSize)
        {
            var owner = ItemsControl.GetItemsOwner(this);
            if (owner == null)
            {
                return new Size();
            }

            // Children에 접근하면 OpenSilver의 컨테이너 생성기가 연결된다.
            var children = Children;
            var generator = ItemContainerGenerator;
            if (generator == null)
            {
                return new Size();
            }

            double cardWidth = CardWidth;
            double cardHeight = CardHeight;
            double width = ValidSize(availableSize.Width, ValidSize(ScrollOwner?.ActualWidth ?? 0, cardWidth));
            double height = ValidSize(availableSize.Height, ValidSize(ScrollOwner?.ActualHeight ?? 0, cardHeight));
            int columns = Math.Max(1, (int)(width / cardWidth));
            int count = owner.Items.Count;

            // 폭 변경에도 첫 표시 데이터의 인덱스를 기준으로 위치를 유지한다.
            double offset = _verticalOffset;
            if (_columns != columns)
            {
                int anchor = (int)(offset / cardHeight) * _columns;
                offset = (anchor / columns) * cardHeight + offset % cardHeight;
            }

            int rowCount = count == 0 ? 0 : (count - 1) / columns + 1;
            double extent = rowCount * cardHeight;
            offset = Math.Clamp(offset, 0, Math.Max(0, extent - height));
            bool changed = _viewportWidth != width ||
                           _viewportHeight != height ||
                           _extentHeight != extent ||
                           _verticalOffset != offset;

            _columns = columns;
            _itemCount = count;
            _viewportWidth = width;
            _viewportHeight = height;
            _extentHeight = extent;
            _verticalOffset = offset;

            // 가시 범위 앞뒤 한 행만 예비 생성한다. 행 배열이나 전체 View를 만들지 않는다.
            int first = Math.Max(0, (int)(offset / cardHeight) - 1) * columns;
            int last = Math.Min(count, ((int)Math.Ceiling((offset + height) / cardHeight) + 1) * columns);
            RecycleOutsideRange(generator, first, last);

            if (first < last)
            {
                GeneratorPosition position = generator.GeneratorPositionFromIndex(first);
                int childIndex = position.Offset == 0 ? position.Index : position.Index + 1;

                using (generator.StartAt(position, GeneratorDirection.Forward, true))
                {
                    var itemSize = new Size(Math.Min(cardWidth, width), cardHeight);
                    for (int index = first; index < last; index++, childIndex++)
                    {
                        var child = (UIElement)generator.GenerateNext(out bool newlyRealized);
                        if (newlyRealized || childIndex >= children.Count || children[childIndex] != child)
                        {
                            InsertInternalChild(childIndex, child);
                            generator.PrepareItemContainer(child);
                        }

                        child.Measure(itemSize);
                    }
                }
            }

            if (changed)
            {
                ScrollOwner?.InvalidateScrollInfo();
            }

            return new Size(width, Math.Min(height, extent));
        }

        private void RecycleOutsideRange(IItemContainerGenerator generator, int first, int last)
        {
            var recycler = generator as IRecyclingItemContainerGenerator;
            for (int childIndex = Children.Count - 1; childIndex >= 0; childIndex--)
            {
                var position = new GeneratorPosition(childIndex, 0);
                int index = generator.IndexFromGeneratorPosition(position);
                if (index >= first && index < last)
                {
                    continue;
                }

                RemoveInternalChildRange(childIndex, 1);
                if (recycler != null)
                {
                    recycler.Recycle(position, 1);
                }
                else
                {
                    generator.Remove(position, 1);
                }
            }
        }

        protected override Size ArrangeOverride(Size finalSize)
        {
            var generator = ItemContainerGenerator;
            if (generator == null)
            {
                return finalSize;
            }

            double width = CardWidth;
            double height = CardHeight;
            var children = Children;
            for (int childIndex = 0; childIndex < children.Count; childIndex++)
            {
                int index = generator.IndexFromGeneratorPosition(new GeneratorPosition(childIndex, 0));
                if (index < 0)
                {
                    continue;
                }

                children[childIndex].Arrange(new Rect(
                    (index % _columns) * width,
                    (index / _columns) * height - _verticalOffset,
                    Math.Min(width, _viewportWidth),
                    height));
            }

            return finalSize;
        }

        protected override void OnItemsChanged(object sender, ItemsChangedEventArgs e)
        {
            base.OnItemsChanged(sender, e);

            // 이미 생성기가 제거/이동한 항목에 대응하는 시각 자식만 제거한다.
            if (e.Action == NotifyCollectionChangedAction.Reset)
            {
                _verticalOffset = 0;
            }
            else if (e.Action == NotifyCollectionChangedAction.Remove ||
                     e.Action == NotifyCollectionChangedAction.Replace ||
                     e.Action == NotifyCollectionChangedAction.Move)
            {
                var position = e.Action == NotifyCollectionChangedAction.Move ? e.OldPosition : e.Position;
                if (e.ItemUICount > 0 && position.Index >= 0)
                {
                    int count = Math.Min(e.ItemUICount, Children.Count - position.Index);
                    if (count > 0)
                    {
                        RemoveInternalChildRange(position.Index, count);
                    }
                }
            }

            InvalidateMeasure();
        }

        protected override void BringIndexIntoView(int index)
        {
            if (index < 0 || index >= _itemCount)
            {
                return;
            }

            double top = (index / _columns) * CardHeight;
            double bottom = top + CardHeight;
            if (top < _verticalOffset)
            {
                SetVerticalOffset(top);
            }
            else if (bottom > _verticalOffset + _viewportHeight)
            {
                SetVerticalOffset(bottom - _viewportHeight);
            }
        }

        public Rect MakeVisible(UIElement visual, Rect rectangle)
        {
            DependencyObject node = visual;
            while (node != null && !ReferenceEquals(VisualTreeHelper.GetParent(node), this))
            {
                node = VisualTreeHelper.GetParent(node);
            }

            if (node is UIElement child && ItemContainerGenerator != null)
            {
                int index = Children.IndexOf(child);
                if (index >= 0)
                {
                    int itemIndex = ItemContainerGenerator.IndexFromGeneratorPosition(new GeneratorPosition(index, 0));
                    BringIndexIntoView(itemIndex);
                    return new Rect(0, 0, Math.Min(CardWidth, _viewportWidth), Math.Min(CardHeight, _viewportHeight));
                }
            }

            return Rect.Empty;
        }

        public void SetVerticalOffset(double offset)
        {
            if (double.IsNaN(offset))
            {
                return;
            }

            double value = Math.Clamp(offset, 0, Math.Max(0, _extentHeight - _viewportHeight));
            if (value == _verticalOffset)
            {
                return;
            }

            _verticalOffset = value;
            InvalidateMeasure();
            ScrollOwner?.InvalidateScrollInfo();
        }

        public void SetHorizontalOffset(double offset) { }

        public void LineUp() => SetVerticalOffset(_verticalOffset - 24);

        public void LineDown() => SetVerticalOffset(_verticalOffset + 24);

        public void MouseWheelUp() => SetVerticalOffset(_verticalOffset - 72);

        public void MouseWheelDown() => SetVerticalOffset(_verticalOffset + 72);

        public void PageUp() => SetVerticalOffset(_verticalOffset - _viewportHeight);

        public void PageDown() => SetVerticalOffset(_verticalOffset + _viewportHeight);

        public void LineLeft() { }

        public void LineRight() { }

        public void MouseWheelLeft() { }

        public void MouseWheelRight() { }

        public void PageLeft() { }

        public void PageRight() { }
        #endregion
    }
}
