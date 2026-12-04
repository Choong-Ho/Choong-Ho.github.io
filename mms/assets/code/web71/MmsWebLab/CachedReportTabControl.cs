using System;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    public sealed class CachedReportTabControl : CachedTabControl
    {
        protected override Type GetViewType(ITabSession session) => ((IViewType)session).ViewType;
    }
}
