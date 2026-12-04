using System.Windows.Media.Imaging;
using System.Windows;

namespace IndependentDemo.Imaging
{
    public static class Placeholder
    {
        public static BitmapSource Image => (BitmapSource)Application.Current.FindResource("EmptyThumbnail");
    }
}
