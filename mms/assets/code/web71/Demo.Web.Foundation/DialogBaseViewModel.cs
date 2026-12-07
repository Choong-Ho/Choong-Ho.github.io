using System;
using System.Windows.Input;

namespace IndependentDemo.Foundation
{
    public abstract class DialogBaseViewModel : LifetimeViewModel, IViewType
    {
        #region Properties
        public string Title
        {
            get;
        }

        public Type ViewType
        {
            get;
        }
        #endregion

        #region Events
        public event Action CloseRequested;
        #endregion

        #region Commands
        public abstract ICommand ConfirmCommand
        {
            get;
        }

        private ICommand _cancelCommand;
        public ICommand CancelCommand => _cancelCommand ??= CreateCommand(RequestClose);
        #endregion

        #region Constructors
        protected DialogBaseViewModel(Type type, string title)
        {
            ViewType = type;
            Title = title;
        }
        #endregion

        #region Methods
        protected void RequestClose() => CloseRequested?.Invoke();

        protected override void DisposeManagedObjects()
        {
            CloseRequested = null;
        }
        #endregion
    }
}
