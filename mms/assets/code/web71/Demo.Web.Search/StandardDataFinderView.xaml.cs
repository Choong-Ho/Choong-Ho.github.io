using System.Diagnostics.CodeAnalysis;
using System.Windows.Controls;

namespace MmsWebLab
{
    public partial class StandardDataFinderView : UserControl
    {
        // 일괄 선택은 CheckedListBox의 UI 기능이며 업무 ViewModel이나 코드비하인드의 책임이 아니다.
        [DynamicDependency(nameof(CheckedListBox.ToggleAll), typeof(CheckedListBox))]
        public StandardDataFinderView() => InitializeComponent();
    }
}
