using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Runtime.CompilerServices;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Input;
using System.Windows.Controls;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;
using IndependentDemo.Desktop;
using IndependentDemo.Foundation;
using IndependentDemo.Imaging;
using ReactiveUI;
using System.Reactive.Linq;
using System.Reactive.Disposables;

namespace MmsWebLab
{
    public sealed class AnalysisWorkspaceViewModel : BaseViewModel
    {
#region Fields
        private readonly Action _showReports;
        private int _reportId;
        private string _error;
#endregion
#region Properties
        public TabWorkspace<ITabSession> Workspace { get; } = new TabWorkspace<ITabSession>(() =>
        {
        }, 12);

        public LotVariablePreviewModel PreviewModel { get; }

        public string ReportStatus => $"열린 Report {Workspace.Items.Count} / 생성된 세션 {Workspace.Items.Count(entry => entry.IsRealized)} / {_error}";

        public int[] Counts { get; } = new[]
        {
            1000,
            10000,
            100000
        };

        public int DataCount { get; set; } = 10000;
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

        private ICommand _closeOthersCommand;
        public ICommand CloseOthersCommand => _closeOthersCommand ??= CreateAsyncCommand(() => RunAsync(() => Workspace.Selected == null ? Task.CompletedTask : Workspace.CloseOthersAsync(Workspace.Selected.Key)));

        private ICommand _closeAllCommand;
        public ICommand CloseAllCommand => _closeAllCommand ??= CreateAsyncCommand(() => RunAsync(Workspace.CloseAllAsync));
#endregion
#region Constructors
        public AnalysisWorkspaceViewModel(Action showReports)
        {
            _showReports = showReports;
            PreviewModel = new LotVariablePreviewModel(m => Open(m.Key, m.Count, m.Seed));
            Subscriptions.Add(PreviewModel);
            Workspace.SelectionChanged += OnSelectionChanged;
            Subscriptions.Add(Disposable.Create(() => Workspace.SelectionChanged -= OnSelectionChanged));
        }
#endregion
#region Methods
        private void OnSelectionChanged() => OnPropertyChanged(nameof(ReportStatus));

        private void Reopen()
        {
            var selected = Workspace.Selected;
            if (selected != null)
            {
                Workspace.Open(selected.Key, () => throw new InvalidOperationException("Existing key must be reused."));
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

            try
            {
                // 등록 시점의 입력만 캡처하고 실제 데이터와 모듈은 선택 시점에 생성한다.
                Workspace.AddDeferred(key, key, false, () => new ReportSession(CurrentGUID, key, count, seed));
                _error = null;
            }
            catch (Exception error)
            {
                _error = error.Message;
                Console.Error.WriteLine(error);
            }

            OnPropertyChanged(nameof(ReportStatus));
        }

        private void Open(string key, int count, int seed)
        {
            try
            {
                Workspace.Open(key, () => new ReportSession(CurrentGUID, key, count, seed));
                _error = null;
                _showReports();
            }
            catch (Exception error)
            {
                _error = error.Message;
                Console.Error.WriteLine(error);
            }

            OnPropertyChanged(nameof(ReportStatus));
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
