using IndependentDemo.Visualization;

namespace IndependentDemo.Desktop
{
    public sealed class MeasureDieMapViewModel : AnalysisPanelViewModel
    {
        public MeasureDieMapViewModel(string parent) : base(parent, typeof(MapPanelView), "DieMap", true)
        {
            Map = new WaferMapViewModel();
            Subscriptions.Add(Map);
        }

        public WaferMapViewModel Map { get; }
    }
}
