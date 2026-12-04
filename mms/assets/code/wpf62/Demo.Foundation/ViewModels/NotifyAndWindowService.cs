using System;
using System.Windows;

namespace IndependentDemo.Foundation
{
    public abstract class NotifyAndWindowService : NotifyPropertyChanged, ICreateWindowService
    {
        #region Properties
        protected IDialogWindow DialogWindowService => CreateService<IDialogWindow>();

        protected IMessageBoxWindow MsgBoxWindowService => CreateService<IMessageBoxWindow>();
        #endregion

        #region Methods
        public virtual T CreateService<T>() where T : class
        {
            // 타입 키로 공통 서비스를 찾는다. 상태 없는 서비스는 애플리케이션에서 재사용한다.
            return Application.Current.TryFindResource(typeof(T)) as T
                ?? throw new InvalidOperationException($"Window service not registered: {typeof(T).Name}");
        }
        #endregion
    }
}
