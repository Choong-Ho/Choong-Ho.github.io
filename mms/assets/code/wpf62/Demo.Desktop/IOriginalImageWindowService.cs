using System.Windows;
using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    public interface IOriginalImageWindowService
    {
        Window Create(ReportSession session, Measurement row, Window owner);
    }
}
