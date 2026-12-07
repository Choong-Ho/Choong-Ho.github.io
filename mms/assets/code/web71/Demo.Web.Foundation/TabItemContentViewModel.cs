using System;
using System.Threading.Tasks;
using IndependentDemo.Core;

namespace IndependentDemo.Foundation
{
    // 탭으로 표시할 수 있는 객체의 별도 계약: View 생성 타입, 헤더, 제거 가능 여부, 소속과 수명.
    public abstract class TabItemContentViewModel : LifetimeViewModel, IParent, ICurrent, ITabSession, IViewType
    {
        #region Properties
        public Type ViewType
        {
            get;
        }

        public string Header
        {
            get;
        }

        public string Title => Header;

        public bool IsDefault
        {
            get;
        }

        public bool IsPinned => IsDefault;

        public bool IsRemoveView
        {
            get;
        }

        public string ParentGUID
        {
            get;
        }

        public string CurrentGUID
        {
            get;
        } = Guid.NewGuid().ToString();

        public string ToolTip
        {
            get;
            set;
        }

        public string TabContract
        {
            get;
            set;
        }
        #endregion

        #region Constructors
        protected TabItemContentViewModel(string parentGUID, Type viewType, string header, bool isDefault, bool isRemoveView = true)
        {
            ParentGUID = parentGUID ?? throw new ArgumentNullException(nameof(parentGUID));
            IsRemoveView = isRemoveView;
            ViewType = viewType ?? throw new ArgumentNullException(nameof(viewType));
            Header = header;
            IsDefault = isDefault;
        }
        #endregion

        #region Methods
        public virtual Task CloseAsync() => DisposeAndWaitAsync();
        #endregion
    }
}
