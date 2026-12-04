using System;
using System.Windows.Input;

namespace IndependentDemo.Foundation
{
    public abstract class DialogBaseViewModel : LifetimeViewModel, IViewType
    {
        protected DialogBaseViewModel(Type type, string title)
        {
            ViewType = type;
            Title = title;
        }

        public string Title { get; }
        public Type ViewType { get; }
        public abstract ICommand ConfirmCommand { get; }
        public virtual ICommand CancelCommand => null;
    }
}
