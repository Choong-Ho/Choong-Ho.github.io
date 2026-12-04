using System;
using System.Windows.Input;
using IndependentDemo.Foundation;

namespace IndependentDemo.Desktop
{
    public abstract class AnalysisItemViewModel : BaseItemViewModel, IAnalysisModule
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
        protected AnalysisItemViewModel(string parent) : base(parent)
        {
            _link = new ScopedSelectionLink(ParentGUID, CurrentGUID, true);
            Subscriptions.Add(_link);
        }
        #endregion

        #region Methods
        private void OnSelectionFailed(Exception error) => System.Diagnostics.Debug.WriteLine(error);

        public void Select(int[] ids, bool toggle) => _link.Select(ids, toggle);
        #endregion
    }
}
