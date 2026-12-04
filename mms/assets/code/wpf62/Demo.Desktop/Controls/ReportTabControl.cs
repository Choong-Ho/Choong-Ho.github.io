using System;
using System.Windows;
using IndependentDemo.Core;
using IndependentDemo.Controls;
using IndependentDemo.Foundation;

namespace IndependentDemo.Desktop
{
    // 업무별 어댑터는 View 연결만 담당하고 선택·캐시·수명은 공통 탭에 둔다.
    public sealed class ReportTabControl : CachedTabControl
    {
        public TabEntry<ITabSession> OpenTab(string key, Func<ReportSession> create)
        {
            if (create == null) throw new ArgumentNullException(nameof(create));
            return OpenTabCore(key, create);
        }

        protected override FrameworkElement CreateTabView(ITabSession session)
        {
            if (!(session is IViewType factory) || !typeof(FrameworkElement).IsAssignableFrom(factory.ViewType))
                throw new InvalidOperationException("Invalid ViewType contract.");
            var view = (FrameworkElement)Activator.CreateInstance(factory.ViewType);
            view.DataContext = session;
            return view;
        }
    }
}
