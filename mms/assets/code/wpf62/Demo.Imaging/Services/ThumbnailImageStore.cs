using System;
using System.Collections.Concurrent;
using System.IO;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Media.Imaging;

namespace IndependentDemo.Imaging
{
    public sealed class ThumbnailImageStore
    {
        #region Fields
        private readonly HttpClient _http;
        private readonly ConcurrentDictionary<int, Lazy<BitmapSource>> _images = new ConcurrentDictionary<int,
            Lazy<BitmapSource>>();
        private readonly SemaphoreSlim _parallel = new SemaphoreSlim(4, 4);
        private readonly CancellationTokenSource _stop = new CancellationTokenSource();
        private readonly object _gate = new object();
        private readonly TaskCompletionSource<bool> _drained = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        private bool _closing;
        private int _readers;
        private long _requests;
        private long _bytes;
        private long _hits;
        private Task _closeTask;
        #endregion

        #region Properties
        public long Requests => Interlocked.Read(ref _requests);

        public long Bytes => Interlocked.Read(ref _bytes);

        public long Hits => Interlocked.Read(ref _hits);

        public int Count => _images.Count;
        #endregion

        #region Constructors
        public ThumbnailImageStore(HttpClient http)
        {
            _http = http ?? throw new ArgumentNullException(nameof(http));
        }
        #endregion

        #region Methods
        public BitmapSource Get(int id)
        {
            lock (_gate)
            {
                if (_closing)
                {
                    return null;
                }
                ++_readers;
            }
            try
            {
                // Lazy로 진행 중인 요청과 불변 비트맵 결과를 공유한다. 이미지 누락 결과도 캐시한다.
                // Dictionary 삽입 과정에서 팩터리가 중복 호출되어도 실제 등록된 Lazy.Value만 요청한다.
                if (_images.TryGetValue(id, out var cached))
                {
                    Interlocked.Increment(ref _hits);
                    return cached.Value;
                }

                var pending = new Lazy<BitmapSource>(() => Load(id),
                    LazyThreadSafetyMode.ExecutionAndPublication);
                var actual = _images.GetOrAdd(id, pending);
                if (!ReferenceEquals(pending, actual))
                {
                    Interlocked.Increment(ref _hits);
                }
                return actual.Value;
            }
            finally
            {
                lock (_gate)
                {
                    if (--_readers == 0 && _closing)
                    {
                        _drained.TrySetResult(true);
                    }
                }
            }
        }

        private BitmapSource Load(int id)
        {
            var token = _stop.Token;
            try
            {
                _parallel.Wait(token);
                try
                {
                    Interlocked.Increment(ref _requests);
                    using (var response = _http.GetAsync($"image?id={id}&size=100",
                        HttpCompletionOption.ResponseContentRead, token).GetAwaiter().GetResult())
                    {
                        if (!response.IsSuccessStatusCode)
                        {
                            return null;
                        }
                        var bytes = response.Content.ReadAsByteArrayAsync().GetAwaiter().GetResult();
                        Interlocked.Add(ref _bytes, bytes.Length);
                        token.ThrowIfCancellationRequested();
                        using (var stream = new MemoryStream(bytes, false))
                        {
                            // 스트림은 이 범위에서 해제하고 Freeze한 BitmapSource를 바인딩 스레드 간 공유한다.
                            var bitmap = new BitmapImage();
                            bitmap.BeginInit();
                            bitmap.CacheOption = BitmapCacheOption.OnLoad;
                            bitmap.DecodePixelWidth = 100;
                            bitmap.StreamSource = stream;
                            bitmap.EndInit();
                            bitmap.Freeze();
                            return bitmap;
                        }
                    }
                }
                finally
                {
                    _parallel.Release();
                }
            }
            catch (OperationCanceledException)
            {
                return null;
            }
            catch (HttpRequestException)
            {
                return null;
            }
            catch (IOException)
            {
                return null;
            }
            catch (NotSupportedException)
            {
                return null;
            }
        }

        public Task CloseAsync()
        {
            lock (_gate)
            {
                if (_closeTask != null)
                {
                    return _closeTask;
                }
                _closing = true;
                if (_readers == 0)
                {
                    _drained.TrySetResult(true);
                }
                return _closeTask = FinishAsync();
            }
        }

        private async Task FinishAsync()
        {
            _stop.Cancel();
            await _drained.Task.ConfigureAwait(false);
            _images.Clear();
            _parallel.Dispose();
            _stop.Dispose();
        }
        #endregion
    }
}
