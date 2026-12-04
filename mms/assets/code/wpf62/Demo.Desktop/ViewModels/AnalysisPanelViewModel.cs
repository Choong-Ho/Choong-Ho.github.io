using System;
using System.Windows.Input;
using IndependentDemo.Foundation;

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
        public ICommand SelectCommand
            => _selectCommand ?? (_selectCommand = CreateCommand<(int[] Ids, bool Toggle)>(
                request => Select(request.Ids, request.Toggle), onError: OnSelectionFailed));
        #endregion

        #region Constructors
        protected AnalysisPanelViewModel(string parent, Type view, string header, bool project) : base(parent,
            view, header, false)
        {
            _link = new ScopedSelectionLink(ParentGUID, CurrentGUID, project);
            _link.Received += OnReceived;
            Subscriptions.Add(_link);
        }
        #endregion

        #region Methods
        protected virtual void OnReceived(AnalysisChanged message)
        {
        }

        private void OnSelectionFailed(Exception error) => System.Diagnostics.Debug.WriteLine(error);

        public void Select(int[] ids, bool toggle) => _link.Select(ids, toggle);

        protected void SelectGroup(int jobId, int[] ids, bool toggle) => _link.Select(ids, toggle, jobId);
        #endregion
    }
}
