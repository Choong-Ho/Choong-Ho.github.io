using System;
using System.Runtime.ExceptionServices;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    // 탭의 등록/활성화와 실제 Report의 생성 및 소유권을 분리한다.
    public sealed class DeferredReportSession : TabItemContentViewModel
    {
        #region Fields
        private readonly int _count;
        private readonly int _seed;
        private Func<AnalysisState, Task<ReportSession>> _createReport;
        private CancellationTokenSource _pending;
        private Task _loading;
        private Task _closing;
        private Task _reportClose;
        private bool _active;
        private bool _failed;
        private bool _closingViaAsync;
        #endregion

        #region Properties
        private ReportSession _report;
        public ReportSession Report
        {
            get => _report;
            private set => SetPropertyChanged(ref _report, value);
        }

        private string _loadingStatus = "분석 준비 중";
        public string LoadingStatus
        {
            get => _loadingStatus;
            private set => SetPropertyChanged(ref _loadingStatus, value);
        }
        #endregion

        #region Constructors
        public DeferredReportSession(string parent, string title, int count, int seed,
            Func<AnalysisState, Task<ReportSession>> createReport) : base(parent, typeof(DeferredReportView), title, false)
        {
            _count = count;
            ReportLifetimeDiagnostics.Track("Deferred", this);
            _seed = seed;
            _createReport = createReport ?? throw new ArgumentNullException(nameof(createReport));
        }
        #endregion

        #region Methods
        public void SetActive(bool active)
        {
            if (IsDisposed || _closing != null || _active == active)
            {
                return;
            }
            _active = active;
            if (!active)
            {
                // 완성된 Report는 유지하며 아직 준비 중인 요청만 취소한다.
                _failed = false;
                ResourceCleanup.RunAll(() => _pending?.Cancel(), () => Report?.SetActive(false));
                return;
            }
            ResourceCleanup.RunAll(() => Report?.SetActive(true), StartIfNeeded);
        }

        private void StartIfNeeded()
        {
            if (!_active || _failed || IsDisposed || _closing != null || Report != null || _pending != null)
            {
                return;
            }
            var request = _pending = new CancellationTokenSource();
            _ = ResourceCleanup.RunOnceAsync(ref _loading, () => LoadAsync(request));
        }

        private async Task LoadAsync(CancellationTokenSource request)
        {
            ReportSession report = null;
            Exception failure = null;
            try
            {
                try
                {
                    // 선택 이벤트와 View 생성 호출 스택을 벗어난 뒤 준비한다.
                    await Task.Delay(1, request.Token);
                    LoadingStatus = "계측 데이터 및 인덱스 준비 중";
                    request.Token.ThrowIfCancellationRequested();
                    var state = await AnalysisState.CreateAsync(_count, _seed, request.Token);
                    await Task.Delay(1, request.Token);
                    LoadingStatus = "분석 모듈 준비 중";
                    request.Token.ThrowIfCancellationRequested();
                    report = await _createReport(state);
                    request.Token.ThrowIfCancellationRequested();
                    await report.InitializeAsync(request.Token);
                    request.Token.ThrowIfCancellationRequested();
                    if (!IsDisposed && _closing == null && _active)
                    {
                        // A notification can fail or close the owner during
                        // publication. Keep the local ownership until it returns.
                        Report = report;
                        report = null;
                    }
                }
                catch (OperationCanceledException error) when (request.IsCancellationRequested && error.CancellationToken == request.Token)
                {
                    // 취소된 준비 작업은 게시하지 않는다.
                }
                catch (Exception error)
                {
                    failure = error;
                }

                // 게시하지 못한 Report도 준비 요청의 소유 자원이다.
                if (report != null)
                {
                    // The setter commits its field before invoking observers.
                    // Roll back only our own publication, never a newer owner.
                    if (ReferenceEquals(Report, report))
                    {
                        try { Report = null; }
                        catch (Exception error)
                        {
                            failure = failure == null ? error : new AggregateException(failure, error);
                        }
                    }

                    try { await report.CloseAsync(); }
                    catch (Exception error)
                    {
                        failure = failure == null ? error : new AggregateException(failure, error);
                    }
                }

                if (failure != null)
                {
                    if (!IsDisposed && _closing == null)
                    {
                        _failed = true;
                        try { LoadingStatus = $"분석 준비 실패: {failure.Message}"; }
                        catch (Exception error) { failure = new AggregateException(failure, error); }
                    }

                    // 상태 알림에서 종료가 재진입할 수 있다.
                    if (IsDisposed || _closing != null)
                    {
                        if (failure is OperationCanceledException)
                        {
                            throw new AggregateException(failure);
                        }

                        ExceptionDispatchInfo.Capture(failure).Throw();
                    }
                    Console.Error.WriteLine(failure);
                }
            }
            finally
            {
                _pending = null;
                // 직접 Dispose 뒤의 늦은 CloseAsync도 drain 결과를 인수한다.
                if (!IsDisposed && _closing == null)
                {
                    _loading = null;
                }
                request.Dispose();
                StartIfNeeded();
            }
        }

        public override Task CloseAsync()
        {
            if (_closing == null)
            {
                _active = false;
                _closingViaAsync = true;
                return ResourceCleanup.RunOnceAsync(ref _closing, CloseCoreAsync);
            }
            return _closing;
        }

        private async Task CloseCoreAsync()
        {
            var loading = _loading ?? Task.CompletedTask;
            await ResourceCleanup.CompleteAfterAsync(DisposeAndWaitAsync(),
                () => ResourceCleanup.RunAllAsync(() => loading,
                    () => _reportClose ?? Task.CompletedTask));
        }

        protected override void DisposeManagedObjects()
        {
            _active = false;
            _createReport = null;
            var pending = _pending;
            var report = Report;
            if (!_closingViaAsync && _loading != null)
            {
                _ = ObserveCloseAsync(_loading);
            }
            ResourceCleanup.RunAll(
                () => pending?.Cancel(),
                () =>
                {
                    if (report == null)
                    {
                        return;
                    }

                    try
                    {
                        Report = null;
                    }
                    finally
                    {
                        _reportClose = ResourceCleanup.RunAllAsync(report.CloseAsync);
                        if (!_closingViaAsync)
                        {
                            _ = ObserveCloseAsync(_reportClose);
                        }
                    }
                });
        }

        private async Task ObserveCloseAsync(Task close)
        {
            try
            {
                await close;
            }
            catch (Exception error)
            {
                if (!_closingViaAsync)
                {
                    Console.Error.WriteLine(error);
                }
            }
        }
        #endregion
    }
}
