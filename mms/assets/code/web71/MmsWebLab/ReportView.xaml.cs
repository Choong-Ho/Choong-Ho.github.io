using System.Windows.Input;
using System.Windows.Controls;

namespace MmsWebLab
{
    public partial class ReportView : UserControl
    {
#region Commands
        private ICommand _showThumbnailsCommand;
        public ICommand ShowThumbnailsCommand => _showThumbnailsCommand ??= new ViewCommand<System.Windows.RoutedEventArgs>(ShowThumbnails);
#endregion
        public ReportView()
        {
            InitializeComponent();
        }

        // 화면 이동만 담당하는 View 동작이며 업무 선택은 VM Command를 사용한다.
        private void ShowThumbnails(System.Windows.RoutedEventArgs e)
        {
            ReportScroll.ScrollToVerticalOffset(ReportScroll.ScrollableHeight);
        }
    }
}
