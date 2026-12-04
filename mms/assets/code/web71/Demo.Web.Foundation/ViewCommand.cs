using System;
using System.Windows.Input;

namespace MmsWebLab
{
    // 순수 View 동작에만 사용한다. 업무 명령은 LifetimeViewModel의 ReactiveCommand를 사용한다.
    public sealed class ViewCommand<T> : ICommand
    {
#region Fields
        private readonly Action<T> _execute;
#endregion
#region Events
        public event EventHandler CanExecuteChanged
        {
            add
            {
            }

            remove
            {
            }
        }
#endregion
#region Constructors
        public ViewCommand(Action<T> execute)
        {
            _execute = execute ?? throw new ArgumentNullException(nameof(execute));
        }
#endregion
#region Methods
        public bool CanExecute(object parameter) => parameter is T || parameter == null && default(T)is null;

        public void Execute(object parameter)
        {
            if (CanExecute(parameter))
            {
                _execute((T)parameter);
            }
        }
#endregion
    }
}
