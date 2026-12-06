using System.Windows;
using System.Windows.Controls;

namespace MmsWebLab
{
    public partial class ReportView : UserControl
    {
        public ReportView()
        {
            InitializeComponent();
            ReportLifetimeDiagnostics.Track("ReportView", this);
        }

        // 문서 스크롤은 상위 웹 페이지가 담당한다. 리스트 자체의 가상화 뷰포트는 변경하지 않는다.
        private void OnShowThumbnails(object sender, RoutedEventArgs e)
        {
            var root = Application.Current.RootVisual;
            if (root == null)
            {
                return;
            }

            var point = ThumbnailSection.TransformToVisual(root).Transform(new Point(0, 0));
            using var result = OpenSilver.Interop.ExecuteJavaScript("window.parent.postMessage({type:'mms-lab-scroll',top:$0},location.origin)", point.Y);
        }
    }
}
