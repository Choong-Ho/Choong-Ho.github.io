using System.Windows;

namespace IndependentDemo.Foundation
{
    public class CWindow : Window
    {
        public CWindow()
        {
            WindowStartupLocation = WindowStartupLocation.CenterOwner;
            SizeToContent = SizeToContent.WidthAndHeight;
        }
    }
}
