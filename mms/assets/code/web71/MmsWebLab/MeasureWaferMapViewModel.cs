using IndependentDemo.Visualization;
using MmsWebLab;

namespace IndependentDemo.Desktop
{
    // Report 소속 업무 모듈과 독립 맵 엔진을 구분하고 맵이 자체 옵션을 소유하도록 한다.
    public sealed class MeasureWaferMapViewModel : AnalysisItemViewModel
    {
        public MeasureWaferMapViewModel(string parent) : base(parent)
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
