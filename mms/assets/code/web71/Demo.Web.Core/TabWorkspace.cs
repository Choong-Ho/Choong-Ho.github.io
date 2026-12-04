using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using System.Threading.Tasks;
using System.Threading;

namespace IndependentDemo.Core
{
    public sealed class TabWorkspace<T>
        where T : class, ITabSession
    {
        private readonly Dictionary<string, TabEntry<T>> _index = new Dictionary<string, TabEntry<T>>(StringComparer.Ordinal);
        private readonly ObservableCollection<TabEntry<T>> _items = new ObservableCollection<TabEntry<T>>();
        private readonly Dictionary<string, T> _closing = new Dictionary<string, T>(StringComparer.Ordinal);
        private readonly List<Task> _pending = new List<Task>();
        private readonly Action _verifyAccess;
        private readonly int _maxOpen;
        private bool _mutating, _shutdown, _batch;

        public TabWorkspace(Action verifyAccess, int maxOpen = 12)
        {
            _verifyAccess = verifyAccess ?? throw new ArgumentNullException(nameof(verifyAccess));
            if (maxOpen < 1)
            {
                throw new ArgumentOutOfRangeException(nameof(maxOpen));
            }

            _maxOpen = maxOpen;
            Items = new ReadOnlyObservableCollection<TabEntry<T>>(_items);
        }

        public ReadOnlyObservableCollection<TabEntry<T>> Items { get; }

        public TabEntry<T> Selected { get; private set; }

        public bool IsChanging => _mutating || _batch || _shutdown;

        // View 호스트는 세션 종료 전에 화면 콘텐츠를 동기적으로 분리한다.
        public event Action<TabEntry<T>> Releasing;

        public event Action SelectionChanged;

        // 단순 추가는 선택이나 분석 데이터 생성을 유발하지 않는다.
        public TabEntry<T> AddDeferred(string key, string title, bool isPinned, Func<T> factory)
        {
            Check();

            if (string.IsNullOrWhiteSpace(key))
            {
                throw new ArgumentException("A stable key is required.", nameof(key));
            }

            if (_closing.ContainsKey(key))
            {
                throw new InvalidOperationException("This tab is still closing.");
            }

            if (_index.TryGetValue(key, out var existing))
            {
                return existing;
            }

            if (_items.Count + _closing.Count >= _maxOpen)
            {
                throw new InvalidOperationException("Workspace capacity reached. Close a report first.");
            }

            _mutating = true;
            try
            {
                var entry = new TabEntry<T>(key, title, isPinned, factory);
                _index.Add(key, entry);
                _items.Add(entry);
                return entry;
            }
            finally
            {
                _mutating = false;
            }
        }

        public TabEntry<T> Open(string key, Func<T> factory)
        {
            Check();
            if (string.IsNullOrWhiteSpace(key))
            {
                throw new ArgumentException("A stable key is required.", nameof(key));
            }

            if (_closing.ContainsKey(key))
            {
                throw new InvalidOperationException("This tab is still closing.");
            }

            if (_index.TryGetValue(key, out var existing))
            {
                Select(key);
                return existing;
            }

            if (_items.Count + _closing.Count >= _maxOpen)
            {
                throw new InvalidOperationException("Workspace capacity reached. Close a report first.");
            }

            if (factory == null)
            {
                throw new ArgumentNullException(nameof(factory));
            }

            _mutating = true;
            try
            {
                var session = factory() ?? throw new InvalidOperationException("Session factory returned null.");
                if (_items.Any(x => ReferenceEquals(x.Session, session)) || _closing.Values.Any(x => ReferenceEquals(x, session)))
                {
                    throw new InvalidOperationException("A session can have only one owner.");
                }

                var entry = new TabEntry<T>(key, session);
                _index.Add(key, entry);
                _items.Add(entry);
                SetSelected(entry);
                return entry;
            }
            finally
            {
                _mutating = false;
            }
        }

        public void Select(string key)
        {
            Check();
            if (!_index.TryGetValue(key, out var entry))
            {
                throw new KeyNotFoundException(key);
            }

            _mutating = true;
            try
            {
                if (!entry.IsRealized)
                {
                    var session = entry.CreateSession() ?? throw new InvalidOperationException("Session factory returned null.");
                    if (_items.Any(x => ReferenceEquals(x.Session, session)) || _closing.Values.Any(x => ReferenceEquals(x, session)))
                    {
                        throw new InvalidOperationException("A session can have only one owner.");
                    }

                    entry.AttachSession(session);
                }

                SetSelected(entry);
            }
            finally
            {
                _mutating = false;
            }
        }

        private void SetSelected(TabEntry<T> entry)
        {
            if (ReferenceEquals(Selected, entry))
            {
                return;
            }

            Selected = entry;
            if (!_batch)
            {
                SelectionChanged?.Invoke();
            }
        }

        public Task CloseAsync(string key)
        {
            Check();
            if (!_index.TryGetValue(key, out var entry) || entry.IsPinned)
            {
                return Task.CompletedTask;
            }

            return Remove(entry);
        }

        public void Move(string key, int targetIndex)
        {
            Check();
            if (!_index.TryGetValue(key, out var entry))
            {
                throw new KeyNotFoundException(key);
            }

            if (targetIndex < 0 || targetIndex >= _items.Count)
            {
                throw new ArgumentOutOfRangeException(nameof(targetIndex));
            }

            _mutating = true;
            try
            {
                _items.Move(_items.IndexOf(entry), targetIndex);
            }
            finally
            {
                _mutating = false;
            }
        }

        public async Task CloseOthersAsync(string key)
        {
            Check();
            if (!_index.ContainsKey(key))
            {
                throw new KeyNotFoundException(key);
            }

            await RemoveBatchAsync(_items.Where(x => !x.IsPinned && x.Key != key).ToArray());
        }

        public async Task CloseAllAsync()
        {
            Check();
            await RemoveBatchAsync(_items.Where(x => !x.IsPinned).ToArray());
        }

        public async Task ShutdownAsync()
        {
            _verifyAccess();
            if (_mutating)
            {
                throw new InvalidOperationException("Reentrant workspace change.");
            }

            _shutdown = true;
            var pending = _pending.ToArray();
            await Task.WhenAll(pending.Concat(new[] { RemoveBatchAsync(_items.ToArray()) }));
        }

        private async Task RemoveBatchAsync(TabEntry<T>[] entries)
        {
            var previous = Selected;
            var jobs = new List<Task>();
            _batch = true;
            try
            {
                foreach (var entry in entries)
                {
                    jobs.Add(Remove(entry));
                }
            }
            finally
            {
                _batch = false;
            }

            if (!ReferenceEquals(previous, Selected))
            {
                _mutating = true;
                try
                {
                    SelectionChanged?.Invoke();
                }
                catch (Exception ex)
                {
                    jobs.Add(Task.FromException(ex));
                }
                finally
                {
                    _mutating = false;
                }
            }

            await Task.WhenAll(jobs);
        }

        private Task Remove(TabEntry<T> entry)
        {
            _mutating = true;
            List<Exception> errors = null;
            try
            {
                int position = _items.IndexOf(entry);
                _closing.Add(entry.Key, entry.Session);
                entry.ReleaseFactory();
                _index.Remove(entry.Key);
                // 컬렉션 제거 및 모델 종료 전에 View를 분리한다.
                try
                {
                    Releasing?.Invoke(entry);
                }
                catch (Exception ex)
                {
                    (errors ?? (errors = new List<Exception>())).Add(ex);
                }

                bool wasSelected = ReferenceEquals(Selected, entry);
                try
                {
                    _items.Remove(entry);
                }
                catch (Exception ex)
                {
                    (errors ?? (errors = new List<Exception>())).Add(ex);
                }

                if (wasSelected)
                {
                    try
                    {
                        // 닫기 때문에 아직 열지 않은 분석을 실행하지 않는다.
                        TabEntry<T> next = null;
                        for (int distance = 0; distance < _items.Count; distance++)
                        {
                            int right = position + distance;
                            int left = position - distance - 1;
                            if (right < _items.Count && _items[right].IsRealized)
                            {
                                next = _items[right];
                                break;
                            }

                            if (left >= 0 && _items[left].IsRealized)
                            {
                                next = _items[left];
                                break;
                            }
                        }

                        SetSelected(next);
                    }
                    catch (Exception ex)
                    {
                        (errors ?? (errors = new List<Exception>())).Add(ex);
                    }
                }
            }
            finally
            {
                _mutating = false;
            }

            var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            _pending.Add(completion.Task);
            _ = CompleteCloseAsync(entry, errors, completion);
            return completion.Task;
        }

        // 비동기 종료 작업의 완료 상태를 전달하고 종료 중인 키를 정리한다.
        private async Task CompleteCloseAsync(TabEntry<T> entry, List<Exception> errors, TaskCompletionSource<bool> completion)
        {
            try
            {
                if (entry.IsRealized)
                {
                    await entry.Session.CloseAsync();
                }
            }
            catch (Exception ex)
            {
                (errors ?? (errors = new List<Exception>())).Add(ex);
            }
            finally
            {
                _closing.Remove(entry.Key);
                _pending.Remove(completion.Task);
                if (errors == null)
                {
                    completion.TrySetResult(true);
                }
                else
                {
                    completion.TrySetException(errors);
                }
            }
        }

        private void Check()
        {
            _verifyAccess();
            if (_shutdown)
            {
                throw new ObjectDisposedException(nameof(TabWorkspace<T>));
            }

            if (_mutating)
            {
                throw new InvalidOperationException("Reentrant workspace change.");
            }
        }
    }
}
