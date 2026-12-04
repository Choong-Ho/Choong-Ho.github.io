using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using System.Threading;
using System.Windows.Input;
using System.Windows.Media.Imaging;
using System.Windows;
using IndependentDemo.Core;
using IndependentDemo.Foundation;
using IndependentDemo.Imaging;

namespace IndependentDemo.Desktop
{
    // 창의 탐색 목록은 더블클릭한 그룹의 현재 모델로 고정한다.
    public sealed class OriginalImagePopupViewModel : BaseViewModel
    {
        #region Fields
        private readonly ReportSession _session;
        private readonly List<Measurement> _rows;
        private readonly CancellationTokenSource _stop = new CancellationTokenSource();
        private readonly ViewCache<int, BitmapSource> _cache =
            new ViewCache<int, BitmapSource>(8);

        private int _index;
        private bool _busy;
        private bool _closing;
        private bool _initialized;
        #endregion

        #region Properties
        private string _title;
        public string Title
        {
            get => _title;
            private set => SetPropertyChanged(ref _title, value);
        }

        private BitmapSource _source;
        public BitmapSource ImageSource
        {
            get => _source;
            private set => SetPropertyChanged(ref _source, value);
        }

        public int Count => _rows.Count;

        public int Position => Count == 0 ? 0 : _index + 1;
        #endregion

        #region Commands
        private ICommand _initializeCommand;
        public ICommand InitializeCommand
            => _initializeCommand ?? (_initializeCommand = CreateAsyncCommand(InitializeAsync, onError: OnNavigationFailed));

        private ICommand _copyImageCommand;
        public ICommand CopyImageCommand
            => _copyImageCommand ?? (_copyImageCommand = CreateCommand(CopyImage, onError: OnNavigationFailed));

        private ICommand _prevImageCommand;
        public ICommand PrevImageCommand
            => _prevImageCommand ?? (_prevImageCommand = CreateAsyncCommand(() => NavigateAsync(-1), onError: OnNavigationFailed));

        private ICommand _nextImageCommand;
        public ICommand NextImageCommand
            => _nextImageCommand ?? (_nextImageCommand = CreateAsyncCommand(() => NavigateAsync(1), onError: OnNavigationFailed));
        #endregion

        #region Constructors
        public OriginalImagePopupViewModel(ReportSession session, Measurement row)
        {
            _session = session;

            // 이미 JobID와 Seq로 정렬된 스냅샷에서 현재 그룹만 가져온다.
            // 창 내부 실패 항목 제거가 원본 목록에 영향을 주지 않도록 독립 목록을 한 번 생성한다.
            _rows = session.ThumbnailSnapshot
                .Where(item => item.JobID == row.JobID && !item.NoImageInfo)
                .Select(item => item.Data)
                .ToList();

            _index = _rows.FindIndex(item => item.Id == row.Id);
            Title = row.Label;
        }
        #endregion

        #region Methods
        internal void OnNavigationFailed(Exception error)
        {
            if (_closing)
            {
                return;
            }

            System.Diagnostics.Debug.WriteLine(error);
            Title = "원본 이미지 탐색 실패";
        }

        public Task InitializeAsync()
        {
            if (_initialized || _closing)
            {
                return Task.CompletedTask;
            }

            _initialized = true;
            return NavigateAsync(0);
        }

        private void CopyImage()
        {
            if (ImageSource != null && !ReferenceEquals(ImageSource, Placeholder.Image))
            {
                Clipboard.SetImage(ImageSource);
            }
        }

        private async Task NavigateAsync(int direction)
        {
            if (_closing || _busy || Count == 0 || _index < 0)
            {
                return;
            }

            _busy = true;
            var token = _stop.Token;
            int step = direction < 0 ? -1 : 1;
            int candidate = (_index + direction + Count) % Count;
            int attemptLimit = Count;

            try
            {
                // 실패한 파일만 이 창의 목록에서 제거한다. 원본 그룹은 변경하지 않는다.
                // 이전 이동은 제거된 위치의 앞, 다음 이동은 같은 위치의 후속 항목을 검사한다.
                for (int attempt = 0; attempt < attemptLimit && Count > 0; attempt++)
                {
                    token.ThrowIfCancellationRequested();
                    var row = _rows[candidate];
                    BitmapSource bitmap = await TryLoadImageAsync(row, token);

                    if (bitmap != null)
                    {
                        _index = candidate;
                        ImageSource = bitmap;
                        Title = $"{Position} / {Count} · {row.Label}";
                        OnPropertyChanged(nameof(Position));
                        OnPropertyChanged(nameof(Count));
                        return;
                    }

                    _rows.RemoveAt(candidate);
                    if (Count > 0)
                    {
                        candidate = (candidate + (step < 0 ? -1 : 0) + Count) % Count;
                    }
                }

                ImageSource = Placeholder.Image;
                Title = "조회 가능한 이미지 없음";
                OnPropertyChanged(nameof(Count));
                OnPropertyChanged(nameof(Position));
            }
            catch (OperationCanceledException) when (token.IsCancellationRequested)
            {
                // 창이 종료된 경우 지연 응답을 적용하지 않는다.
            }
            finally
            {
                _busy = false;
                if (_closing)
                {
                    _stop.Dispose();
                }
            }
        }

        private async Task<BitmapSource> TryLoadImageAsync(Measurement row, CancellationToken token)
        {
            try
            {
                if (_cache.TryGet(row.Id, out var bitmap))
                {
                    return bitmap;
                }

                bitmap = await _session.LoadImageAsync(row.Id, 600, token);
                token.ThrowIfCancellationRequested();

                return bitmap == null ? null : _cache.GetOrCreate(row.Id, () => bitmap);
            }
            catch (OperationCanceledException) when (!token.IsCancellationRequested)
            {
                // HTTP 시간 초과는 현재 이미지의 조회 실패로 처리한다.
                return null;
            }
            catch (System.Net.Http.HttpRequestException)
            {
                return null;
            }
            catch (System.IO.FileFormatException)
            {
                return null;
            }
            catch (NotSupportedException)
            {
                return null;
            }
        }

        protected override void DisposeManagedObjects()
        {
            _closing = true;
            _stop.Cancel();
            _cache.Clear();
            ImageSource = null;

            if (!_busy)
            {
                _stop.Dispose();
            }
        }
        #endregion
    }
}
