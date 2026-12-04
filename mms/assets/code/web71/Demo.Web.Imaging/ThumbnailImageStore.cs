using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;
using MmsWebLab;

namespace IndependentDemo.Imaging
{
    // 브라우저는 UI 스레드에서 동기 Wait를 사용하지 않는다. 소비자별 취소와 공유 요청의 수명을 분리한다.
    public sealed class ThumbnailImageStore
    {
        private sealed class Pending
        {
            public CancellationTokenSource Stop;
            public Task<BitmapSource> Task;
            public int Readers;
        }

#region Fields
        private readonly SemaphoreSlim _parallel = new SemaphoreSlim(4, 4);
        private readonly TabLifetime _lifetime = new TabLifetime(() =>
        {
        });
        private readonly ViewCache<(int Id, int Size, bool Http), BitmapSource> _cache = new ViewCache<(int, int, bool), BitmapSource>(48);
        private readonly ViewCache<(int Id, int Size, bool Http), BitmapSource> _originalCache = new ViewCache<(int, int, bool), BitmapSource>(8);
        private readonly Dictionary<(int, int, bool, bool), Pending> _pending = new Dictionary<(int, int, bool, bool), Pending>();
        private readonly HttpClient _http = new HttpClient();
        private readonly Action _changed;
        private bool _closed;
        private readonly string _imageRoot;
        private readonly bool _dynamicImageService;
#endregion
#region Properties
        private bool _httpMode;
        private int _size = 100;
        public int Size
        {
            get => _size;
            set
            {
                if (_size == value)
                {
                    return;
                }

                _size = value;
                ModeChanged?.Invoke();
            }
        }

        // 정상 시연에서는 인위적인 지연 없이 조회한다. 지연 시험은 사용자 선택으로만 실행한다.
        private int _delay;
        public int Delay
        {
            get => _delay;
            set
            {
                if (_delay == value)
                {
                    return;
                }

                _delay = value;
                ModeChanged?.Invoke();
            }
        }

        public int Realized { get; private set; }

        public void Realize()
        {
            Realized++;
            _changed();
        }

        public void Release()
        {
            Realized = Math.Max(0, Realized - 1);
            _changed();
        }

        public void Retry()
        {
            _cache.Clear();
            ModeChanged?.Invoke();
        }

        public int Failures { get; private set; }

        public bool HttpMode
        {
            get => _httpMode;
            set
            {
                if (_httpMode == value)
                {
                    return;
                }

                _httpMode = value;
                ModeChanged?.Invoke();
            }
        }

        public event Action ModeChanged;

        public int Requests { get; private set; }

        public int Canceled { get; private set; }

        public int Hits { get; private set; }

        public long Bytes { get; private set; }

        public int Active { get; private set; }

        public int PeakActive { get; private set; }

        public int Count => _cache.Count + _originalCache.Count;

        public BitmapSource Placeholder { get; }
#endregion
#region Constructors
        public ThumbnailImageStore(Action changed)
        {
            _changed = () =>
            {
                if (!_closed)
                {
                    changed();
                }
            };
            // 정적 호스팅은 미리 생성한 합성 JPEG, 로컬 서비스는 동적 크기 조절을 사용한다.
            _dynamicImageService = OpenSilver.Interop.ExecuteJavaScriptGetResult<string>("window.MmsDynamicImageService === true ? 'dynamic' : 'static'") == "dynamic";
            _imageRoot = OpenSilver.Interop.ExecuteJavaScriptGetResult<string>(_dynamicImageService ? "location.origin" : "new URL('../images/', document.baseURI).href");
            _lifetime.Own(_http);
            _lifetime.Own(_parallel);
            Placeholder = GetPlaceholder();
        }
#endregion
#region Methods
        // 공유 불변 대체 이미지는 브라우저 UI 실행 컨텍스트마다 한 번만 준비한다.
        private static BitmapSource _placeholder;

        private static BitmapSource GetPlaceholder()
        {
            if (_placeholder != null)
            {
                return _placeholder;
            }

            var bitmap = new WriteableBitmap(16, 16);
            var pixels = bitmap.Pixels;
            for (int i = 0; i < pixels.Length; i++)
            {
                pixels[i] = unchecked((int)(i % 17 == 0 || i % 15 == 0 ? 0xff888888u : 0xffdddddd));
            }

            bitmap.Invalidate();
            return _placeholder = bitmap;
        }

        public async Task<BitmapSource> GetAsync(Measurement row, int size, CancellationToken token, bool original = false)
        {
            token.ThrowIfCancellationRequested();
            if (_closed || row.NoImageInfo)
            {
                return Placeholder;
            }

            var key = (row.Id, size, HttpMode, original);
            var cache = original ? _originalCache : _cache;
            var cacheKey = (row.Id, size, HttpMode);
            if (cache.TryGet(cacheKey, out var image))
            {
                Hits++;
                _changed();
                return image;
            }

            if (!_pending.TryGetValue(key, out var pending))
            {
                pending = new Pending
                {
                    Stop = CancellationTokenSource.CreateLinkedTokenSource(_lifetime.Token)
                };
                _pending.Add(key, pending);
                pending.Task = _lifetime.Run<BitmapSource>(_ => LoadAsync(row, size, key.Item3, pending.Stop.Token));
            }
            else
            {
                Hits++;
            }

            pending.Readers++;
            try
            {
                image = await pending.Task.WaitAsync(token);
                if (!_closed && !pending.Stop.IsCancellationRequested)
                {
                    cache.GetOrAdd(cacheKey, image);
                }

                return image;
            }
            finally
            {
                if (--pending.Readers == 0)
                {
                    _pending.Remove(key);
                    if (!pending.Task.IsCompleted)
                    {
                        pending.Stop.Cancel();
                    }

                    // HTTP 요청이 취소될 때까지 semaphore 및 CTS를 보존한다.
                    await FinishAsync(pending);
                }

                _changed();
            }
        }

        private static async Task FinishAsync(Pending pending)
        {
            try
            {
                await pending.Task;
            }
            catch (OperationCanceledException)
            {
            }
            finally
            {
                pending.Stop.Dispose();
            }
        }

        private async Task<BitmapSource> LoadAsync(Measurement row, int size, bool http, CancellationToken token)
        {
            try
            {
                await _parallel.WaitAsync(token);
                try
                {
                    Active++;
                    PeakActive = Math.Max(PeakActive, Active);
                    Requests++;
                    _changed();
                    if (!http)
                    {
                        // 합성 시연에도 지연을 두어 재활용 도중 취소되는 경로가 실제로 실행된다.
                        int delay = Delay;
                        if (delay > 0)
                        {
                            await Task.Delay(delay, token);
                        }

                        token.ThrowIfCancellationRequested();
                        if (row.Id % 97 == 0)
                        {
                            Failures++;
                            return Placeholder;
                        }

                        return SyntheticImage.Create(row, size);
                    }

                    string uri;
                    if (_dynamicImageService)
                    {
                        uri = $"{_imageRoot}/image?id={row.Id}&size={size}&delay={Delay}";
                    }
                    else
                    {
                        // 정적 Pages에서도 실제 HTTP 다운로드·취소를 실행한다. 지연은 클라이언트 시험값이다.
                        int delay = Delay;
                        if (delay > 0)
                        {
                            await Task.Delay(delay, token);
                        }

                        token.ThrowIfCancellationRequested();
                        if (row.Id % 97 == 0)
                        {
                            Failures++;
                            return Placeholder;
                        }

                        uri = $"{_imageRoot}{row.Id % 32:D2}-{size}.jpg";
                    }

                    using (var response = await _http.GetAsync(uri, token))
                    {
                        if (!response.IsSuccessStatusCode)
                        {
                            Failures++;
                            return Placeholder;
                        }

                        byte[] bytes = await response.Content.ReadAsByteArrayAsync(token);
                        Bytes += bytes.Length;
                        token.ThrowIfCancellationRequested();
                        using (var stream = new MemoryStream(bytes, false))
                        {
                            var bitmap = new BitmapImage();
                            bitmap.SetSource(stream);
                            return bitmap;
                        }
                    }
                }
                finally
                {
                    Active--;
                    _parallel.Release();
                    _changed();
                }
            }
            catch (OperationCanceledException)
            {
                Canceled++;
                _changed();
                throw;
            }
            catch (HttpRequestException)
            {
                Failures++;
                return Placeholder;
            }
            catch (IOException)
            {
                Failures++;
                return Placeholder;
            }
        }

        public async Task CloseAsync()
        {
            if (_closed)
            {
                return;
            }

            _closed = true;
            try
            {
                await _lifetime.CloseAsync();
            }
            finally
            {
                _cache.Clear();
                _originalCache.Clear();
                ModeChanged = null;
            }
        }
#endregion
    }
}
