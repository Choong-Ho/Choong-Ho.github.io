using System.Diagnostics.CodeAnalysis;
using System.Windows.Controls;

namespace MmsWebLab
{
    public partial class PreviewWorkspaceView : UserControl
    {
        [DynamicDependency(nameof(PagedListBox.PreviousPage), typeof(PagedListBox))]
        [DynamicDependency(nameof(PagedListBox.NextPage), typeof(PagedListBox))]
        public PreviewWorkspaceView() => InitializeComponent();
    }
}
