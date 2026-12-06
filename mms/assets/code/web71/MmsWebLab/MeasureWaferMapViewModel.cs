using IndependentDemo.Visualization;
using IndependentDemo.Core;
using MmsWebLab;

namespace IndependentDemo.Desktop
{
    // Report 소속 업무 모듈과 독립 맵 엔진을 구분하고 맵이 자체 옵션을 소유하도록 한다.
    public sealed class MeasureWaferMapViewModel : AnalysisItemViewModel
    {
        #region Constructors
        public MeasureWaferMapViewModel(string parent, ReportMessageBus bus) : base(parent, bus)
        {
            Map = new WaferMapViewModel();
            Subscriptions.Add(Map);
            try
            {
                MapB = new WaferMapViewModel();
                Subscriptions.Add(MapB);
            }
            catch (System.Exception creation)
            {
                try
                {
                    Dispose();
                }
                catch (System.Exception cleanup)
                {
                    throw new System.AggregateException(creation, cleanup);
                }

                throw;
            }
        }

        #endregion

        #region Properties
        public WaferMapViewModel Map
        {
            get;
        }

        public WaferMapViewModel MapB
        {
            get;
        }
        #endregion

        #region Methods
        public void RequestOriginalImage(Measurement row)
        {
            RequestOriginal(row.Id, row.JobID);
        }
        #endregion
    }
}
