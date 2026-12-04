using System;
using System.ComponentModel;
using System.Windows;

namespace IndependentDemo.Desktop
{
    public partial class MainWindow : Window
    {
        private readonly AnalysisWorkspaceViewModel _viewModel;
        private bool _closing, _closed;

        public MainWindow()
        {
            InitializeComponent();
            ReportTabs.StateChanged += RefreshStatus;
            ReportTabs.OperationFailed += ShowError;
            _viewModel = new AnalysisWorkspaceViewModel(Dispatcher.VerifyAccess);
            _viewModel.OperationFailed += ShowError;
            DataContext = _viewModel;
        }

        private void RefreshStatus() => Status.Text = $"WPF ReportTabControl → CachedTabControl → TabControl | Tabs {ReportTabs.OpenTabCount} | Views {ReportTabs.CachedViewCount} | View creations {ReportTabs.ViewCreations} | Reuses {ReportTabs.ViewCacheHits}";

        private void ShowError(Exception ex) => Status.Text = $"Operation failed: {ex.Message}";

        protected override async void OnClosing(CancelEventArgs e)
        {
            base.OnClosing(e);
            if (_closed || e.Cancel)
            {
                return;
            }
            e.Cancel = true;
            if (_closing) return;
            _closing = true;
            IsEnabled = false;
            try
            {
                await ReportTabs.ShutdownAsync();
            }
            catch (Exception ex)
            {
                System.Diagnostics.Debug.WriteLine(ex);
            }
            finally
            {
                ReportTabs.StateChanged -= RefreshStatus;
                ReportTabs.OperationFailed -= ShowError;
                _viewModel.OperationFailed -= ShowError;
                _viewModel.Dispose();
                _closed = true;
                Dispatcher.BeginInvoke(new Action(Close));
            }
        }
    }
}
