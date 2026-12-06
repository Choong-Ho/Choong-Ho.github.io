using System.Windows;
using System.Windows.Controls;

namespace MmsWebLab
{
    public partial class StandardDataFinderView : UserControl
    {
        public StandardDataFinderView() => InitializeComponent();

        private void ToggleAllClick(object sender, RoutedEventArgs args) => OptionsList.ToggleAll();
    }
}
