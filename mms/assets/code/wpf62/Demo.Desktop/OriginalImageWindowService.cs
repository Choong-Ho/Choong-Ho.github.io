using System.Windows;
using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    public sealed class OriginalImageWindowService : IOriginalImageWindowService
    {
        public Window Create(ReportSession session, Measurement row, Window owner)
        {
            return new OriginalWindow(new OriginalImagePopupViewModel(session, row))
            {
                Owner = owner
            };
        }
    }
}
