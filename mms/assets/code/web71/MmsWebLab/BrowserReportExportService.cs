using System;
using System.Globalization;
using System.Runtime.ExceptionServices;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // CSV 및 브라우저 전달은 업무 ViewModel과 분리한다. Report가 닫히면 진행 중인 출력을 취소한다.
    public sealed class BrowserReportExportService : IReportExportService
    {
        #region Fields
        private readonly Action<string> _execute;
        private CancellationTokenSource _pending;
        private Task _pendingTask;
        private readonly SynchronousDisposal _disposal = new SynchronousDisposal();
        private Task _close;
        #endregion

        #region Constructors
        public BrowserReportExportService(Action<string> execute)
        {
            _execute = execute ?? throw new ArgumentNullException(nameof(execute));
        }
        #endregion

        #region Methods
        public Task ExportAsync(AnalysisState state)
        {
            if (_disposal.IsStarted)
            {
                return Task.CompletedTask;
            }

            if (_pending != null)
            {
                return _pendingTask;
            }

            var request = _pending = new CancellationTokenSource();
            return ResourceCleanup.RunOnceAsync(ref _pendingTask, () => ExportCoreAsync(state, request));
        }

        private async Task ExportCoreAsync(AnalysisState state, CancellationTokenSource request)
        {
            var token = request.Token;
            string key = $"mms_{Guid.NewGuid():N}";
            Exception failure = null;
            try
            {
                // 비동기 출력 도중 선택/제외가 바뀌어도 동일 시점의 상태를 내보낸다.
                byte[] flags = state.CaptureExportFlags();
                var rows = state.DetailRows;
                var chunk = new StringBuilder(32768);
                chunk.Append("ID,Lot,JobID,Die,Seq,CD,Selected,Excluded\r\n");
                _execute($"window.{key}=[];");
                token.ThrowIfCancellationRequested();
                for (int i = 0; i < rows.Length; i++)
                {
                    var row = rows[i];
                    chunk.Append(row.Id).Append(',').Append(row.Lot + 1).Append(',')
                        .Append(row.JobID).Append(',').Append(row.Die).Append(',').Append(row.Seq).Append(',')
                        .Append(row.CD.ToString("F3", CultureInfo.InvariantCulture)).Append(',')
                        .Append(flags[i] & 1).Append(',').Append((flags[i] >> 1) & 1).Append("\r\n");
                    if ((i & 511) != 511 && i != rows.Length - 1)
                    {
                        continue;
                    }

                    token.ThrowIfCancellationRequested();
                    string part = JsonSerializer.Serialize(chunk.ToString());
                    _execute($"window.{key}.push({part});");
                    chunk.Clear();
                    await Task.Delay(1, token);
                }

                token.ThrowIfCancellationRequested();
                if (chunk.Length != 0)
                {
                    token.ThrowIfCancellationRequested();
                    string part = JsonSerializer.Serialize(chunk.ToString());
                    _execute($"window.{key}.push({part});");
                }

                token.ThrowIfCancellationRequested();
                // 다운로드 시작에 실패해도 이미 생성한 Blob URL의 소유권을 반환한다.
                // 정상 다운로드에서는 브라우저에 넘길 시간을 확보한다.
                _execute($"(() => {{const u=URL.createObjectURL(new Blob(window.{key},{{type:'text/csv;charset=utf-8'}}));" +
                    "try{const a=document.createElement('a');a.href=u;a.download='MMS_Measurements.csv';a.click();" +
                    "setTimeout(()=>URL.revokeObjectURL(u),1000);}catch(error){" +
                    "try{URL.revokeObjectURL(u);}catch(cleanup){throw new AggregateError([error,cleanup],'CSV download and URL cleanup failed');}" +
                    "throw error;}})()");
            }
            catch (OperationCanceledException error) when (token.IsCancellationRequested && error.CancellationToken == token)
            {
                // 탭 제거에 따른 정상 취소이다.
            }
            catch (Exception error)
            {
                failure = error;
            }
            finally
            {
                try
                {
                    _execute($"delete window.{key};");
                }
                catch (Exception error)
                {
                    failure = failure == null ? error : new AggregateException(failure, error);
                }
                finally
                {
                    _pending = null;
                    if (!_disposal.IsStarted)
                    {
                        _pendingTask = null;
                    }
                    request.Dispose();
                }
            }
            if (failure != null)
            {
                // async Task은 단독 OCE를 Canceled로 바꾼다. 소유 토큰이 아닌
                // 예외는 실제 작업 실패이므로 fault 상태와 원래 예외를 보존한다.
                if (failure is OperationCanceledException)
                {
                    throw new AggregateException(failure);
                }
                ExceptionDispatchInfo.Capture(failure).Throw();
            }
        }

        public Task CloseAsync()
        {
            var task = _pendingTask;
            return ResourceCleanup.RunOnceAsync(ref _close, () => ResourceCleanup.RunAllAsync(
                () => _disposal.RunAsync(DisposeCore),
                () => task ?? Task.CompletedTask));
        }

        public void Dispose() => _disposal.Run(DisposeCore);

        private void DisposeCore() => _pending?.Cancel();
        #endregion
    }
}
