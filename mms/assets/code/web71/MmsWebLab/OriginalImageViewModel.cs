using System;
using System.Collections.Generic;
using System.Threading;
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
        private CancellationTokenSource _pending;
        private int _index;
        private bool _initialized;
#endregion
#region Properties
        private BitmapSource _image;
        public BitmapSource Image { get => _image; private set => SetPropertyChanged(ref _image, value); }

        public string Label => _rows.Count == 0 ? "원본 이미지 없음" : $"{_index + 1}/{_rows.Count} · {_rows[_index].Label}";
#endregion
#region Commands
        private ICommand _initializeCommand;
        public ICommand InitializeCommand => _initializeCommand ??= CreateAsyncCommand(InitializeAsync);

        private ICommand _previousCommand;
        public ICommand PreviousCommand => _previousCommand ??= CreateAsyncCommand(() => MoveAsync(-1));

        private ICommand _nextCommand;
        public ICommand NextCommand => _nextCommand ??= CreateAsyncCommand(() => MoveAsync(1));
#endregion
#region Constructors
        // 호출자가 준비한 창 전용 스냅샷의 소유권을 인수한다. 재복제하지 않는다.
        public OriginalImageViewModel(string parent, List<Measurement> rows, int start, ThumbnailImageStore store) : base(parent)
        {
            _rows = rows;
            _store = store;
            _index = Math.Max(0, _rows.FindIndex(row => row.Id == start));
        }
#endregion
#region Methods
        private Task InitializeAsync()
        {
            if (_initialized)
            {
                return Task.CompletedTask;
            }

            _initialized = true;
            return MoveAsync(0);
        }

        private async Task MoveAsync(int delta)
        {
            if (IsDisposed || _rows.Count == 0)
            {
                return;
            }

            _pending?.Cancel();
            var request = new CancellationTokenSource();
            _pending = request;
            var token = request.Token;
            _index = (_index + delta + _rows.Count) % _rows.Count;
            OnPropertyChanged(nameof(Label));
            Image = null;
            try
            {
                BitmapSource image = _store.Placeholder;
                int direction = delta < 0 ? -1 : 1;
                while (_rows.Count > 0)
                {
                    var row = _rows[_index];
                    image = await _store.GetAsync(row, 600, token, true);
                    token.ThrowIfCancellationRequested();
                    if (IsDisposed || !ReferenceEquals(_pending, request))
                    {
                        return;
                    }

                    if (!ReferenceEquals(image, _store.Placeholder))
                    {
                        break;
                    }

                    // 실패한 항목만 창의 목록에서 제거한다. 반대 방향에서도 인접 인덱스를 보존한다.
                    _rows.RemoveAt(_index);
                    _index = _rows.Count == 0 ? 0 : (_index + (direction < 0 ? -1 : 0) + _rows.Count) % _rows.Count;
                }

                if (!IsDisposed && ReferenceEquals(_pending, request))
                {
                    Image = image;
                    OnPropertyChanged(nameof(Label));
                }
            }
            catch (OperationCanceledException)when (token.IsCancellationRequested)
            {
            // 새 이미지 요청 또는 창 닫기에 따른 정상적인 취소이다.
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
            _pending?.Cancel();
            _pending = null;
            Image = null;
            _rows.Clear();
        }
#endregion
    }
}
