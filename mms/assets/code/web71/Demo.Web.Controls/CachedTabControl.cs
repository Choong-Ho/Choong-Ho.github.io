using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Controls;
using System.Windows.Input;
using System.Collections.Specialized;
using IndependentDemo.Core;
using System.Windows;

namespace MmsWebLab
{
    public abstract class CachedTabControl : TabControl
    {
        private TabWorkspace<ITabSession> _workspace;
        private readonly Dictionary<string, TabItem> _tabs = new Dictionary<string, TabItem>();
        private bool _synchronizing;
        public static readonly DependencyProperty WorkspaceProperty = DependencyProperty.Register(nameof(Workspace), typeof(TabWorkspace<ITabSession>), typeof(CachedTabControl), new PropertyMetadata(null, (source, args) => ((CachedTabControl)source).Attach((TabWorkspace<ITabSession>)args.NewValue)));

        public TabWorkspace<ITabSession> Workspace { get => (TabWorkspace<ITabSession>)GetValue(WorkspaceProperty); set => SetValue(WorkspaceProperty, value); }

        protected CachedTabControl()
        {
            DefaultStyleKey = typeof(TabControl);
        }

        protected abstract Type GetViewType(ITabSession session);

        private void Attach(TabWorkspace<ITabSession> workspace)
        {
            if (_workspace == workspace)
            {
                return;
            }

            if (_workspace != null)
            {
                _workspace.SelectionChanged -= Synchronize;
                _workspace.Releasing -= Release;
                ((INotifyCollectionChanged)_workspace.Items).CollectionChanged -= OnItemsChanged;
                SelectionChanged -= OnTabChanged;
                foreach (var tab in _tabs.Values)
                {
                    if (tab.Content is FrameworkElement view)
                    {
                        view.DataContext = null;
                    }

                    tab.Content = null;
                }

                Items.Clear();
                _tabs.Clear();
            }

            if (workspace == null)
            {
                _workspace = null;
                return;
            }

            _workspace = workspace;
            _workspace.SelectionChanged += Synchronize;
            _workspace.Releasing += Release;
            ((INotifyCollectionChanged)_workspace.Items).CollectionChanged += OnItemsChanged;
            SelectionChanged += OnTabChanged;
            Synchronize();
        }

        private void OnItemsChanged(object sender, NotifyCollectionChangedEventArgs e)
        {
            if (e.Action == NotifyCollectionChangedAction.Add)
            {
                Synchronize();
                return;
            }

            if (e.Action == NotifyCollectionChangedAction.Move)
            {
                _synchronizing = true;
                try
                {
                    var tab = (TabItem)Items[e.OldStartingIndex];
                    Items.RemoveAt(e.OldStartingIndex);
                    Items.Insert(e.NewStartingIndex, tab);
                    RefreshIndices();
                    var selected = _workspace.Selected;
                    SelectedItem = selected == null ? null : _tabs[selected.Key];
                }
                finally
                {
                    _synchronizing = false;
                }
            }
        }

        private void Synchronize()
        {
            _synchronizing = true;
            try
            {
                foreach (var entry in _workspace.Items)
                {
                    if (_tabs.ContainsKey(entry.Key))
                    {
                        continue;
                    }

                    // 헤더를 추가할 때 View는 생성하지 않는다.
                    var tab = new CachedTabItem
                    {
                        Header = entry.Title,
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
                    var view = (FrameworkElement)Activator.CreateInstance(GetViewType(selected.Session));
                    view.DataContext = selected.Session;
                    activeTab.Content = view;
                }

                SelectedItem = activeTab;
            }
            finally
            {
                _synchronizing = false;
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
                if (tab.Content is FrameworkElement view)
                {
                    view.DataContext = null;
                }

                tab.Content = null;
                Items.Remove(tab);
                _tabs.Remove(entry.Key);
                RefreshIndices();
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

            var pair = _tabs.FirstOrDefault(x => ReferenceEquals(x.Value, SelectedItem));
            if (pair.Key != null)
            {
                _workspace.Select(pair.Key);
            }
        }
    }
}
