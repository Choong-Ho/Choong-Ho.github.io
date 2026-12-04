using System;
using System.Windows.Controls;
using System.Windows.Threading;
using System.Windows;
using IndependentDemo.Core;

namespace IndependentDemo.Controls
{
    // 헤더 탐색은 세션 소유권과 분리된 재사용 ScrollViewer로 구성한다.
    public sealed class TabHorizontalScrollViewer : ScrollViewer
    {
        public static readonly DependencyProperty OwnerProperty = DependencyProperty.Register(nameof(Owner),
            typeof(CachedTabControl), typeof(TabHorizontalScrollViewer));
        public CachedTabControl Owner
        {
            get => (CachedTabControl)GetValue(OwnerProperty);
            set => SetValue(OwnerProperty, value);
        }

        public TabHorizontalScrollViewer()
        {
        }

        public void SelectAndCenter(TabEntry<ITabSession> tab)
        {
            var owner = Owner;
            if (owner == null || tab == null) return;
            owner.SelectTab(tab.Key);
            Dispatcher.BeginInvoke(DispatcherPriority.Loaded, new Action(() =>
            {
                if (ReferenceEquals(Owner,
                    owner) && owner.ItemContainerGenerator.ContainerFromItem(tab) is FrameworkElement item)
                {
                    var point = item.TranslatePoint(new Point(0, 0), this);
                    ScrollToHorizontalOffset(HorizontalOffset + point.X + item.ActualWidth / 2 - ViewportWidth / 2);
                }
            }));
        }
    }
}
