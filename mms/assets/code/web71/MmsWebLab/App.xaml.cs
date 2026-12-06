using System;
using System.Threading.Tasks;
using System.Windows;

namespace MmsWebLab
{
    public sealed partial class App : Application
    {
        #region Fields
        private readonly MainPage _page;
        private Task _shutdown;
        #endregion

        #region Constructors
        public App()
        {
            InitializeComponent();
            // 앱 전체에서 한 번만 등록한다. View 생성 시 전역 설정을 반복하지 않는다.
            ReactiveUI.RxApp.MainThreadScheduler = System.Reactive.Concurrency.CurrentThreadScheduler.Instance;
            UnhandledException += (sender, args) => Console.Error.WriteLine(args.ExceptionObject);

            var page = _page = new MainPage();
            page.AttachWorkspace(new AnalysisWorkspaceViewModel(() =>
            {
                if (!page.CheckAccess())
                {
                    throw new InvalidOperationException("UI thread access required.");
                }
            }, (parent, title, count, seed) => new DeferredReportSession(parent, title, count, seed,
                state => CreateReport(parent, title, state))));
            RootVisual = page;
        }
        #endregion

        #region Methods
        internal static Task<ReportSession> CreateReport(string parent, string title, IndependentDemo.Core.AnalysisState state) =>
            ReportSession.CreateAsync(parent, title, state, store => new OriginalImageService(store),
                () => new CommonDialogService(),
                () => new BrowserReportExportService(script => OpenSilver.Interop.ExecuteJavaScriptVoid(script)));

        internal Task ProbeAttachedViewAsync(FrameworkElement view) => _page.ProbeAttachedViewAsync(view);

        public Task ShutdownAsync() => IndependentDemo.Core.ResourceCleanup.RunOnceAsync(ref _shutdown, ShutdownCoreAsync);

        private async Task ShutdownCoreAsync()
        {
            _page.IsEnabled = false;
            try
            {
                if (_page.DataContext is AnalysisWorkspaceViewModel workspace)
                {
                    await workspace.ShutdownAsync();
                }
            }
            finally
            {
                _page.ReleaseWorkspace();
            }
        }
        #endregion
    }
}
