using System;
using System.Collections.ObjectModel;
using System.Net.Http;
using System.Reactive.Disposables;
using System.Threading.Tasks;
using System.Windows.Input;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace IndependentDemo.Desktop
{
    public sealed class AnalysisWorkspaceViewModel : BaseViewModel
    {
        #region Fields
        private int _sequence;
        private bool _initialized;
        private readonly Action _verifyAccess;
        private readonly HttpClient _http = new HttpClient
        {
            BaseAddress = new Uri("http://127.0.0.1:8765/"),
            Timeout = TimeSpan.FromSeconds(10)
        };
        #endregion

        #region Events
        public event Action<Exception> OperationFailed;
        #endregion

        #region Properties
        public TabWorkspace<ITabSession> Workspace { get; }

        public LotVariablePreviewModel PreviewModel { get; }

        private int _selectedPageIndex;
        public int SelectedPageIndex
        {
            get => _selectedPageIndex;
            set => SetPropertyChanged(ref _selectedPageIndex, value);
        }

        public TabEntry<ITabSession> SelectedReport
        {
            get => Workspace.Selected;
            set
            {
                if (value != null && !Workspace.IsChanging && !ReferenceEquals(Workspace.Selected, value))
                {
                    Workspace.Select(value.Key);
                }
            }
        }
        public ReadOnlyObservableCollection<TabEntry<ITabSession>> AnalysisTabItems => Workspace.Items;
        public int[] DataCounts { get; }
        private int _dataCount = 10000;
        public int DataCount
        {
            get => _dataCount;
            set => SetPropertyChanged(ref _dataCount, value);
        }

        private int _selectedTabIndex = -1;
        public int SelectedTabIndex
        {
            get => _selectedTabIndex;
            set => SetPropertyChanged(ref _selectedTabIndex, value);
        }
        #endregion

        #region Commands
        private ICommand _initializeCommand;
        public ICommand InitializeCommand
            => _initializeCommand ?? (_initializeCommand = CreateCommand(Initialize, onError: OnOperationFailed));

        private ICommand _addReportCommand;
        public ICommand AddReportCommand
            => _addReportCommand ?? (_addReportCommand = CreateCommand(AddReport, onError: OnOperationFailed));

        private ICommand _reopenCommand;
        public ICommand ReopenCommand
            => _reopenCommand ?? (_reopenCommand = CreateCommand(Reopen, onError: OnOperationFailed));
        private ICommand _moveTabCommand;
        public ICommand MoveTabCommand
            => _moveTabCommand ?? (_moveTabCommand = CreateCommand<string>(MoveTab, onError: OnOperationFailed));

        private ICommand _closeOthersCommand;
        public ICommand CloseOthersCommand
            => _closeOthersCommand ?? (_closeOthersCommand = CreateAsyncCommand(CloseOthersAsync, onError: OnOperationFailed));

        private ICommand _closeReportsCommand;
        public ICommand CloseReportsCommand
            => _closeReportsCommand ?? (_closeReportsCommand = CreateAsyncCommand(CloseReportsAsync, onError: OnOperationFailed));
        #endregion

        #region Constructors
        public AnalysisWorkspaceViewModel(Action verifyAccess)
        {
            _verifyAccess = verifyAccess ?? throw new ArgumentNullException(nameof(verifyAccess));
            // 열린 탭 수를 임의로 제한하지 않고 실제 메모리와 종료 정책에 따라 관리한다.
            Workspace = new TabWorkspace<ITabSession>(verifyAccess, int.MaxValue);
            Workspace.SelectionChanged += OnSelected;
            Subscriptions.Add(Disposable.Create(() => Workspace.SelectionChanged -= OnSelected));
            PreviewModel = new LotVariablePreviewModel(OpenPreview, OnOperationFailed);
            Subscriptions.Add(PreviewModel);

            DataCounts = new[]
            {
                1000, 10000, 100000
            };
        }
        #endregion

        #region Methods
        private void Initialize()
        {
            if (_initialized)
            {
                return;
            }

            _initialized = true;

            Workspace.Open("home", () => CreateReport("Overview", true, 1000));
            PreviewModel.Search();
        }

        private ReportSession CreateReport(string title, bool pinned, int count) => new ReportSession(title,
            pinned, count, _http, _verifyAccess, CurrentGUID);
        // 미리보기의 고유 키로 기존 Report를 찾아 동일 데이터와 화면 상태를 재사용한다.
        public void OpenPreview(PreviewMetadata data)
        {
            Workspace.Open($"preview-{data.Key}", () => new ReportSession(data.Header, false, data.Count, _http,
                _verifyAccess, CurrentGUID, data.Seed));
            SelectedPageIndex = 0;
        }

        private void OnOperationFailed(Exception error)
        {
            OperationFailed?.Invoke(error);
        }

        private void AddReport()
        {
            int id = ++_sequence;
            Workspace.Open($"report-{id}", () => CreateReport($"Report {id}", false, DataCount));
        }

        private void Reopen()
        {
            var current = Workspace.Selected;
            if (current != null) Workspace.Open(current.Key,
                () => throw new InvalidOperationException("Duplicate factory must not run."));
        }

        private void MoveTab(string direction)
        {
            var current = Workspace.Selected;
            if (current == null || Workspace.IsChanging || !int.TryParse(direction, out int offset))
            {
                return;
            }

            int target = Workspace.Items.IndexOf(current) + offset;
            if (target >= 0 && target < Workspace.Items.Count)
            {
                Workspace.Move(current.Key, target);
                OnSelected();
            }
        }

        private Task CloseOthersAsync()
        {
            return Workspace.Selected == null || Workspace.IsChanging
                ? Task.CompletedTask : Workspace.CloseOthersAsync(Workspace.Selected.Key);
        }

        private Task CloseReportsAsync()
        {
            return Workspace.IsChanging ? Task.CompletedTask : Workspace.CloseAllAsync();
        }

        private void OnSelected()
        {
            SelectedTabIndex = Workspace.Selected == null ? -1 : Workspace.Items.IndexOf(Workspace.Selected);
            OnPropertyChanged(nameof(SelectedReport));
        }
        // Window는 비동기 종료가 끝난 뒤 이 ViewModel과 HTTP 서비스를 해제한다.
        protected override void DisposeManagedObjects() => _http.Dispose();
        #endregion
    }
}
