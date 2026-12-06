using IndependentDemo.Core;
using System.Windows.Controls;

namespace MmsWebLab
{
    public partial class ThumbnailView : UserControl
    {
        public ThumbnailView()
        {
            InitializeComponent();
            VisualLifetimeProbe.Track("ThumbnailView", this);
        }
    }
}
