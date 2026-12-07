using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Http;
using System.Net;
using System.Runtime.ExceptionServices;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;
using IndependentDemo.Foundation;
using MmsWebLab;

namespace IndependentDemo.Imaging
{
    // 브라우저는 UI 스레드에서 동기 Wait를 사용하지 않는다. 소비자별 취소와 공유 요청의 수명을 분리한다.
    public sealed class ThumbnailImageStore
    {
        private sealed class Pending
        {
            public CancellationTokenSource Stop;
            public Task<ImageFetchResult> Task;
            public int Readers;
        }

        #region Fields
        private readonly SemaphoreSlim _parallel = new SemaphoreSlim(4, 4);
        private readonly TabLifetime _lifetime;
        private readonly int _ownerThread = Environment.CurrentManagedThreadId;
        private Task _closeTask;
        private readonly ViewCache<(int Id, int Size, bool Http), BitmapSource> _cache = new ViewCache<(int, int, bool), BitmapSource>(48, 12L * 1024 * 1024);
        private readonly Dictionary<(int, int, bool, bool), Pending> _pending = new Dictionary<(int, int, bool, bool), Pending>();
        private readonly HttpClient _http = new HttpClient();
        private Action _changed;
        private bool _closed;
        private bool _active = true;
        // UI 실행 컨텍스트에서 공유하는 불변 대체 이미지.
        private static BitmapSource _placeholder;
        private readonly string _imageRoot;
        private readonly bool _dynamicImageService;
        #endregion

        #region Properties
        private int _size = 100;
        public int Size
        {
            get => _size;
            set
            {
                VerifyAccess();
                if (_closed || _size == value)
                {
                    return;
                }

                _size = value;
                RefreshMode();
            }
        }

        // 정상 시연에서는 인위적인 지연 없이 조회한다. 지연 시험은 사용자 선택으로만 실행한다.
        private int _delay;
        public int Delay
        {
            get => _delay;
            set
            {
                VerifyAccess();
                if (_closed || _delay == value)
                {
                    return;
                }

                _delay = value;
                RefreshMode();
            }
        }

        public int Realized
        {
            get;
            private set;
        }

        public int Failures
        {
            get;
            private set;
        }

        private bool _httpMode;
        public bool HttpMode
        {
            get => _httpMode;
            set
            {
                VerifyAccess();
                if (_closed || _httpMode == value)
                {
                    return;
                }

                _httpMode = value;
                ResourceCleanup.RunAll(RefreshMode, () => ResourceCleanup.RunNotifications(TransportChanged));
            }
        }

        public int Requests
        {
            get;
            private set;
        }

        public int Canceled
        {
            get;
            private set;
        }

        public int Hits
        {
            get;
            private set;
        }

        public long Bytes
        {
            get;
            private set;
        }

        public int Active
        {
            get;
            private set;
        }

        public int PeakActive
        {
            get;
            private set;
        }

        public int Count => _cache.Count;

        public long EstimatedCacheBytes => _cache.Weight;

        public BitmapSource Placeholder
        {
            get;
        }
        #endregion

        #region Events
        public event Action ModeChanged;

        public event Action TransportChanged;
        #endregion

        #region Constructors
        public ThumbnailImageStore(Action changed)
        {
            _changed = changed ?? throw new ArgumentNullException(nameof(changed));
            _lifetime = new TabLifetime(VerifyAccess);
            // 정적 호스팅은 미리 생성한 합성 JPEG, 로컬 서비스는 동적 크기 조절을 사용한다.
            _dynamicImageService = OpenSilver.Interop.ExecuteJavaScriptGetResult<string>("window.MmsDynamicImageService === true ? 'dynamic' : 'static'") == "dynamic";
            _imageRoot = OpenSilver.Interop.ExecuteJavaScriptGetResult<string>(_dynamicImageService ? "location.origin" : "new URL('../images/', document.baseURI).href");
            _lifetime.Own(_http);
            _lifetime.Own(_parallel);
            Placeholder = GetPlaceholder();
        }
        #endregion

        #region Methods
        public void Realize()
        {
            Realized++;
            NotifyChanged();
        }

        public void Release()
        {
            Realized = Math.Max(0, Realized - 1);
            NotifyChanged();
        }

        public void Retry()
        {
            VerifyAccess();
            if (_closed) return;
            _cache.Clear();
            RefreshMode();
        }

        public void SetActive(bool active)
        {
            VerifyAccess();
            if (_closed || _active == active)
            {
                return;
            }
            _active = active;
            if (!active)
            {
                // 보이지 않는 썸네일의 디코딩 캐시와 진행 중 요청을 해제한다.
                // 비모달 원본 창의 독립 요청은 유지한다.
                _cache.Clear();
            }
            RefreshMode();
        }

        private void RefreshMode()
        {
            // 취소 콜백에서 사전의 항목이 변경될 수 있으므로 대상만 분리한 후 취소한다.
            List<((int, int, bool, bool) Key, Pending Request)> cancelled = null;
            foreach (var pair in _pending)
            {
                if (!pair.Key.Item4)
                {
                    (cancelled ??= new List<((int, int, bool, bool), Pending)>()).Add((pair.Key, pair.Value));
                }
            }
            if (cancelled != null)
            {
                foreach (var item in cancelled)
                {
                    _pending.Remove(item.Key);
                }
            }
            // A failing cancellation callback cannot prevent other requests
            // from being canceled or the view from receiving its mode change.
            var actions = new List<Action>();
            if (cancelled != null)
            {
                foreach (var item in cancelled)
                {
                    actions.Add(item.Request.Stop.Cancel);
                }
            }
            actions.Add(() => ResourceCleanup.RunNotifications(ModeChanged));
            actions.Add(NotifyChanged);
            ResourceCleanup.RunAll(actions.ToArray());
        }

        private void VerifyAccess()
        {
            if (Environment.CurrentManagedThreadId != _ownerThread)
            {
                throw new InvalidOperationException("Image store requires its owning UI thread.");
            }
        }

        private void NotifyChanged()
        {
            if (!_closed)
            {
                _changed?.Invoke();
            }
        }

        private static BitmapSource GetPlaceholder()
        {
            if (_placeholder != null)
            {
                return _placeholder;
            }

            var pixels = new int[16 * 16];
            for (int i = 0; i < pixels.Length; i++)
            {
                pixels[i] = unchecked((int)(i % 17 == 0 || i % 15 == 0 ? 0xff888888u : 0xffdddddd));
            }

            return _placeholder = RasterSurface.CreateImage(pixels, 16, 16);
        }

        public async Task<BitmapSource> GetAsync(Measurement row, int size, CancellationToken token)
        {
            var result = await GetResultAsync(row, size, token, false);
            return result.Image;
        }

        public Task<ImageFetchResult> GetOriginalAsync(Measurement row, CancellationToken token)
            => GetResultAsync(row, 600, token, true);

        private Task<ImageFetchResult> GetResultAsync(Measurement row, int size, CancellationToken token, bool original)
        {
            VerifyAccess();
            token.ThrowIfCancellationRequested();
            if (_closed || (!original && !_active))
            {
                return Task.FromResult(new ImageFetchResult(Placeholder, ImageFetchStatus.Unavailable));
            }
            if (row.NoImageInfo)
            {
                return Task.FromResult(new ImageFetchResult(Placeholder, ImageFetchStatus.Missing));
            }

            bool http = HttpMode;
            bool staticHttp = http && !_dynamicImageService;
            // 업무 ID의 합성 실패 조건은 물리 이미지 캐시 조회 전에 평가한다.
            if (staticHttp && row.Id % 97 == 0)
            {
                Failures++;
                NotifyChanged();
                return Task.FromResult(new ImageFetchResult(Placeholder, ImageFetchStatus.Missing));
            }
            int resourceId = staticHttp ? row.Id % 32 : row.Id;
            var key = (resourceId, size, http, original);
            var cacheKey = (resourceId, size, http);
            BitmapSource image;
            if (!original && _cache.TryGet(cacheKey, out image, out long weight))
            {
                Hits++;
                NotifyChanged();
                return Task.FromResult(new ImageFetchResult(image, ImageFetchStatus.Loaded, weight));
            }

            if (!_pending.TryGetValue(key, out var pending))
            {
                pending = new Pending
                {
                    Stop = CancellationTokenSource.CreateLinkedTokenSource(_lifetime.Token)
                };
                _pending.Add(key, pending);
                int delay = Delay;
                // Publish the already tracked load and its first consumer
                // without allocating a second start gate or delaying the load.
                Task<ImageFetchResult> first = null;
                var load = _lifetime.Run<ImageFetchResult>(
                    _ => LoadAsync(row, size, http, delay, pending.Stop.Token),
                    shared =>
                    {
                        pending.Task = shared;
                        first = _lifetime.Run<ImageFetchResult>(_ => ReadPendingAsync(key, pending, token));
                    });
                if (first != null)
                {
                    return first;
                }

                // Registration itself failed before the first consumer owned
                // the request. No load has been started in that case.
                _pending.Remove(key);
                pending.Stop.Dispose();
                return load;
            }
            else
            {
                Hits++;
            }

            // 공유 요청뿐 아니라 소비자의 finally까지 수명에 등록한다.
            // Report 닫기가 CTS 해제보다 먼저 완료되는 경로를 막는다.
            return _lifetime.Run<ImageFetchResult>(_ => ReadPendingAsync(key, pending, token));
        }

        private async Task<ImageFetchResult> ReadPendingAsync(
            (int Id, int Size, bool Http, bool Original) key,
            Pending pending,
            CancellationToken token)
        {
            pending.Readers++;
            ImageFetchResult result = default;
            Exception failure = null;
            try
            {
                result = await pending.Task.WaitAsync(token);
                token.ThrowIfCancellationRequested();
                pending.Stop.Token.ThrowIfCancellationRequested();
                if (!key.Original && _active && !_closed && result.Status == ImageFetchStatus.Loaded)
                {
                    _cache.GetOrAdd((key.Id, key.Size, key.Http), result.Image, result.EstimatedDecodedBytes);
                }
            }
            catch (Exception error)
            {
                failure = pending.Task.IsFaulted ? pending.Task.Exception : error;
            }

            if (--pending.Readers == 0)
            {
                if (_pending.TryGetValue(key, out var current) && ReferenceEquals(current, pending))
                {
                    _pending.Remove(key);
                }

                // Even if cancellation throws, wait for the shared load and
                // release its CTS. Keep the original read failure as well.
                try
                {
                    if (pending.Task.IsCompleted)
                    {
                        await FinishAsync(pending);
                    }
                    else
                    {
                        await ResourceCleanup.CompleteAfterAsync(
                            ResourceCleanup.Run(pending.Stop.Cancel),
                            () => FinishAsync(pending));
                    }
                }
                catch (Exception error)
                {
                    failure = CombineFailures(failure, error);
                }
            }

            try { NotifyChanged(); }
            catch (Exception error) { failure = CombineFailures(failure, error); }
            if (failure != null)
                ExceptionDispatchInfo.Capture(failure).Throw();
            return result;
        }

        private static Exception CombineFailures(Exception first, Exception second)
        {
            if (first == null) return second;
            // Keep independent faults without duplicating the same leaf seen
            // by both a consumer and its shared load.
            try
            {
                ResourceCleanup.RunAll(() => throw first, () => throw second);
            }
            catch (AggregateException error)
            {
                return error;
            }
            return first;
        }

        private static async Task FinishAsync(Pending pending)
        {
            try
            {
                await pending.Task;
            }
            catch (OperationCanceledException) when (pending.Task.IsCanceled)
            {
            }
            catch (Exception) when (pending.Task.IsFaulted)
            {
                throw pending.Task.Exception;
            }
            finally
            {
                pending.Stop.Dispose();
            }
        }

        private async Task<ImageFetchResult> LoadAsync(Measurement row, int size, bool http, int delay, CancellationToken token)
        {
            try
            {
                await _parallel.WaitAsync(token);
                try
                {
                    Active++;
                    PeakActive = Math.Max(PeakActive, Active);
                    Requests++;
                    NotifyChanged();
                    if (!http)
                    {
                        // 합성 시연에도 지연을 두어 재활용 도중 취소되는 경로가 실제로 실행된다.
                        if (delay > 0)
                        {
                            await Task.Delay(delay, token);
                        }

                        token.ThrowIfCancellationRequested();
                        if (row.Id % 97 == 0)
                        {
                            Failures++;
                            return new ImageFetchResult(Placeholder, ImageFetchStatus.Missing);
                        }

                        return new ImageFetchResult(await SyntheticImage.CreateAsync(row, size, token), ImageFetchStatus.Loaded, (long)size * size * 4);
                    }

                    string uri;
                    if (_dynamicImageService)
                    {
                        uri = $"{_imageRoot}/image?id={row.Id}&size={size}&delay={delay}";
                    }
                    else
                    {
                        // 정적 Pages에서도 실제 HTTP 다운로드·취소를 실행한다. 지연은 클라이언트 시험값이다.
                        if (delay > 0)
                        {
                            await Task.Delay(delay, token);
                        }

                        token.ThrowIfCancellationRequested();
                        if (row.Id % 97 == 0)
                        {
                            Failures++;
                            return new ImageFetchResult(Placeholder, ImageFetchStatus.Missing);
                        }

                        uri = $"{_imageRoot}{row.Id % 32:D2}-{size}.jpg";
                    }

                    using (var response = await _http.GetAsync(uri, HttpCompletionOption.ResponseHeadersRead, token))
                    {
                        if (!response.IsSuccessStatusCode)
                        {
                            Failures++;
                            var status = response.StatusCode == HttpStatusCode.NotFound || response.StatusCode == HttpStatusCode.Gone
                                ? ImageFetchStatus.Missing : ImageFetchStatus.Unavailable;
                            return new ImageFetchResult(Placeholder, status);
                        }

                        if (response.Content.Headers.ContentLength > ImagePayload.MaximumBytes)
                        {
                            Failures++;
                            return new ImageFetchResult(Placeholder, ImageFetchStatus.Unavailable);
                        }

                        using var body = await response.Content.ReadAsStreamAsync(token);
                        using var stream = await ImagePayload.ReadAsync(body, token);
                        token.ThrowIfCancellationRequested();
                        if (stream == null)
                        {
                            Failures++;
                            return new ImageFetchResult(Placeholder, ImageFetchStatus.Unavailable);
                        }

                        Bytes += stream.Length;
                        long decodedBytes = ImagePayload.EstimateDecodedBytes(stream);
                        var bitmap = new BitmapImage();
                        bitmap.SetSource(stream);
                        return new ImageFetchResult(bitmap, ImageFetchStatus.Loaded, decodedBytes);
                    }
                }
                finally
                {
                    Active--;
                    _parallel.Release();
                    NotifyChanged();
                }
            }
            catch (OperationCanceledException) when (token.IsCancellationRequested)
            {
                Canceled++;
                NotifyChanged();
                throw;
            }
            catch (OperationCanceledException)
            {
                // Transport timeout without caller cancellation remains retryable.
                Failures++;
                return new ImageFetchResult(Placeholder, ImageFetchStatus.Unavailable);
            }
            catch (HttpRequestException)
            {
                Failures++;
                return new ImageFetchResult(Placeholder, ImageFetchStatus.Unavailable);
            }
            catch (IOException)
            {
                Failures++;
                return new ImageFetchResult(Placeholder, ImageFetchStatus.Unavailable);
            }
        }

        public Task CloseAsync()
        {
            VerifyAccess();
            if (_closeTask != null)
            {
                return _closeTask;
            }

            _closed = true;
            ModeChanged = null;
            TransportChanged = null;
            _changed = null;
            return ResourceCleanup.RunOnceAsync(ref _closeTask, CloseCoreAsync);
        }

        private async Task CloseCoreAsync()
        {
            try
            {
                await _lifetime.CloseAsync();
            }
            finally
            {
                _pending.Clear();
                _cache.Clear();
            }
        }
        #endregion
    }
}
