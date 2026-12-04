using System.Windows;
using IndependentDemo.Core;

namespace IndependentDemo.Controls
{
    public sealed class TabRemovedEventArgs : RoutedEventArgs
    {
        public TabEntry<ITabSession> Entry { get; }
        public bool IsBatch { get; }
        public TabRemovedEventArgs(RoutedEvent routedEvent, TabEntry<ITabSession> entry,
            bool isBatch) : base(routedEvent)
        {
            Entry = entry;
            IsBatch = isBatch;
        }
    }
}
