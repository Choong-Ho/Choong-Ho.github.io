using System;
using System.Collections.Generic;
using IndependentDemo.Core;
using System.ComponentModel;
using System.Runtime.CompilerServices;

namespace IndependentDemo.Foundation
{
    public abstract class NotifyPropertyChanged : INotifyPropertyChanged
    {
        #region Events
        public event PropertyChangedEventHandler PropertyChanged;
        #endregion

        #region Methods
        protected void SetPropertyChanged<T>(ref T field, T value, [CallerMemberName] string name = null)
        {
            if (EqualityComparer<T>.Default.Equals(field, value))
            {
                return;
            }

            field = value;
            OnPropertyChanged(name);
        }

        protected void OnPropertyChanged([CallerMemberName] string name = null)
        {
            var handlers = PropertyChanged;
            if (handlers == null)
            {
                return;
            }

            var args = new PropertyChangedEventArgs(name);
            List<Exception> errors = null;
            // Enumerate without allocating an invocation-list array for
            // every realized item notification.
            foreach (var handler in Delegate.EnumerateInvocationList(handlers))
            {
                try
                {
                    handler(this, args);
                }
                catch (Exception error)
                {
                    (errors ??= new List<Exception>()).Add(error);
                }
            }

            ResourceCleanup.RethrowFailures(errors);
        }
        protected void ClearPropertyChangedHandlers()
        {
            PropertyChanged = null;
        }
        #endregion
    }
}
