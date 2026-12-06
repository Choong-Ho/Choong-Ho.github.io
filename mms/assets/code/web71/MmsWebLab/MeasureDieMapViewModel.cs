using IndependentDemo.Visualization;
using MmsWebLab;

namespace IndependentDemo.Desktop
{
    public sealed class MeasureDieMapViewModel : AnalysisPanelViewModel
    {
        #region Constructors
        public MeasureDieMapViewModel(string parent, ReportMessageBus bus) : base(parent, typeof(MapView), "DieMap", bus)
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
    }
}
