using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 원본 이미지 탐색은 분석 화면을 차단하지 않는 독립 창이다.
    public partial class OriginalImageWindow : ChildWindow
    {
        #region Commands
        private ICommand _closeWindowCommand;
        public ICommand CloseWindowCommand
            => _closeWindowCommand ??= new ViewCommand<RoutedEventArgs>(CloseWindow);
        #endregion

        #region Constructors
        public OriginalImageWindow()
        {
            InitializeComponent();
        }
        #endregion

        #region Methods
        private void CloseWindow(RoutedEventArgs e)
        {
            Close();
        }
        #endregion
    }
}
