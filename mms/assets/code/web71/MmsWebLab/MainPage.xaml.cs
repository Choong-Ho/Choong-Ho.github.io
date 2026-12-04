using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Controls;
using System.Windows.Input;
using System.Collections.Specialized;
using IndependentDemo.Core;

namespace MmsWebLab
{
    public partial class MainPage : UserControl
    {
        private readonly AnalysisWorkspaceViewModel _model;

        public MainPage()
        {
            ReactiveUI.RxApp.MainThreadScheduler = System.Reactive.Concurrency.CurrentThreadScheduler.Instance;
            System.Windows.Application.Current.UnhandledException += (sender, args) => Console.Error.WriteLine("Unhandled C# exception: " + args.ExceptionObject);
            InitializeComponent();
            _model = new AnalysisWorkspaceViewModel(() => WorkspacePages.SelectedIndex = 1);
            DataContext = _model;
        }
    }
}
