using System.Windows;
using System.Windows.Controls;

namespace IndependentDemo.Controls
{
    public sealed class ImageListBox : ListBox
    {
        public static readonly RoutedEvent ItemAppliedEvent =
            EventManager.RegisterRoutedEvent(
                nameof(ItemApplied),
                RoutingStrategy.Direct,
                typeof(RoutedEventHandler),
                typeof(ImageListBox));
        public event RoutedEventHandler ItemApplied
        {
            add => AddHandler(ItemAppliedEvent, value);
            remove => RemoveHandler(ItemAppliedEvent, value);
        }

        protected override void PrepareContainerForItemOverride(DependencyObject element, object item)
        {
            base.PrepareContainerForItemOverride(element, item);
            RaiseEvent(new ImageListBoxRoutedEventArgs(ItemAppliedEvent, item));
        }
    }
}
