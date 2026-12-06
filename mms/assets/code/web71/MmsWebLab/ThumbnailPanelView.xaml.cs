using IndependentDemo.Core;
using System.Windows.Controls;

namespace MmsWebLab
{
    public partial class ThumbnailPanelView : ListBox
    {
        public ThumbnailPanelView()
        {
            InitializeComponent();
            VisualLifetimeProbe.Track("ThumbnailPanelView", this);
            DefaultStyleKey = typeof(ListBox);
        }
    }
}
