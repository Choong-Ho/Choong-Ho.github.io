using System;
using System.Collections.Generic;
using System.Threading;
using System.Reactive.Disposables;
using System.Threading.Tasks;
using System.Windows.Input;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;
using IndependentDemo.Foundation;
using IndependentDemo.Imaging;

namespace MmsWebLab
{
    public sealed class OriginalImageViewModel : BaseItemViewModel
    {
        #region Fields
        private readonly List<Measurement> _rows;
        private readonly ThumbnailImageStore _store;
        private readonly ViewCache<(int Id, bool Http), BitmapSource> _cache = new ViewCache<(int, bool), BitmapSource>(8, 12L * 1024 * 1024);
        private CancellationTokenSource _pending;
        private int _index;
        private bool _initialized;
        #endregion

        #region Properties
        private BitmapSource _image;
        public BitmapSource Image
        {
            get => _image;
            private set
            {
                if (ReferenceEquals(_image, value)) return;
                SetPropertyChanged(ref _image, value);
            }
        }

        private string _imageStatus = "원본 이미지 불러오는 중…";
        public string ImageStatus
        {
            get => _imageStatus;
            private set => SetPropertyChanged(ref _imageStatus, value);
        }

        internal Exception LastRequestError
        {
            get;
            private set;
        }

        public string Label => _rows.Count == 0 ? "원본 이미지 없음" : $"{_index + 1}/{_rows.Count} · {_rows[_index].Label}";
        #endregion

        #region Commands
        private ICommand _previousCommand;
        public ICommand PreviousCommand => _previousCommand ??= CreateCommand(() => RequestMove(-1));

        private ICommand _nextCommand;
        public ICommand NextCommand => _nextCommand ??= CreateCommand(() => RequestMove(1));

        private ICommand _navigateCommand;
        public ICommand NavigateCommand => _navigateCommand ??= CreateCommand<int>(RequestMove);
        #endregion

        #region Constructors
        // 호출자가 준비한 창 전용 스냅샷의 소유권을 인수한다. 재복제하지 않는다.
        public OriginalImageViewModel(string parent, List<Measurement> rows, int index, ThumbnailImageStore store) : base(parent)
        {
            _rows = rows;
            ReportLifetimeDiagnostics.Track("OriginalModel", this);
            _store = store;
            _index = index;
            _store.TransportChanged += OnTransportChanged;
            Subscriptions.Add(Disposable.Create(() => _store.TransportChanged -= OnTransportChanged));
        }
        #endregion

        #region Methods
        internal void Initialize()
        {
            if (_initialized || IsDisposed)
            {
                return;
            }

            _initialized = true;
            _ = MoveAsync(0);
        }

        private void OnTransportChanged()
        {
            if (_initialized && !IsDisposed)
            {
                _ = MoveAsync(0);
            }
        }

        private void RequestMove(int delta)
        {
            if (delta != 0 && !IsDisposed)
            {
                _ = MoveAsync(delta);
            }
        }

        private async Task MoveAsync(int delta)
        {
            if (IsDisposed || _rows.Count == 0)
            {
                return;
            }

            var previous = _pending;
            var request = new CancellationTokenSource();
            _pending = request;
            var token = request.Token;
            try
            {
                // Publish this request before cancellation and notification
                // callbacks can reenter, and always dispose it on failure.
                previous?.Cancel();
                if (IsDisposed || !ReferenceEquals(_pending, request) || _rows.Count == 0) return;
                token.ThrowIfCancellationRequested();
                LastRequestError = null;
                bool http = _store.HttpMode;
                _index = (_index + delta + _rows.Count) % _rows.Count;
                OnPropertyChanged(nameof(Label));
                if (IsDisposed || !ReferenceEquals(_pending, request)) return;
                BitmapSource image = null;
                var finalStatus = ImageFetchStatus.Missing;
                int direction = delta < 0 ? -1 : 1;
                while (_rows.Count > 0)
                {
                    var row = _rows[_index];
                    var key = (row.Id, http);
                    ImageFetchStatus status = ImageFetchStatus.Loaded;
                    long weight;
                    if (!_cache.TryGet(key, out image, out weight))
                    {
                        ImageStatus = "원본 이미지 불러오는 중…";
                        if (IsDisposed || !ReferenceEquals(_pending, request)) return;
                        Image = null;
                        if (IsDisposed || !ReferenceEquals(_pending, request)) return;
                        var result = await _store.GetOriginalAsync(row, token);
                        image = result.Image;
                        status = result.Status;
                        weight = result.EstimatedDecodedBytes;
                    }
                    token.ThrowIfCancellationRequested();
                    if (IsDisposed || !ReferenceEquals(_pending, request))
                    {
                        return;
                    }

                    finalStatus = status;
                    if (status == ImageFetchStatus.Loaded)
                    {
                        _cache.GetOrAdd(key, image, weight);
                        break;
                    }
                    if (status == ImageFetchStatus.Unavailable)
                    {
                        // 일시적 네트워크 실패는 창의 탐색 목록에서 제거하지 않는다.
                        break;
                    }

                    // 실제로 존재하지 않는 항목만 창의 목록에서 제거한다. 반대 방향에서도 인접 인덱스를 보존한다.
                    _rows.RemoveAt(_index);
                    _index = _rows.Count == 0 ? 0 : (_index + (direction < 0 ? -1 : 0) + _rows.Count) % _rows.Count;
                }

                if (!IsDisposed && ReferenceEquals(_pending, request))
                {
                    Image = finalStatus == ImageFetchStatus.Loaded ? image : null;
                    if (IsDisposed || !ReferenceEquals(_pending, request)) return;
                    ImageStatus = finalStatus switch
                    {
                        ImageFetchStatus.Loaded => string.Empty,
                        ImageFetchStatus.Unavailable => "이미지를 가져오지 못했습니다. 다른 이미지로 이동 후 다시 선택하면 재요청합니다.",
                        _ => "탐색할 수 있는 이미지가 없습니다."
                    };
                    if (!IsDisposed && ReferenceEquals(_pending, request))
                    {
                        OnPropertyChanged(nameof(Label));
                    }
                }
            }
            catch (OperationCanceledException error) when (token.IsCancellationRequested && error.CancellationToken == token)
            {
                // 새 이미지 요청 또는 창 닫기에 따른 정상적인 취소이다.
            }
            catch (Exception error)
            {
                // 비동기 요청의 단일 오류 경계에서 현재 요청만 실패 상태로 표시한다.
                Exception failure = error;
                if (!IsDisposed && ReferenceEquals(_pending, request))
                {
                    try
                    {
                        Image = null;
                        if (!IsDisposed && ReferenceEquals(_pending, request))
                        {
                            ImageStatus = "이미지 요청 오류. 다른 이미지로 이동 후 다시 선택하면 재요청합니다.";
                        }
                    }
                    catch (Exception recovery)
                    {
                        failure = new AggregateException(error, recovery);
                    }
                    if (!IsDisposed && ReferenceEquals(_pending, request))
                    {
                        LastRequestError = failure;
                    }
                }

                try
                {
                    Console.Error.WriteLine(failure);
                }
                catch (Exception diagnostic)
                {
                    if (!IsDisposed && ReferenceEquals(_pending, request))
                    {
                        LastRequestError = new AggregateException(failure, diagnostic);
                    }
                }
            }
            finally
            {
                if (ReferenceEquals(_pending, request))
                {
                    _pending = null;
                }

                request.Dispose();
            }
        }

        protected override void DisposeManagedObjects()
        {
            var pending = _pending;
            _pending = null;
            LastRequestError = null;
            ResourceCleanup.RunAll(
                () => pending?.Cancel(),
                () => Image = null,
                _cache.Clear,
                _rows.Clear);
        }
        #endregion
    }
}
