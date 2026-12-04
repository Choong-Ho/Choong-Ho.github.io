using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Threading;
using System.Windows;
using IndependentDemo.Core;

namespace IndependentDemo.Controls
{
    // 기본 WPF Selector의 헤더, 포커스 및 키보드 탐색 기능을 유지한다.
    // 선택된 콘텐츠의 View 생성·재사용·해제만 확장한다.
    [TemplatePart(Name = "ContentGrid", Type = typeof(Grid))]
    public abstract class CachedTabControl : TabControl
    {
        private const string ContentHostPart = "ContentGrid";
        private DispatcherOperation _selectionOperation;
        private DispatcherOperation _itemsOperation;
        private bool _updatingSafetyIndex;
        private TabWorkspace<ITabSession> _tabs;
        private readonly Dictionary<string, FrameworkElement> _views = new Dictionary<string,
            FrameworkElement>(StringComparer.Ordinal);
        private Grid _host;
        private TabHorizontalScrollViewer _headerScroll;
        private FrameworkElement _activeView;
        private string _activeKey;
        private bool _synchronizing;
        private bool _shuttingDown;
        private Task _shutdownTask;

        public static readonly RoutedUICommand CloseTabCommand =
            new RoutedUICommand("Close tab", nameof(CloseTabCommand), typeof(CachedTabControl));

        protected CachedTabControl()
        {
            IsSynchronizedWithCurrentItem = false;
            ItemContainerGenerator.StatusChanged += OnContainerStatusChanged;
            CommandBindings.Add(new CommandBinding(CloseTabCommand, ExecuteCloseTab, CanCloseTab));
        }

        // ViewModel은 컬렉션을 소유하고 컨트롤은 생성된 View만 소유한다.
        public static readonly DependencyProperty WorkspaceProperty = DependencyProperty.Register(
            nameof(Workspace), typeof(TabWorkspace<ITabSession>), typeof(CachedTabControl),
            new PropertyMetadata(null, OnWorkspaceChanged));
        public TabWorkspace<ITabSession> Workspace
        {
            get => (TabWorkspace<ITabSession>)GetValue(WorkspaceProperty);
            set => SetValue(WorkspaceProperty, value);
        }

        private static void OnWorkspaceChanged(DependencyObject sender, DependencyPropertyChangedEventArgs args)
        {
            var c = (CachedTabControl)sender;
            if (c._tabs != null)
            {
                c._tabs.Releasing -= c.ReleaseTab;
                c._tabs.SelectionChanged -= c.SynchronizeSelection;
                c.DetachActiveView();
                c.ReleaseAllViews();
            }
            c._tabs = (TabWorkspace<ITabSession>)args.NewValue;
            if (c._tabs == null) return;
            c._tabs.Releasing += c.ReleaseTab;
            c._tabs.SelectionChanged += c.SynchronizeSelection;
            c.Dispatcher.BeginInvoke(DispatcherPriority.ContextIdle, new Action(c.SynchronizeSelection));
        }

        protected override void OnItemsChanged(System.Collections.Specialized.NotifyCollectionChangedEventArgs e)
        {
            base.OnItemsChanged(e);
            // 바인딩 컬렉션 변경을 처리하되 순서 이동만으로 View를 다시 만들지 않는다.
            if (_tabs == null || _shuttingDown) return;
            _itemsOperation?.Abort();
            _itemsOperation = Dispatcher.BeginInvoke(DispatcherPriority.ContextIdle, new Action(() =>
            {
                _itemsOperation = null;
                SynchronizeSelection();
            }));
        }

        // 안전한 선택 인덱스와 제거 가능한 커스텀 컨테이너의 계약을 유지한다.
        // 제거 이벤트는 버튼 클릭이 아니라 세션 해제 이후 명시적으로 전달한다.
        public static readonly DependencyProperty SafetySelectedIndexProperty =
            DependencyProperty.Register(nameof(SafetySelectedIndex), typeof(int), typeof(CachedTabControl),
                new FrameworkPropertyMetadata(-1, FrameworkPropertyMetadataOptions.BindsTwoWayByDefault,
                    OnSafeIndexChanged));
        public int SafetySelectedIndex
        {
            get => (int)GetValue(SafetySelectedIndexProperty);
            set => SetValue(SafetySelectedIndexProperty, value);
        }

        public static readonly DependencyProperty IsRemoveTabItemProperty =
            DependencyProperty.Register(nameof(IsRemoveTabItem), typeof(bool), typeof(CachedTabControl),
                new PropertyMetadata(true));
        public bool IsRemoveTabItem
        {
            get => (bool)GetValue(IsRemoveTabItemProperty);
            set => SetValue(IsRemoveTabItemProperty, value);
        }

        public static readonly RoutedEvent TabItemRemoveClickEvent = EventManager.RegisterRoutedEvent(
            nameof(TabItemRemoveClick), RoutingStrategy.Direct, typeof(RoutedEventHandler),
                typeof(CachedTabControl));
        public event RoutedEventHandler TabItemRemoveClick
        {
            add => AddHandler(TabItemRemoveClickEvent, value);
            remove => RemoveHandler(TabItemRemoveClickEvent, value);
        }

        private static void OnSafeIndexChanged(DependencyObject d, DependencyPropertyChangedEventArgs e)
        {
            var control = (CachedTabControl)d;
            if (!control._updatingSafetyIndex) control.ScheduleSelection();
        }

        private void ScheduleSelection()
        {
            if (_host == null || _tabs == null || _shuttingDown) return;
            _selectionOperation?.Abort();
            _selectionOperation = Dispatcher.BeginInvoke(DispatcherPriority.ContextIdle, new Action(() =>
            {
                _selectionOperation = null;
                if (_shuttingDown || _tabs.IsChanging) return;
                int index = SafetySelectedIndex;
                if (index >= 0 && index < Items.Count && Items[index] is TabEntry<ITabSession> tab) SelectTab(tab.Key);
                else SynchronizeSelection();
            }));
        }

        protected override DependencyObject GetContainerForItemOverride() => new CachedTabItem();

        protected override bool IsItemItsOwnContainerOverride(object item) => item is CachedTabItem;

        private void OnContainerStatusChanged(object sender, EventArgs e)
        {
            if (ItemContainerGenerator.Status != System.Windows.Controls.Primitives.GeneratorStatus.ContainersGenerated) return;
            for (int i = 0; i < Items.Count; i++)
                if (ItemContainerGenerator.ContainerFromIndex(i) is CachedTabItem tab)
            {
                tab.SetCurrentValue(CachedTabItem.IndexProperty, i);
                tab.SetCurrentValue(CachedTabItem.FirstTabProperty, i == 0);
            }
        }

        protected override void PrepareContainerForItemOverride(DependencyObject element, object item)
        {
            base.PrepareContainerForItemOverride(element, item);
            if (element is CachedTabItem tab)
            {
                tab.RemoveClick -= OnContainerRemove;
                tab.RemoveClick += OnContainerRemove;
            }
        }

        protected override void ClearContainerForItemOverride(DependencyObject element, object item)
        {
            if (element is CachedTabItem tab) tab.RemoveClick -= OnContainerRemove;
            base.ClearContainerForItemOverride(element, item);
        }

        private async void OnContainerRemove(object sender, RoutedEventArgs e)
        {
            if (!IsRemoveTabItem || !(sender is CachedTabItem tab) || !(ItemContainerGenerator.ItemFromContainer(tab) is TabEntry<ITabSession> entry)) return;
            try
            {
                await CloseTabAsync(entry.Key);
            }
            catch (Exception ex)
            {
                OperationFailed?.Invoke(ex);
            }
        }

        public TabEntry<ITabSession> SelectedTab => _tabs?.Selected;
        public int OpenTabCount => _tabs?.Items.Count ?? 0;
        public int CachedViewCount => _views.Count;
        public long ViewCreations { get; private set; }
        public long ViewCacheHits { get; private set; }
        public event Action StateChanged;
        public event Action<Exception> OperationFailed;

        protected TabEntry<ITabSession> OpenTabCore(string key, Func<ITabSession> create)
        {
            Dispatcher.VerifyAccess();
            var tab = _tabs.Open(key, create);
            SynchronizeSelection();
            return tab;
        }

        public void NavigateToTab(TabEntry<ITabSession> tab)
        {
            if (tab == null) return;
            if (_headerScroll != null) _headerScroll.SelectAndCenter(tab);
            else SelectTab(tab.Key);
        }

        public void SelectTab(string key)
        {
            Dispatcher.VerifyAccess();
            _tabs.Select(key);
            SynchronizeSelection();
        }

        public async Task CloseTabAsync(string key)
        {
            var entry = _tabs.Items.FirstOrDefault(x => x.Key == key);
            if (entry == null || entry.IsPinned || !IsRemoveTabItem) return;
            try
            {
                await _tabs.CloseAsync(key);
                RaiseEvent(new TabRemovedEventArgs(TabItemRemoveClickEvent, entry, false));
            }
            finally
            {
                SynchronizeSelection();
            }
        }

        public async Task CloseOtherTabsAsync()
        {
            if (SelectedTab == null || !IsRemoveTabItem) return;
            try
            {
                await _tabs.CloseOthersAsync(SelectedTab.Key);
                RaiseEvent(new TabRemovedEventArgs(TabItemRemoveClickEvent, null, true));
            }
            finally
            {
                SynchronizeSelection();
            }
        }

        public async Task CloseAllTabsAsync()
        {
            if (!IsRemoveTabItem) return;
            try
            {
                await _tabs.CloseAllAsync();
                RaiseEvent(new TabRemovedEventArgs(TabItemRemoveClickEvent, null, true));
            }
            finally
            {
                SynchronizeSelection();
            }
        }

        public void MoveSelectedTab(int offset)
        {
            Dispatcher.VerifyAccess();
            var tab = SelectedTab;
            if (tab == null) return;
            int destination = _tabs.Items.IndexOf(tab) + offset;
            if (destination < 0 || destination >= _tabs.Items.Count) return;
            _tabs.Move(tab.Key, destination);
            SynchronizeSelection();
        }

        public override void OnApplyTemplate()
        {
            // 캐시된 View가 두 Visual 부모를 갖지 않도록 한다. 템플릿 재적용은 세션 종료와 다르다.
            _selectionOperation?.Abort();
            DetachActiveView();
            _host = null;
            base.OnApplyTemplate();
            _host = GetTemplateChild(ContentHostPart) as Grid;
            _headerScroll = GetTemplateChild("PART_HeaderScroll") as TabHorizontalScrollViewer;
            if (_host == null)
                throw new InvalidOperationException("CachedTabControl requires ContentGrid.");
            if (SafetySelectedIndex >= 0) ScheduleSelection();
            else SynchronizeSelection();
        }

        protected override void OnSelectionChanged(SelectionChangedEventArgs e)
        {
            base.OnSelectionChanged(e);
            // 하위 ListBox·ComboBox의 선택 이벤트를 상위 탭 선택으로 오인하지 않는다.
            if (!ReferenceEquals(e.Source, this) || _tabs == null || _synchronizing ||
                _shuttingDown || _tabs.IsChanging) return;
            try
            {
                if (SelectedItem is TabEntry<ITabSession> tab && !ReferenceEquals(_tabs.Selected, tab))
                {
                    // SelectionChanged 구독이 화면 동기화를 실행한다.
                    _tabs.Select(tab.Key);
                }
                else
                {
                    SynchronizeSelection();
                }
            }
            catch (Exception ex)
            {
                OperationFailed?.Invoke(ex);
            }
        }

        private void SynchronizeSelection()
        {
            if (_tabs == null || _synchronizing || _shuttingDown) return;
            _synchronizing = true;
            try
            {
                var tab = _tabs.Selected;
                // SetCurrentValue를 사용해 기존 WPF 바인딩 표현식을 유지한다.
                if (tab != null && !Items.Contains(tab)) return;
                // 바인딩된 컬렉션이 아직 반영되지 않았을 수 있다.
                if (!ReferenceEquals(SelectedItem, tab)) SetCurrentValue(SelectedItemProperty, tab);
                _updatingSafetyIndex = true;
                try
                {
                    SetCurrentValue(SafetySelectedIndexProperty, SelectedIndex);
                }
                finally
                {
                    _updatingSafetyIndex = false;
                }
                if (_host == null || (_activeView != null && _activeKey == tab?.Key)) return;
                DetachActiveView();
                if (tab == null) return;
                if (_views.TryGetValue(tab.Key, out var view)) ViewCacheHits++;
                else
                {
                    view = CreateTabView(tab.Session);
                    if (!(view is ITabView))
                        throw new InvalidOperationException("Tab views must implement ITabView.");
                    _views.Add(tab.Key, view);
                    ViewCreations++;
                }

                // 썸네일 Loaded 이벤트보다 먼저 Report를 활성화한다.
                _activeView = view;
                _activeKey = tab.Key;
                try
                {
                    ((ITabView)view).Activate();
                    _host.Children.Add(view);
                }
                catch
                {
                    try
                    {
                        DetachActiveView();
                    }
                    finally
                    {
                        RemoveCachedView(tab.Key);
                    }
                    throw;
                }
            }
            finally
            {
                _synchronizing = false;
                CommandManager.InvalidateRequerySuggested();
                StateChanged?.Invoke();
            }
        }

        // 업무별 어댑터가 View를 제공하며 공통 컨트롤은 구체 업무 모델에 의존하지 않는다.
        protected abstract FrameworkElement CreateTabView(ITabSession session);

        private void RemoveCachedView(string key)
        {
            if (!_views.TryGetValue(key, out var view)) return;
            // 해제 콜백을 호출하기 전에 캐시의 강한 참조를 제거한다.
            _views.Remove(key);
            ReleaseView(view);
        }

        private void ReleaseAllViews()
        {
            List<Exception> errors = null;
            // RemoveCachedView는 캐시에서 먼저 제거하고 View의 해제 콜백을 실행한다.
            // 캐시를 변경하면서 열거하므로 이 종료 경계의 키 스냅샷은 필요하다.
            foreach (string key in _views.Keys.ToArray())
            {
                try
                {
                    RemoveCachedView(key);
                }
                catch (Exception ex)
                {
                    (errors ?? (errors = new List<Exception>())).Add(ex);
                }
            }

            if (errors != null)
            {
                throw new AggregateException(errors);
            }
        }

        private static void ReleaseView(FrameworkElement view)
        {
            try
            {
                ((ITabView)view).Dispose();
            }
            finally
            {
                view.DataContext = null;
            }
        }

        private void DetachActiveView()
        {
            var view = _activeView;
            _activeView = null;
            _activeKey = null;
            try
            {
                (view as ITabView)?.Deactivate();
            }
            finally
            {
                if (_host != null) _host.Children.Clear();
            }
        }

        private void ReleaseTab(TabEntry<ITabSession> tab)
        {
            try
            {
                if (_activeKey == tab.Key) DetachActiveView();
            }
            finally
            {
                RemoveCachedView(tab.Key);
            }
        }

        private void CanCloseTab(object sender, CanExecuteRoutedEventArgs e)
        {
            e.CanExecute = IsRemoveTabItem && !_shuttingDown && _tabs != null && !_tabs.IsChanging &&
                e.Parameter is TabEntry<ITabSession> tab && !tab.IsPinned && _tabs.Items.Contains(tab);
            e.Handled = true;
        }

        private async void ExecuteCloseTab(object sender, ExecutedRoutedEventArgs e)
        {
            e.Handled = true;
            if (!(e.Parameter is TabEntry<ITabSession> tab)) return;
            try
            {
                await CloseTabAsync(tab.Key);
            }
            catch (Exception ex)
            {
                OperationFailed?.Invoke(ex);
            }
        }

        public Task ShutdownAsync()
        {
            Dispatcher.VerifyAccess();
            if (_shutdownTask != null) return _shutdownTask;
            _shuttingDown = true;
            _selectionOperation?.Abort();
            _itemsOperation?.Abort();
            // 외부 해제 콜백 전에 종료 Task를 등록해 재진입 시 중복 작업을 막는다.
            var completion = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            _shutdownTask = completion.Task;
            _ = ShutdownCoreAsync(completion);
            return _shutdownTask;
        }

        private async Task ShutdownCoreAsync(TaskCompletionSource<bool> completion)
        {
            List<Exception> errors = null;
            try
            {
                if (_tabs != null) await _tabs.ShutdownAsync();
            }
            catch (Exception ex)
            {
                (errors ?? (errors = new List<Exception>())).Add(ex);
            }
            ItemContainerGenerator.StatusChanged -= OnContainerStatusChanged;
            if (_tabs != null)
            {
                _tabs.Releasing -= ReleaseTab;
                _tabs.SelectionChanged -= SynchronizeSelection;
            }
            try
            {
                DetachActiveView();
            }
            catch (Exception ex)
            {
                (errors ?? (errors = new List<Exception>())).Add(ex);
            }
            try
            {
                ReleaseAllViews();
            }
            catch (Exception ex)
            {
                (errors ?? (errors = new List<Exception>())).Add(ex);
            }
            try
            {
                System.Windows.Data.BindingOperations.ClearBinding(this, ItemsSourceProperty);
                ItemsSource = null;
            }
            catch (Exception ex)
            {
                (errors ?? (errors = new List<Exception>())).Add(ex);
            }
            _host = null;
            _headerScroll = null;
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
}
