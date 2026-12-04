using System.Windows;

namespace IndependentDemo.Controls
{
    public sealed class ImageListBoxRoutedEventArgs : RoutedEventArgs
    {
        public ImageListBoxRoutedEventArgs(RoutedEvent routedEvent, object data)
            : base(routedEvent)
        {
            Data = data;
        }

        public object Data { get; }
    }
}
