using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace MmsWebLab
{
    // 화면 부착 여부와 계산 수명을 분리한다. 미완료 비가시 항목은 즉시 취소하며 완료된 맵만 LRU로 보존한다.
    internal sealed class PreviewMapCache : IDisposable
    {
        #region Fields
        private readonly Dictionary<string, Entry> _entries = new Dictionary<string, Entry>();
        private readonly LinkedList<string> _recency = new LinkedList<string>();
        private readonly SemaphoreSlim _computeGate = new SemaphoreSlim(1, 1);
        private readonly int _capacity;
        private readonly long _idleByteBudget;
        private int _pendingCount;
        private bool _disposed;
        private bool _gateDisposed;
        private TaskCompletionSource<bool> _drained;
        #endregion

        private sealed class Entry
        {
            public WaferMapViewModel Map;
            public LinkedListNode<string> Node;
            public CancellationTokenSource Pending;
            public int Readers;
            public bool Failed;
        }

        #region Properties
        public int Count => _entries.Count;

        public int Created
        {
            get;
            private set;
        }

        public IEnumerable<WaferMapViewModel> Maps => _entries.Values.Select(entry => entry.Map);

        public IEnumerable<WaferMapViewModel> VisibleMaps =>
            _entries.Values.Where(entry => entry.Readers > 0).Select(entry => entry.Map);

        public int VisibleCount => _entries.Values.Count(entry => entry.Readers > 0);

        public int VisibleReady => _entries.Values.Count(entry => entry.Readers > 0 && entry.Pending == null && !entry.Failed);

        public int VisiblePending => _entries.Values.Count(entry => entry.Readers > 0 && entry.Pending != null);

        public int VisibleFailed => _entries.Values.Count(entry => entry.Readers > 0 && entry.Failed);

        public long IdleBytes => _entries.Values.Where(entry => entry.Readers == 0).Sum(entry => entry.Map.PreviewCacheBytes);

        public long VisibleBytes => VisibleMaps.Sum(map => map.PreviewCacheBytes);

        public long IdleByteBudget => _idleByteBudget;
        #endregion

        #region Constructors
        public PreviewMapCache(int capacity, long idleByteBudget = 384 * 1024)
        {
            if (capacity < 1)
            {
                throw new ArgumentOutOfRangeException(nameof(capacity));
            }
            if (idleByteBudget < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(idleByteBudget));
            }
            _capacity = capacity;
            _idleByteBudget = idleByteBudget;
        }
        #endregion

        #region Methods
        public WaferMapViewModel Acquire(
            string key,
            Func<WaferMapViewModel> factory,
            Func<WaferMapViewModel, CancellationToken, Task> build,
            Action changed)
        {
            if (_disposed)
            {
                throw new ObjectDisposedException(nameof(PreviewMapCache));
            }

            if (_entries.TryGetValue(key, out var existing))
            {
                _recency.Remove(existing.Node);
                _recency.AddFirst(existing.Node);
                existing.Readers++;
                return existing.Map;
            }

            var entry = new Entry
            {
                Map = factory(),
                Node = _recency.AddFirst(key),
                Readers = 1,
                Pending = new CancellationTokenSource()
            };
            _entries.Add(key, entry);
            Created++;
            _pendingCount++;
            _ = BuildAsync(entry, build, changed);
            Trim();
            return entry.Map;
        }

        private async Task BuildAsync(
            Entry entry,
            Func<WaferMapViewModel, CancellationToken, Task> build,
            Action changed)
        {
            var request = entry.Pending;
            bool entered = false;
            try
            {
                // 컨테이너 Prepare/Measure 호출 스택을 벗어난 뒤 계산 작업을 시작한다.
                await Task.Delay(1, request.Token);
                await _computeGate.WaitAsync(request.Token);
                entered = true;
                await build(entry.Map, request.Token);
            }
            catch (OperationCanceledException) when (request.IsCancellationRequested)
            {
                // 스크롤, 검색 교체 또는 화면 종료로 인해 요청이 취소된 경우다.
            }
            catch (Exception error)
            {
                // 비동기 작업의 단일 오류 경계. 잘못된 결과를 캐시하지 않는다.
                Console.Error.WriteLine(error);
                entry.Failed = true;
                entry.Map.MarkPreviewFailed();
            }
            finally
            {
                if (entered)
                {
                    _computeGate.Release();
                }

                bool cancelled = request.IsCancellationRequested;
                entry.Pending = null;
                request.Dispose();
                _pendingCount--;
                try
                {
                    if (!_disposed && !cancelled)
                    {
                        Trim();
                        changed();
                    }
                }
                catch (Exception error)
                {
                    // 상태 통지의 실패가 계산 게이트의 해제를 막지 않도록 한다.
                    Console.Error.WriteLine(error);
                }
                finally
                {
                    CompleteDrain();
                }
            }
        }

        public void Release(string key)
        {
            if (_disposed || !_entries.TryGetValue(key, out var entry) || entry.Readers == 0)
            {
                return;
            }

            entry.Readers--;
            if (entry.Readers == 0 && (entry.Pending != null || entry.Failed))
            {
                Remove(entry);
            }
            Trim();
        }

        private void Remove(Entry entry)
        {
            _entries.Remove(entry.Node.Value);
            _recency.Remove(entry.Node);
            ReleaseEntry(entry);
        }

        private static void ReleaseEntry(Entry entry)
        {
            try
            {
                entry.Pending?.Cancel();
            }
            finally
            {
                entry.Map.Dispose();
            }
        }

        private void Trim()
        {
            // 용량은 활성 reader를 제외하고 강제한다. 화면이 넓어 활성 항목이
            // 목표 개수를 초과해도 살아 있는 View의 자원을 해제하지 않는다.
            long idleBytes = IdleBytes;
            var node = _recency.Last;
            while ((_entries.Count > _capacity || idleBytes > _idleByteBudget) && node != null)
            {
                var previous = node.Previous;
                var entry = _entries[node.Value];
                if (entry.Readers == 0)
                {
                    idleBytes -= entry.Map.PreviewCacheBytes;
                    Remove(entry);
                }
                node = previous;
            }
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            var entries = _entries.Values.ToArray();
            _entries.Clear();
            _recency.Clear();
            List<Exception> failures = null;
            try
            {
                foreach (var entry in entries)
                {
                    try
                    {
                        ReleaseEntry(entry);
                    }
                    catch (Exception error)
                    {
                        (failures ??= new List<Exception>()).Add(error);
                    }
                }
            }
            finally
            {
                CompleteDrain();
            }

            if (failures != null)
            {
                throw new AggregateException("Failed to release preview entries.", failures);
            }
        }

        public async Task CloseAsync()
        {
            _drained ??= new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            try
            {
                Dispose();
            }
            finally
            {
                CompleteDrain();
                await _drained.Task;
            }
        }

        private void CompleteDrain()
        {
            if (!_disposed || _pendingCount != 0)
            {
                return;
            }
            if (!_gateDisposed)
            {
                _gateDisposed = true;
                _computeGate.Dispose();
            }
            _drained?.TrySetResult(true);
        }
        #endregion
    }
}
