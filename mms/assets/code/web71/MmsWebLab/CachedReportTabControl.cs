using System;
using System.Windows;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    public sealed class CachedReportTabControl : CachedTabControl
    {
        protected override FrameworkElement CreateView(ITabSession session)
        {
            // IViewType 설계 계약은 유지하고, 등록된 실제 View만 생성한다.
            return session switch
            {
                DeferredReportSession deferred when deferred.ViewType == typeof(DeferredReportView) =>
                    new DeferredReportView(),
                ReportSession report when report.ViewType == typeof(ReportView) => new ReportView(),
                _ => throw new InvalidOperationException("Unregistered Report view.")
            };
        }
    }
}
