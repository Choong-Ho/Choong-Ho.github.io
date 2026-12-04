using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using IndependentDemo.Core;

namespace MmsWebLab
{
    public partial class PreviewWorkspaceView : UserControl
    {
        #region Commands
        private ICommand _pageCommand;
        public ICommand PageCommand
            => _pageCommand ??= new ViewCommand<string>(MovePage);
        #endregion

        #region Constructors
        public PreviewWorkspaceView()
        {
            InitializeComponent();
        }
        #endregion

        #region Methods
        // 페이지 이동은 업무 모델 대신 실제 패널의 뷰포트에 위임한다.
        private void MovePage(string direction)
        {
            var panel = FindPanel(PreviewList);
            if (panel == null)
            {
                return;
            }

            if (direction == "previous")
            {
                panel.PageUp();
            }
            else if (direction == "next")
            {
                panel.PageDown();
            }
        }

        private static VirtualizingWrapPanel FindPanel(DependencyObject parent)
        {
            if (parent is VirtualizingWrapPanel panel)
            {
                return panel;
            }

            int count = VisualTreeHelper.GetChildrenCount(parent);
            for (int i = 0; i < count; i++)
            {
                var result = FindPanel(VisualTreeHelper.GetChild(parent, i));
                if (result != null)
                {
                    return result;
                }
            }

            return null;
        }
        #endregion
    }
}
