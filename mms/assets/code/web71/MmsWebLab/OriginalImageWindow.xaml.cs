using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Controls;
using System.Windows.Input;
using System.Collections.Specialized;
using IndependentDemo.Core;

namespace MmsWebLab
{
    public partial class OriginalImageWindow : ChildWindow
    {
#region Commands
        private ICommand _closeWindowCommand;
        public ICommand CloseWindowCommand => _closeWindowCommand ??= new ViewCommand<System.Windows.RoutedEventArgs>(CloseWindow);
#endregion
        public OriginalImageWindow() => InitializeComponent();

        private void CloseWindow(System.Windows.RoutedEventArgs e) => Close();
    }
}
