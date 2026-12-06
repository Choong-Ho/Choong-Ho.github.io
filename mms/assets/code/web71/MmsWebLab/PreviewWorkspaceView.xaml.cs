using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace MmsWebLab
{
    public partial class PreviewWorkspaceView : UserControl
    {
        public PreviewWorkspaceView()
        {
            InitializeComponent();
        }

        private void PreviousPageClick(object sender, RoutedEventArgs args)
        {
            FindPanel(PreviewList)?.PageUp();
        }

        private void NextPageClick(object sender, RoutedEventArgs args)
        {
            FindPanel(PreviewList)?.PageDown();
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
    }
}
