using System.Diagnostics.CodeAnalysis;
using IndependentDemo.Core;
using System.Windows.Controls;

namespace MmsWebLab
{
    public partial class DetailPanelView : UserControl
    {
        #region Constructors
        // CallMethodAction는 이름으로 View 컨트롤의 메서드를 호출한다. Trim에서도 보존한다.
        [DynamicDependency(nameof(PagedListBox.PreviousPage), typeof(PagedListBox))]
        [DynamicDependency(nameof(PagedListBox.NextPage), typeof(PagedListBox))]
        public DetailPanelView()
        {
            InitializeComponent();
            VisualLifetimeProbe.Track("DetailPanelView", this);
        }
        #endregion

    }
}
