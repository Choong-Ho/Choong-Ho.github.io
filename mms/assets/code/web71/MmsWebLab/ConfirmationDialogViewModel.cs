using System.Windows.Input;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    public sealed class ConfirmationDialogViewModel : DialogBaseViewModel
    {
        #region Properties
        public string Message
        {
            get;
        }

        public bool Confirmed
        {
            get;
            private set;
        }
        #endregion

        #region Commands
        private ICommand _confirmCommand;
        public override ICommand ConfirmCommand => _confirmCommand ??= CreateCommand(Confirm);
        #endregion

        #region Constructors
        public ConfirmationDialogViewModel(string title, string message) : base(typeof(ConfirmationDialogView), title)
        {
            Message = message;
        }
        #endregion

        #region Methods
        private void Confirm()
        {
            Confirmed = true;
            RequestClose();
        }
        #endregion
    }
}
