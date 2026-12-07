using System.Windows;
using System.Windows.Input;

namespace MmsWebLab
{
    // 공통 헤더의 표시 데이터와 소유자가 제공한 Command만 연결한다.
    public sealed class CachedTabHeader
    {
        #region Properties
        public string Key
        {
            get;
        }

        public string Title
        {
            get;
        }

        public Visibility CloseVisibility
        {
            get;
        }

        public ICommand CloseCommand
        {
            get;
        }
        #endregion

        #region Constructors
        public CachedTabHeader(string key, string title, bool pinned, ICommand closeCommand)
        {
            Key = key;
            Title = title;
            CloseVisibility = pinned || closeCommand == null ? Visibility.Collapsed : Visibility.Visible;
            CloseCommand = closeCommand;
        }
        #endregion
        public override string ToString() => Title;
    }
}
