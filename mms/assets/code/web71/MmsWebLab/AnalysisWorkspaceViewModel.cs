using System;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Input;
using IndependentDemo.Core;
using IndependentDemo.Desktop;
using IndependentDemo.Foundation;
using System.Reactive.Disposables;

namespace MmsWebLab
{
    public sealed class AnalysisWorkspaceViewModel : BaseViewModel
    {
        #region Fields
        private readonly Func<string, string, int, int, DeferredReportSession> _createReport;
        private DeferredReportSession _active;
        private int _reportId;
        private string _error;
        private bool _shuttingDown;
        private Task _shutdown;
        #endregion
        #region Properties
        public TabWorkspace<ITabSession> Workspace
        {
            get;
        }

        public LotVariablePreviewModel PreviewModel
        {
            get;
        }

        private int _selectedPageIndex;
        public int SelectedPageIndex
        {
            get => _selectedPageIndex;
            set
            {
                if (_selectedPageIndex != value)
                {
                    _selectedPageIndex = value;
                    ResourceCleanup.RunAll(
                        () => OnPropertyChanged(nameof(SelectedPageIndex)),
                        () => PreviewModel.SetActive(_selectedPageIndex == 0),
                        UpdateActiveReport);
                }
            }
        }

        public TabEntry<ITabSession> SelectedEntry
        {
            get => Workspace.Selected;
            set
            {
                if (value != null && !Workspace.IsChanging && !ReferenceEquals(value, Workspace.Selected))
                {
                    Workspace.Select(value.Key);
                }
            }
        }

        public string ReportStatus => $"열린 Report {Workspace.Items.Count} / 생성된 세션 {Workspace.Items.Count(entry => entry.IsRealized)} / {_error}";

        public int[] Counts
        {
            get;
        } = new[]
        {
            1000,
            10000,
            100000
        };

        public int DataCount
        {
            get;
            set;
        } = 10000;
        #endregion
        #region Commands
        private ICommand _addCommand;
        public ICommand AddCommand => _addCommand ??= CreateCommand(AddReport);

        private ICommand _moveLeftCommand;
        public ICommand MoveLeftCommand => _moveLeftCommand ??= CreateCommand(() => MoveTab(-1));

        private ICommand _moveRightCommand;
        public ICommand MoveRightCommand => _moveRightCommand ??= CreateCommand(() => MoveTab(1));

        private ICommand _reopenCommand;
        public ICommand ReopenCommand => _reopenCommand ??= CreateCommand(Reopen);

        private ICommand _closeCommand;
        public ICommand CloseCommand => _closeCommand ??= CreateAsyncCommand(() => RunAsync(() => Workspace.Selected == null ? Task.CompletedTask : Workspace.CloseAsync(Workspace.Selected.Key)));

        private ICommand _closeTabCommand;
        public ICommand CloseTabCommand => _closeTabCommand ??= CreateAsyncCommand<string>(key => RunAsync(() => Workspace.CloseAsync(key)));

        private ICommand _closeOthersCommand;
        public ICommand CloseOthersCommand => _closeOthersCommand ??= CreateAsyncCommand(() => RunAsync(() => Workspace.Selected == null ? Task.CompletedTask : Workspace.CloseOthersAsync(Workspace.Selected.Key)));

        private ICommand _closeAllCommand;
        public ICommand CloseAllCommand => _closeAllCommand ??= CreateAsyncCommand(() => RunAsync(Workspace.CloseAllAsync));
        #endregion
        #region Constructors
        public AnalysisWorkspaceViewModel(Action verifyAccess, Func<string, string, int, int, DeferredReportSession> createReport)
        {
            _createReport = createReport;
            Workspace = new TabWorkspace<ITabSession>(verifyAccess, 12);
            PreviewModel = new LotVariablePreviewModel(m => Open(m.Key, m.Count, m.Seed));
            Subscriptions.Add(PreviewModel);
            Workspace.SelectionChanged += OnSelectionChanged;
            Subscriptions.Add(Disposable.Create(() => Workspace.SelectionChanged -= OnSelectionChanged));
        }
        #endregion
        #region Methods
        private void OnSelectionChanged()
        {
            ResourceCleanup.RunAll(
                UpdateActiveReport,
                () => OnPropertyChanged(nameof(ReportStatus)),
                () => OnPropertyChanged(nameof(SelectedEntry)));
        }

        private void UpdateActiveReport()
        {
            if (_shuttingDown)
            {
                return;
            }

            var next = SelectedPageIndex == 1 ? Workspace.Selected?.Session as DeferredReportSession : null;
            if (ReferenceEquals(_active, next))
            {
                return;
            }
            var previous = _active;
            _active = next;
            ResourceCleanup.RunAll(
                () => previous?.SetActive(false),
                () =>
                {
                    if (!_shuttingDown && ReferenceEquals(_active, next))
                    {
                        next?.SetActive(true);
                    }
                });
        }

        private void Reopen()
        {
            var selected = Workspace.Selected;
            if (selected != null)
            {
                Workspace.Open(selected.Key, () => throw new InvalidOperationException("Existing key must be reused."));
                OnPropertyChanged(nameof(ReportStatus));
            }
        }

        private void MoveTab(int offset)
        {
            var selected = Workspace.Selected;
            if (selected == null || Workspace.IsChanging)
            {
                return;
            }

            int target = Workspace.Items.IndexOf(selected) + offset;
            if (target >= 0 && target < Workspace.Items.Count)
            {
                Workspace.Move(selected.Key, target);
            }
        }

        private void AddReport()
        {
            int seed = ++_reportId;
            int count = DataCount;
            string key = $"Report-{seed}";
            if (!CheckOpen(key))
            {
                return;
            }

            try
            {
                // 등록 시점의 입력만 캡처하고 실제 데이터와 모듈은 선택 시점에 생성한다.
                Workspace.AddDeferred(key, key, false, () => _createReport(CurrentGUID, key, count, seed));
                _error = null;
            }
            catch (Exception error)
            {
                _error = error.Message;
                Console.Error.WriteLine(error);
            }

            OnPropertyChanged(nameof(ReportStatus));
        }

        private bool CheckOpen(string key)
        {
            if (Workspace.TryCheckOpen(key, out var reason))
            {
                return true;
            }

            _error = reason;
            OnPropertyChanged(nameof(ReportStatus));
            return false;
        }

        private void Open(string key, int count, int seed)
        {
            if (!CheckOpen(key))
            {
                return;
            }

            try
            {
                Workspace.Open(key, () => _createReport(CurrentGUID, key, count, seed));
                _error = null;
                SelectedPageIndex = 1;
            }
            catch (Exception error)
            {
                _error = error.Message;
                Console.Error.WriteLine(error);
            }

            OnPropertyChanged(nameof(ReportStatus));
        }

        public Task ShutdownAsync() => IndependentDemo.Core.ResourceCleanup.RunOnceAsync(ref _shutdown, ShutdownCoreAsync);

        private async Task ShutdownCoreAsync()
        {
            _shuttingDown = true;
            var active = _active;
            _active = null;
            Exception failure = null;
            try
            {
                await ResourceCleanup.RunAllAsync(
                    () => ResourceCleanup.Run(() => active?.SetActive(false)),
                    () => ResourceCleanup.Run(() => PreviewModel.SetActive(false)),
                    Workspace.ShutdownAsync, PreviewModel.CloseAsync);
            }
            catch (Exception error)
            {
                failure = error;
            }

            ResourceCleanup.RunAll(
                Dispose,
                () =>
                {
                    if (failure != null)
                    {
                        System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(failure).Throw();
                    }
                });
        }

        private async Task RunAsync(Func<Task> action)
        {
            try
            {
                await action();
                _error = null;
            }
            catch (Exception error)
            {
                _error = error.Message;
                Console.Error.WriteLine(error);
            }

            OnPropertyChanged(nameof(ReportStatus));
        }
        #endregion
    }
}
