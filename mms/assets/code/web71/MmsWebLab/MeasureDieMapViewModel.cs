using IndependentDemo.Visualization;
using MmsWebLab;

namespace IndependentDemo.Desktop
{
    public sealed class MeasureDieMapViewModel : AnalysisPanelViewModel
    {
        public MeasureDieMapViewModel(string parent) : base(parent, typeof(MapView), "DieMap", true)
        {
            Map = new WaferMapViewModel();
            MapB = new WaferMapViewModel();
            Subscriptions.Add(MapB);
            Subscriptions.Add(Map);
        }

        public WaferMapViewModel Map { get; }

        public WaferMapViewModel MapB { get; }
    }
}
