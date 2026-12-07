using System;
using System.Windows.Input;
using IndependentDemo.Foundation;
using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    public abstract class AnalysisPanelViewModel : TabItemContentViewModel, IAnalysisModule
    {
        #region Fields
        private readonly ScopedSelectionLink _link;
        #endregion

        #region Events
        public event Action Changed
        {
            add => _link.Changed += value;
            remove => _link.Changed -= value;
        }
        #endregion

        #region Commands
        private ICommand _selectCommand;
        public ICommand SelectCommand => _selectCommand ?? (_selectCommand = CreateCommand<(int[] Ids, bool Toggle)>(request => Select(request.Ids, request.Toggle)));
        #endregion

        #region Constructors
        protected AnalysisPanelViewModel(string parent, Type view, string header, ReportMessageBus bus) : base(parent, view, header, false)
        {
            _link = new ScopedSelectionLink(ParentGUID, CurrentGUID, bus);
            _link.Received += OnReceived;
            Subscriptions.Add(_link);
        }
        #endregion

        #region Methods
        protected virtual void OnReceived(AnalysisChanged message)
        {
        }

        public void Select(int[] ids, bool toggle) => _link.Select(ids, toggle);

        protected void SelectOrderedRange(MeasurementOrder order, int first, int last, bool toggle)
            => _link.SelectOrderedRange(order, first, last, toggle);

        protected void SelectEntireReport() => _link.SelectEntireReport();

        protected void SelectGroup(int jobId, int[] ids, bool toggle) => _link.Select(ids, toggle, jobId);
        #endregion
    }
}
