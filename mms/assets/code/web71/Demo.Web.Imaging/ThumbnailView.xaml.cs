using System.Windows.Input;
using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Controls.Primitives;

namespace MmsWebLab
{
    public partial class ThumbnailView : UserControl
    {
#region Commands
        private ICommand _navigateViewCommand;
        public ICommand NavigateViewCommand => _navigateViewCommand ??= new ViewCommand<string>(Navigate);
#endregion
        public ThumbnailView()
        {
            InitializeComponent();
        }

        // 반복 버튼은 뷰포트 탐색만 수행한다. 모델 선택과 원본 조회는 VM 명령이다.
        private void Navigate(string direction)
        {
            if (Images.Items.Count == 0)
            {
                return;
            }

            var scroll = FindScrollViewer(Images);
            if (scroll == null)
            {
                return;
            }

            switch (direction)
            {
                case "first":
                    scroll.ScrollToHorizontalOffset(0);
                    break;
                case "last":
                    scroll.ScrollToHorizontalOffset(scroll.ExtentWidth);
                    break;
                case "prev":
                    scroll.ScrollToHorizontalOffset(Math.Max(0, scroll.HorizontalOffset - 1));
                    break;
                case "next":
                    scroll.ScrollToHorizontalOffset(scroll.HorizontalOffset + 1);
                    break;
            }
        }

        private static ScrollViewer FindScrollViewer(DependencyObject root)
        {
            if (root is ScrollViewer found)
            {
                return found;
            }

            for (int i = 0; i < VisualTreeHelper.GetChildrenCount(root); i++)
            {
                var child = FindScrollViewer(VisualTreeHelper.GetChild(root, i));
                if (child != null)
                {
                    return child;
                }
            }

            return null;
        }
    }
}
