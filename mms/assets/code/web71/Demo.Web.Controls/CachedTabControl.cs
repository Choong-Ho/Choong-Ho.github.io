using System;
using System.Collections.Generic;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using System.Collections.Specialized;
using IndependentDemo.Core;
using System.Windows;

namespace MmsWebLab
{
    public abstract class CachedTabControl : TabControl
    {
        #region Fields
        private TabWorkspace<ITabSession> _workspace;
        private readonly Dictionary<string, TabItem> _tabs = new Dictionary<string, TabItem>();
        private bool _synchronizing;
        private ScrollViewer _headerScroll;
        private FrameworkElement _headerPanel;
        private FrameworkElement _headerLeftRail, _headerRightRail;
        private ButtonBase _headerFirst, _headerPrevious, _headerNext, _headerLast;
        private bool _revealSelected;
        private double _lastHeaderViewport;
        #endregion

        #region Properties
        public static readonly DependencyProperty WorkspaceProperty = DependencyProperty.Register(
            nameof(Workspace), typeof(TabWorkspace<ITabSession>), typeof(CachedTabControl),
            new PropertyMetadata(null, (source, args) =>
                ((CachedTabControl)source).Attach((TabWorkspace<ITabSession>)args.NewValue)));

        public TabWorkspace<ITabSession> Workspace
        {
            get => (TabWorkspace<ITabSession>)GetValue(WorkspaceProperty);
            set => SetValue(WorkspaceProperty, value);
        }

        public static readonly DependencyProperty TabHeaderStyleProperty = DependencyProperty.Register(
            nameof(TabHeaderStyle), typeof(Style), typeof(CachedTabControl), new PropertyMetadata(null));

        public Style TabHeaderStyle
        {
            get => (Style)GetValue(TabHeaderStyleProperty);
            set => SetValue(TabHeaderStyleProperty, value);
        }

        public static readonly DependencyProperty TabHeaderTemplateProperty = DependencyProperty.Register(
            nameof(TabHeaderTemplate), typeof(DataTemplate), typeof(CachedTabControl), new PropertyMetadata(null));

        public DataTemplate TabHeaderTemplate
        {
            get => (DataTemplate)GetValue(TabHeaderTemplateProperty);
            set => SetValue(TabHeaderTemplateProperty, value);
        }

        public static readonly DependencyProperty CloseTabCommandProperty = DependencyProperty.Register(
            nameof(CloseTabCommand), typeof(ICommand), typeof(CachedTabControl), new PropertyMetadata(null));

        public ICommand CloseTabCommand
        {
            get => (ICommand)GetValue(CloseTabCommandProperty);
            set => SetValue(CloseTabCommandProperty, value);
        }
        // 성공적으로 캐시에 연결/분리한 View만 누적한다.
        public long ViewsCreated
        {
            get;
            private set;
        }

        public long ViewsReleased
        {
            get;
            private set;
        }

        public int CachedViewCount
        {
            get
            {
                int count = 0;
                foreach (var tab in _tabs.Values)
                {
                    if (tab.Content is FrameworkElement)
                    {
                        count++;
                    }
                }

                return count;
            }
        }
        #endregion

        #region Constructors
        protected CachedTabControl()
        {
            DefaultStyleKey = typeof(TabControl);
            Loaded += OnLoaded;
            Unloaded += OnUnloaded;
        }
        #endregion

        #region Methods
        public bool HasCachedView(string key)
        {
            return _tabs.TryGetValue(key, out var tab) && tab.Content is FrameworkElement;
        }

        protected abstract FrameworkElement CreateView(ITabSession session);

        public override void OnApplyTemplate()
        {
            DetachHeaderButtons();
            base.OnApplyTemplate();
            AttachHeaderButtons();
            _headerScroll = GetTemplateChild("HeaderScrollViewer") as ScrollViewer;
            _headerPanel = GetTemplateChild("TabPanelTop") as FrameworkElement;
            _headerLeftRail = GetTemplateChild("HeaderLeftRail") as FrameworkElement;
            _headerRightRail = GetTemplateChild("HeaderRightRail") as FrameworkElement;
            _revealSelected = true;
        }

        private void AttachHeaderButtons()
        {
            DetachHeaderButtons();
            _headerFirst = GetTemplateChild("PART_HeaderFirst") as ButtonBase;
            _headerPrevious = GetTemplateChild("PART_HeaderPrevious") as ButtonBase;
            _headerNext = GetTemplateChild("PART_HeaderNext") as ButtonBase;
            _headerLast = GetTemplateChild("PART_HeaderLast") as ButtonBase;
            if (_headerFirst != null) _headerFirst.Click += HeaderFirstClick;
            if (_headerPrevious != null) _headerPrevious.Click += HeaderPreviousClick;
            if (_headerNext != null) _headerNext.Click += HeaderNextClick;
            if (_headerLast != null) _headerLast.Click += HeaderLastClick;
        }

        private void DetachHeaderButtons()
        {
            if (_headerFirst != null) _headerFirst.Click -= HeaderFirstClick;
            if (_headerPrevious != null) _headerPrevious.Click -= HeaderPreviousClick;
            if (_headerNext != null) _headerNext.Click -= HeaderNextClick;
            if (_headerLast != null) _headerLast.Click -= HeaderLastClick;
            _headerFirst = _headerPrevious = _headerNext = _headerLast = null;
        }

        private void HeaderFirstClick(object sender, RoutedEventArgs args) => ScrollFirstHeader();
        private void HeaderPreviousClick(object sender, RoutedEventArgs args) => ScrollPreviousHeader();
        private void HeaderNextClick(object sender, RoutedEventArgs args) => ScrollNextHeader();
        private void HeaderLastClick(object sender, RoutedEventArgs args) => ScrollLastHeader();

        public void ScrollFirstHeader() => _headerScroll?.ScrollToHorizontalOffset(0);

        public void ScrollPreviousHeader() => _headerScroll?.LineLeft();

        public void ScrollNextHeader() => _headerScroll?.LineRight();

        public void ScrollLastHeader()
        {
            if (_headerScroll != null)
            {
                _headerScroll.ScrollToHorizontalOffset(_headerScroll.ScrollableWidth);
            }
        }

        private void OnLoaded(object sender, RoutedEventArgs e)
        {
            AttachHeaderButtons();
            LayoutUpdated -= OnLayoutUpdated;
            LayoutUpdated += OnLayoutUpdated;
            _revealSelected = true;
        }

        private void OnUnloaded(object sender, RoutedEventArgs e)
        {
            LayoutUpdated -= OnLayoutUpdated;
            DetachHeaderButtons();
        }

        private void OnLayoutUpdated(object sender, EventArgs e)
        {
            UpdateHeaderNavigation();
            if (_headerScroll == null || _headerPanel == null
                || !(SelectedItem is TabItem tab) || _headerScroll.ViewportWidth <= 0 || tab.ActualWidth <= 0)
            {
                return;
            }

            var viewport = _headerScroll.ViewportWidth;
            if (!_revealSelected && Math.Abs(viewport - _lastHeaderViewport) < 0.5)
            {
                return;
            }

            _lastHeaderViewport = viewport;
            _revealSelected = false;
            var left = tab.TransformToVisual(_headerPanel).Transform(new Point(0, 0)).X;
            // 66차와 같이 선택 헤더를 뷰포트 중앙에 배치하되 양 끝의 실제 범위를 넘지 않는다.
            var center = left + (tab.ActualWidth - _headerScroll.ViewportWidth) / 2;
            var offset = Math.Max(0, Math.Min(center, _headerScroll.ScrollableWidth));
            _headerScroll.ScrollToHorizontalOffset(offset);
        }

        private void UpdateHeaderNavigation()
        {
            if (_headerScroll == null || _headerLeftRail == null || _headerRightRail == null ||
                _headerScroll.ViewportWidth <= 0 || ActualWidth <= 0) return;
            // The comparison uses the entire available strip, excluding permanent outer padding.
            // It cannot become stuck in an overflow layout merely because the buttons consume space.
            double available = Math.Max(0, ActualWidth - 6);
            var visibility = _headerScroll.ExtentWidth > available + 1
                ? Visibility.Visible : Visibility.Collapsed;
            if (_headerLeftRail.Visibility != visibility) _headerLeftRail.Visibility = visibility;
            if (_headerRightRail.Visibility != visibility) _headerRightRail.Visibility = visibility;
        }

        private void Attach(TabWorkspace<ITabSession> workspace)
        {
            if (_workspace == workspace)
            {
                return;
            }

            bool previous = _synchronizing;
            _synchronizing = true;
            try
            {
                ResourceCleanup.RunAll(DetachWorkspace, () =>
                {
                    if (workspace == null)
                    {
                        return;
                    }

                    _workspace = workspace;
                    workspace.SelectionChanged += Synchronize;
                    workspace.Releasing += Release;
                    ((INotifyCollectionChanged)workspace.Items).CollectionChanged += OnItemsChanged;
                    SelectionChanged += OnTabChanged;
                    Synchronize();
                });
            }
            finally
            {
                _synchronizing = previous;
            }
        }

        private void DetachWorkspace()
        {
            var workspace = _workspace;
            if (workspace == null)
            {
                return;
            }

            _workspace = null;
            workspace.SelectionChanged -= Synchronize;
            workspace.Releasing -= Release;
            ((INotifyCollectionChanged)workspace.Items).CollectionChanged -= OnItemsChanged;
            SelectionChanged -= OnTabChanged;
            var tabs = new List<TabItem>(_tabs.Values);
            _tabs.Clear();
            var actions = new List<Action>(tabs.Count + 1);
            foreach (var tab in tabs)
            {
                actions.Add(() => ClearContent(tab));
            }

            actions.Add(Items.Clear);
            ResourceCleanup.RunAll(actions.ToArray());
        }

        private void ClearContent(TabItem tab)
        {
            var view = tab.Content as FrameworkElement;
            ResourceCleanup.RunAll(
                () => { if (view != null) view.DataContext = null; },
                () => tab.Content = null);
            if (view != null)
            {
                ViewsReleased++;
            }
        }

        private void OnItemsChanged(object sender, NotifyCollectionChangedEventArgs e)
        {
            if (e.Action == NotifyCollectionChangedAction.Add)
            {
                _revealSelected = true;
                Synchronize();
                return;
            }

            if (e.Action == NotifyCollectionChangedAction.Move)
            {
                _synchronizing = true;
                try
                {
                    var tab = (TabItem)Items[e.OldStartingIndex];
                    ResourceCleanup.RunAll(
                        () => Items.RemoveAt(e.OldStartingIndex),
                        () =>
                        {
                            if (!Items.Contains(tab))
                            {
                                Items.Insert(e.NewStartingIndex, tab);
                            }
                        },
                        RefreshIndices,
                        () =>
                        {
                            var selected = _workspace.Selected;
                            SelectedItem = selected == null ? null : _tabs[selected.Key];
                            _revealSelected = true;
                        });
                }
                finally
                {
                    _synchronizing = false;
                }
            }
        }

        private void Synchronize()
        {
            bool previous = _synchronizing;
            _synchronizing = true;
            try
            {
                foreach (var entry in _workspace.Items)
                {
                    if (_tabs.TryGetValue(entry.Key, out var existing))
                    {
                        if (!Items.Contains(existing))
                        {
                            Items.Add(existing);
                        }

                        continue;
                    }

                    // 헤더를 추가할 때 View는 생성하지 않는다.
                    var tab = new CachedTabItem
                    {
                        Header = TabHeaderTemplate == null ? (object)entry.Title : new CachedTabHeader(entry.Key, entry.Title, entry.IsPinned, CloseTabCommand),
                        HeaderTemplate = TabHeaderTemplate,
                        Style = TabHeaderStyle,
                        Tag = entry.Key,
                        IsButtonVisible = !entry.IsPinned
                    };
                    _tabs.Add(entry.Key, tab);
                    Items.Add(tab);
                }

                RefreshIndices();
                var selected = _workspace.Selected;
                if (selected == null)
                {
                    SelectedIndex = -1;
                    SelectedItem = null;
                    return;
                }

                var activeTab = _tabs[selected.Key];
                if (activeTab.Content == null && selected.IsRealized)
                {
                    FrameworkElement view = null;
                    try
                    {
                        view = CreateView(selected.Session) ??
                            throw new InvalidOperationException("View factory returned null.");
                        view.DataContext = selected.Session;
                        activeTab.Content = view;
                        ViewsCreated++;
                    }
                    catch (Exception creation)
                    {
                        ResourceCleanup.RunAll(
                            () => { if (view != null) view.DataContext = null; },
                            () => activeTab.Content = null,
                            () => System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(creation).Throw());
                    }
                }

                if (!ReferenceEquals(SelectedItem, activeTab))
                {
                    _revealSelected = true;
                }
                SelectedItem = activeTab;
            }
            finally
            {
                _synchronizing = previous;
            }
        }

        private void Release(TabEntry<ITabSession> entry)
        {
            if (!_tabs.TryGetValue(entry.Key, out var tab))
            {
                return;
            }

            _synchronizing = true;
            try
            {
                _tabs.Remove(entry.Key);
                ResourceCleanup.RunAll(
                    () => ClearContent(tab),
                    () => Items.Remove(tab),
                    RefreshIndices);
            }
            finally
            {
                _synchronizing = false;
            }
        }

        private void RefreshIndices()
        {
            for (int i = 0; i < Items.Count; i++)
            {
                if (Items[i] is CachedTabItem item)
                {
                    item.Index = i;
                    item.FirstTab = i == 0;
                }
            }
        }

        private void OnTabChanged(object sender, SelectionChangedEventArgs e)
        {
            if (_synchronizing || _workspace == null || _workspace.IsChanging)
            {
                return;
            }

            if (SelectedItem is CachedTabItem tab && tab.Tag is string key)
            {
                _revealSelected = true;
                _workspace.Select(key);
            }
        }
        #endregion
    }
}
