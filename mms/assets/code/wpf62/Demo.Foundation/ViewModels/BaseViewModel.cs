using System;

namespace IndependentDemo.Foundation
{
    // 독립적인 화면 또는 기능의 식별 계약. 다른 구성 요소를 멤버로 소유할 수 있다.
    public abstract class BaseViewModel : LifetimeViewModel, ICurrent
    {
        #region Properties
        public string CurrentGUID { get; } = Guid.NewGuid().ToString();
        #endregion
    }
}
