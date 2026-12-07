using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Collections.Specialized;
using System.ComponentModel;
using System.Linq;
using System.Threading.Tasks;

namespace IndependentDemo.Core
{
    public sealed class TabWorkspace<T>
        where T : class, ITabSession
    {
        #region Fields
        private readonly Dictionary<string, TabEntry<T>> _index = new Dictionary<string, TabEntry<T>>(StringComparer.Ordinal);
        private readonly ObservableCollection<TabEntry<T>> _items = new ObservableCollection<TabEntry<T>>();
        private readonly Dictionary<string, T> _closing = new Dictionary<string, T>(StringComparer.Ordinal);
        private readonly List<Task> _pending = new List<Task>();
        private readonly Action _verifyAccess;
        private readonly int _maxOpen;
        private bool _mutating, _shutdown, _batch;
        private bool _selectionDirty;
        private Task _shutdownTask;
        private readonly WorkspaceItems _notifications;

        #endregion

        #region Constructors
        public TabWorkspace(Action verifyAccess, int maxOpen = 12)
        {
            _verifyAccess = verifyAccess ?? throw new ArgumentNullException(nameof(verifyAccess));
            if (maxOpen < 1)
            {
                throw new ArgumentOutOfRangeException(nameof(maxOpen));
            }

            _maxOpen = maxOpen;
            _notifications = new WorkspaceItems(_items);
            Items = _notifications;
        }

        #endregion

        #region Properties
        public ReadOnlyObservableCollection<TabEntry<T>> Items
        {
            get;
        }

        public TabEntry<T> Selected
        {
            get;
            private set;
        }

        public bool IsChanging => _mutating || _batch || _shutdown;

        public long HeadersAdded
        {
            get;
            private set;
        }

        public long SessionsCreated
        {
            get;
            private set;
        }

        public long SelectionsReused
        {
            get;
            private set;
        }

        public long HeadersRemoved
        {
            get;
            private set;
        }

        public long SessionsClosed
        {
            get;
            private set;
        }

        public int ClosingCount => _closing.Count;

        #endregion

        #region Events
        // View 호스트는 세션 종료 전에 화면 콘텐츠를 동기적으로 분리한다.
        public event Action<TabEntry<T>> Releasing;

        public event Action SelectionChanged;
        #endregion

        #region Methods
        // 사용자 입력의 정상적인 거절은 예외가 아닌 결과로 표현한다.
        // 실제 Add/Open은 소유권 불변식에 대한 방어 검증을 계속 수행한다.
        public bool TryCheckOpen(string key, out string reason)
        {
            _verifyAccess();
            if (IsChanging)
            {
                reason = "Report 변경 작업 중입니다.";
            }
            else if (_closing.ContainsKey(key))
            {
                reason = "이 Report의 종료 작업이 진행 중입니다.";
            }
            else if (!_index.ContainsKey(key) && _items.Count + _closing.Count >= _maxOpen)
            {
                reason = $"Report는 최대 {_maxOpen}개까지 열 수 있습니다. 기존 Report를 닫아 주세요.";
            }
            else
            {
                reason = null;
                return true;
            }

            return false;
        }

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
                HeadersAdded++;
                _notifications.Change(() => _items.Add(entry));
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
                HeadersAdded++;
                SessionsCreated++;
                // Collection observers see a committed header. Their failure
                // must not skip the remaining selection/activation boundary.
                ResourceCleanup.RunAll(
                    () => _notifications.Change(() => _items.Add(entry)),
                    () => SetSelected(entry));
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
                    SessionsCreated++;
                }
                else
                {
                    SelectionsReused++;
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
            if (!ReferenceEquals(Selected, entry))
            {
                Selected = entry;
                _selectionDirty = true;
            }

            if (!_batch && _selectionDirty)
            {
                PublishSelection();
            }
        }

        private void PublishSelection()
        {
            // A failed View creation is retried by an explicit reselection
            // instead of treating a committed selection as synchronized.
            ResourceCleanup.RunNotifications(SelectionChanged);
            _selectionDirty = false;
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
                _notifications.Change(() => _items.Move(_items.IndexOf(entry), targetIndex));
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

        public Task ShutdownAsync()
        {
            _verifyAccess();
            if (_shutdownTask != null)
            {
                return _shutdownTask;
            }

            if (_mutating || _batch)
            {
                throw new InvalidOperationException("Reentrant workspace change.");
            }

            return ResourceCleanup.RunOnceAsync(ref _shutdownTask, ShutdownCoreAsync);
        }

        private async Task ShutdownCoreAsync()
        {
            _shutdown = true;
            var pending = _pending.ToArray();
            await ResourceCleanup.AwaitAllAsync(pending.Concat(new[] { RemoveBatchAsync(_items.ToArray()) }));
        }

        private async Task RemoveBatchAsync(TabEntry<T>[] entries)
        {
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

            if (_selectionDirty)
            {
                _mutating = true;
                try
                {
                    PublishSelection();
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

            await ResourceCleanup.AwaitAllAsync(jobs);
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
                HeadersRemoved++;
                // 컬렉션 제거 및 모델 종료 전에 View를 분리한다.
                try
                {
                    List<Exception> releaseErrors = null;
                    foreach (var release in Delegate.EnumerateInvocationList(Releasing))
                    {
                        try
                        {
                            release(entry);
                        }
                        catch (Exception error)
                        {
                            (releaseErrors ??= new List<Exception>()).Add(error);
                        }
                    }

                    ResourceCleanup.RethrowFailures(releaseErrors);
                }
                catch (Exception ex)
                {
                    (errors ?? (errors = new List<Exception>())).Add(ex);
                }

                bool wasSelected = ReferenceEquals(Selected, entry);
                try
                {
                    _notifications.Change(() => _items.Remove(entry));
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
            Task closing = null;
            try
            {
                if (entry.IsRealized)
                {
                    closing = entry.Session.CloseAsync();
                    await closing;
                    SessionsClosed++;
                }
            }
            catch (Exception error)
            {
                errors ??= new List<Exception>();
                if (closing?.IsFaulted == true)
                {
                    errors.AddRange(closing.Exception.InnerExceptions);
                }
                else
                {
                    errors.Add(error);
                }
            }
            finally
            {
                entry.DetachSession();
                _closing.Remove(entry.Key);
                _pending.Remove(completion.Task);
                if (errors == null)
                {
                    completion.TrySetResult(true);
                }
                else
                {
                    // Await must preserve every independent failure, not only
                    // the first item of a multi-exception Task.
                    try
                    {
                        ResourceCleanup.RethrowFailures(errors);
                    }
                    catch (Exception error)
                    {
                        completion.TrySetException(error);
                    }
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

            if (_mutating || _batch)
            {
                throw new InvalidOperationException("Reentrant workspace change.");
            }
        }
        #endregion

        private sealed class WorkspaceItems : ReadOnlyObservableCollection<TabEntry<T>>
        {
            private List<Exception> _errors;

            #region Events
            protected override event NotifyCollectionChangedEventHandler CollectionChanged;
            protected override event PropertyChangedEventHandler PropertyChanged;
            #endregion

            public WorkspaceItems(ObservableCollection<TabEntry<T>> source) : base(source)
            {
            }

            public void Change(Action mutation)
            {
                try
                {
                    mutation();
                }
                catch (Exception error)
                {
                    (_errors ??= new List<Exception>()).Add(error);
                }
                finally
                {
                    var errors = _errors;
                    _errors = null;
                    ResourceCleanup.RethrowFailures(errors);
                }
            }

            protected override void OnCollectionChanged(NotifyCollectionChangedEventArgs args)
            {
                foreach (var observer in Delegate.EnumerateInvocationList(CollectionChanged))
                {
                    try
                    {
                        observer(this, args);
                    }
                    catch (Exception error)
                    {
                        (_errors ??= new List<Exception>()).Add(error);
                    }
                }
            }

            protected override void OnPropertyChanged(PropertyChangedEventArgs args)
            {
                foreach (var observer in Delegate.EnumerateInvocationList(PropertyChanged))
                {
                    try
                    {
                        observer(this, args);
                    }
                    catch (Exception error)
                    {
                        (_errors ??= new List<Exception>()).Add(error);
                    }
                }
            }
        }
    }
}
