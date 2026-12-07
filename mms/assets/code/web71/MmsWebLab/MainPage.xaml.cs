using System;
using System.Diagnostics.CodeAnalysis;
using System.ComponentModel;
using IndependentDemo.Core;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

namespace MmsWebLab
{
    public partial class MainPage : UserControl
    {
        #region Fields
        private int _reportedHeight;
        private bool _shellSent;
        private string _lastPreviewState;
        private AnalysisWorkspaceViewModel _workspace;
        private FrameworkElement _diagnosticView;
        private DeferredReportSession _inspectedSession;
        private bool _inspectorRefreshQueued;
        private bool _showFullIdentifiers;

        #endregion

        #region Constructors
        [DynamicDependency(nameof(InspectorToggleAction), typeof(MainPage))]
        [DynamicDependency(nameof(InspectorRefreshAction), typeof(MainPage))]
        [DynamicDependency(nameof(InspectorIdentifiersAction), typeof(MainPage))]
        public MainPage()
        {
            InitializeComponent();
        }

        #endregion

        #region Methods
        internal void AttachWorkspace(AnalysisWorkspaceViewModel workspace)
        {
            _workspace = workspace ?? throw new ArgumentNullException(nameof(workspace));
            _workspace.PropertyChanged += OnWorkspaceChanged;
            _workspace.PreviewModel.PropertyChanged += OnPreviewChanged;
            DataContext = workspace;
        }

        internal void ReleaseWorkspace()
        {
            ObserveInspectorSession(null);
            if (_workspace != null)
            {
                _workspace.PropertyChanged -= OnWorkspaceChanged;
                _workspace.PreviewModel.PropertyChanged -= OnPreviewChanged;
                _workspace = null;
            }
            ResourceCleanup.RunAll(
                () => ReportTabs.Workspace = null,
                () => DataContext = null);
        }

        private void OnWorkspaceChanged(object sender, PropertyChangedEventArgs args)
        {
            if (args.PropertyName == nameof(AnalysisWorkspaceViewModel.SelectedPageIndex))
            {
                SendPreviewState();
            }

            if (args.PropertyName == nameof(AnalysisWorkspaceViewModel.ReportStatus) ||
                args.PropertyName == nameof(AnalysisWorkspaceViewModel.SelectedEntry) ||
                args.PropertyName == nameof(AnalysisWorkspaceViewModel.SelectedPageIndex))
            {
                QueueInspectorRefresh();
            }
        }

        public void InspectorToggleAction()
        {
            bool show = InspectorPanel.Visibility != Visibility.Visible;
            InspectorPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            InspectorRefresh.Visibility = InspectorPanel.Visibility;
            InspectorIdentifiers.Visibility = InspectorPanel.Visibility;
            InspectorToggle.Content = show ? "객체 관계 및 수명 숨기기" : "객체 관계 및 수명 보기";
            if (show)
            {
                RefreshInspector();
            }
            else
            {
                ObserveInspectorSession(null);
                _showFullIdentifiers = false;
                InspectorIdentifiers.Content = "전체 GUID 보기";
                InspectorMetrics.Text = string.Empty;
                InspectorObjects.Text = string.Empty;
            }
        }

        public void InspectorRefreshAction() => RefreshInspector();

        public void InspectorIdentifiersAction()
        {
            _showFullIdentifiers = !_showFullIdentifiers;
            InspectorIdentifiers.Content = _showFullIdentifiers ? "짧은 GUID 보기" : "전체 GUID 보기";
            RefreshInspector();
        }

        private void ObserveInspectorSession(DeferredReportSession next)
        {
            if (ReferenceEquals(next, _inspectedSession))
            {
                return;
            }

            if (_inspectedSession != null)
            {
                _inspectedSession.PropertyChanged -= OnInspectorSessionChanged;
            }

            _inspectedSession = next;
            if (next != null)
            {
                next.PropertyChanged += OnInspectorSessionChanged;
            }
        }

        private void OnInspectorSessionChanged(object sender, PropertyChangedEventArgs args)
        {
            if (args.PropertyName == nameof(DeferredReportSession.Report))
            {
                QueueInspectorRefresh();
            }
        }

        private void QueueInspectorRefresh()
        {
            if (_workspace == null || InspectorPanel.Visibility != Visibility.Visible || _inspectorRefreshQueued)
            {
                return;
            }

            // Workspace 통지 이후 실제 View 캐시도 동기화된 상태에서 읽는다.
            _inspectorRefreshQueued = true;
            Dispatcher.BeginInvoke(new Action(() =>
            {
                _inspectorRefreshQueued = false;
                RefreshInspector();
            }));
        }

        private void RefreshInspector()
        {
            if (_workspace == null || InspectorPanel.Visibility != Visibility.Visible ||
                _workspace.SelectedPageIndex != 1)
            {
                ObserveInspectorSession(null);
                return;
            }

            ObserveInspectorSession(_workspace.Workspace.Selected?.Session as DeferredReportSession);
            InspectorMetrics.Text = WorkspaceInspector.DescribeMetrics(_workspace, ReportTabs);
            InspectorObjects.Text = WorkspaceInspector.DescribeObjects(_workspace, ReportTabs, _showFullIdentifiers);
        }

        private void OnPreviewChanged(object sender, PropertyChangedEventArgs args)
        {
            if (args.PropertyName == nameof(LotVariablePreviewModel.PreviewState))
            {
                SendPreviewState();
            }
        }

        private void SendPreviewState()
        {
            if (!_shellSent || _workspace == null)
            {
                return;
            }
            string state = _workspace.SelectedPageIndex == 0 ? _workspace.PreviewModel.PreviewState : "report";
            if (state == _lastPreviewState)
            {
                return;
            }
            _lastPreviewState = state;
            OpenSilver.Interop.ExecuteJavaScriptVoid("window.parent.postMessage({type:'mms-lab-preview-state',state:$0},location.origin)", state);
        }

        internal async Task ProbeAttachedViewAsync(FrameworkElement view)
        {
            if (_diagnosticView != null)
            {
                throw new InvalidOperationException("A diagnostic view is already attached.");
            }

            _diagnosticView = view;
            var loaded = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            RoutedEventHandler onLoaded = (sender, args) => loaded.TrySetResult(true);
            view.Loaded += onLoaded;
            var row = new RowDefinition { Height = GridLength.Auto };
            LabRoot.RowDefinitions.Add(row);
            try
            {
                Grid.SetRow(view, LabRoot.RowDefinitions.Count - 1);
                LabRoot.Children.Add(view);
                if (await Task.WhenAny(loaded.Task, Task.Delay(5000)) != loaded.Task)
                {
                    throw new TimeoutException("Diagnostic view did not load.");
                }

                // 실제 native template와 virtualizing container가 레이아웃에 참가하도록 한다.
                await Task.Delay(250);
            }
            finally
            {
                view.Loaded -= onLoaded;
                LabRoot.Children.Remove(view);
                LabRoot.RowDefinitions.Remove(row);
                _diagnosticView = null;
            }
        }

        private void OnLabSizeChanged(object sender, SizeChangedEventArgs e)
        {
            int height = (int)Math.Ceiling(e.NewSize.Height);
            if (height <= 0 || height == _reportedHeight)
            {
                return;
            }

            _reportedHeight = height;
            if (!_shellSent)
            {
                _shellSent = true;
                OpenSilver.Interop.ExecuteJavaScriptVoid("window.parent.postMessage({type:'mms-lab-shell-ready'},location.origin)");
            }
            SendPreviewState();
            using var result = OpenSilver.Interop.ExecuteJavaScript("window.parent.postMessage({type:'mms-lab-size',height:$0},location.origin)", height);
        }
        #endregion
    }
}
