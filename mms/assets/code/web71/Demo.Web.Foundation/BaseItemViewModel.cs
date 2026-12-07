using System;

namespace IndependentDemo.Foundation
{
    // 화면에 소속되는 구성 요소. 자신도 다른 Item을 소유할 수 있으며, 상위 타입에는 의존하지 않는다.
    public abstract class BaseItemViewModel : LifetimeViewModel, ICurrent, IParent
    {
        #region Properties
        public string ParentGUID
        {
            get;
        }

        public string CurrentGUID
        {
            get;
        } = Guid.NewGuid().ToString();
        #endregion

        #region Constructors
        protected BaseItemViewModel(string parentGUID)
        {
            ParentGUID = parentGUID ?? throw new ArgumentNullException(nameof(parentGUID));
        }
        #endregion
    }
}
