using System;
using System.Collections;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Input;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 목록 자체의 스크롤 상태는 View의 수명에 속한다.
    public class PagedListBox : ListBox
    {
        #region Fields
        private ScrollViewer _viewer;
        private double _offset;
        private bool _loaded;
        private bool _restorePending;
        #endregion

        #region DependencyProperties
        public static readonly DependencyProperty SelectionKeyCommandProperty = DependencyProperty.Register(
            nameof(SelectionKeyCommand), typeof(ICommand), typeof(PagedListBox), new PropertyMetadata(null));

        public ICommand SelectionKeyCommand
        {
            get => (ICommand)GetValue(SelectionKeyCommandProperty);
            set => SetValue(SelectionKeyCommandProperty, value);
        }

        public static readonly DependencyProperty CanPreviousPageProperty = DependencyProperty.Register(
            nameof(CanPreviousPage), typeof(bool), typeof(PagedListBox), new PropertyMetadata(false));

        public bool CanPreviousPage
        {
            get => (bool)GetValue(CanPreviousPageProperty);
            private set => SetValue(CanPreviousPageProperty, value);
        }

        public static readonly DependencyProperty CanNextPageProperty = DependencyProperty.Register(
            nameof(CanNextPage), typeof(bool), typeof(PagedListBox), new PropertyMetadata(false));

        public bool CanNextPage
        {
            get => (bool)GetValue(CanNextPageProperty);
            private set => SetValue(CanNextPageProperty, value);
        }
        #endregion

        #region Properties
        // 수평 썸네일은 자신의 탐색 템플릿을 사용하므로 수직 페이지 이벤트에 연결하지 않는다.
        private bool UsesVerticalPaging => ScrollViewer.GetVerticalScrollBarVisibility(this) != ScrollBarVisibility.Disabled;
        #endregion

        #region Constructors
        public PagedListBox()
        {
            DefaultStyleKey = typeof(ListBox);
            Loaded += OnLoaded;
            Unloaded += OnUnloaded;
        }
        #endregion

        #region Methods
        protected override void OnKeyDown(KeyEventArgs e)
        {
            ListNavigation? action = e.Key == Key.Escape ? ListNavigation.Clear :
                e.Key == Key.A && Keyboard.Modifiers.HasFlag(ModifierKeys.Control) ? ListNavigation.SelectAll : null;
            if (!e.Handled && action.HasValue && SelectionKeyCommand?.CanExecute(action.Value) == true)
            {
                e.Handled = true;
                SelectionKeyCommand.Execute(action.Value);
                return;
            }
            base.OnKeyDown(e);
        }

        public override void OnApplyTemplate()
        {
            DetachViewer();
            base.OnApplyTemplate();
            AttachViewer();
            RequestRestore();
        }

        protected override void OnItemsSourceChanged(IEnumerable oldValue, IEnumerable newValue)
        {
            // 정렬 교체는 첫 행부터 시작한다. 탭 전환은 기존 offset을 보존한다.
            _offset = 0;
            base.OnItemsSourceChanged(oldValue, newValue);
            RequestRestore();
        }

        public void PreviousPage()
        {
            if (CanPreviousPage) GetViewer()?.PageUp();
        }

        public void NextPage()
        {
            if (CanNextPage) GetViewer()?.PageDown();
        }

        private ScrollViewer GetViewer()
        {
            AttachViewer();
            return _viewer;
        }

        private void AttachViewer()
        {
            if (!_loaded || _viewer != null || !UsesVerticalPaging)
            {
                return;
            }

            _viewer = GetTemplateChild("ScrollViewer") as ScrollViewer ?? FindScrollViewer(this);
            if (_viewer != null)
            {
                _viewer.ScrollChanged += OnScrollChanged;
                UpdatePageAvailability();
            }
        }

        private void DetachViewer()
        {
            if (_viewer != null)
            {
                _viewer.ScrollChanged -= OnScrollChanged;
                _viewer = null;
            }
            UpdatePageAvailability();
        }

        private void UpdatePageAvailability()
        {
            var viewer = _viewer;
            // 실제 스크롤 extent와 offset이 유일한 상태 근거다. ViewModel에 복사하지 않는다.
            bool previous = viewer != null && viewer.ViewportHeight > 0 && viewer.VerticalOffset > 0.01;
            bool next = viewer != null && viewer.ViewportHeight > 0 && viewer.VerticalOffset + 0.01 < viewer.ScrollableHeight;
            if (CanPreviousPage != previous) CanPreviousPage = previous;
            if (CanNextPage != next) CanNextPage = next;
        }

        private void RequestRestore()
        {
            if (!UsesVerticalPaging) return;
            _restorePending = true;
            if (_loaded)
            {
                LayoutUpdated -= OnLayoutUpdated;
                LayoutUpdated += OnLayoutUpdated;
            }
        }

        private static ScrollViewer FindScrollViewer(DependencyObject root)
        {
            if (root is ScrollViewer viewer)
            {
                return viewer;
            }

            int count = VisualTreeHelper.GetChildrenCount(root);
            for (int i = 0; i < count; i++)
            {
                var found = FindScrollViewer(VisualTreeHelper.GetChild(root, i));
                if (found != null)
                {
                    return found;
                }
            }

            return null;
        }
        #endregion

        #region Events
        private void OnLoaded(object sender, RoutedEventArgs e)
        {
            _loaded = true;
            AttachViewer();
            RequestRestore();
        }

        private void OnUnloaded(object sender, RoutedEventArgs e)
        {
            _loaded = false;
            LayoutUpdated -= OnLayoutUpdated;
            DetachViewer();
        }

        private void OnScrollChanged(object sender, ScrollChangedEventArgs e)
        {
            if (_loaded && !_restorePending && _viewer.ViewportHeight > 0)
            {
                _offset = _viewer.VerticalOffset;
            }
            UpdatePageAvailability();
        }

        private void OnLayoutUpdated(object sender, EventArgs e)
        {
            var viewer = GetViewer();
            if (!_restorePending || viewer == null || viewer.ViewportHeight <= 0)
            {
                return;
            }

            // 레이아웃이 아직 준비되지 않은 0 extent로 보존 값을 덮지 않는다.
            if (_offset > 0 && viewer.ExtentHeight <= 0)
            {
                return;
            }

            LayoutUpdated -= OnLayoutUpdated;
            _restorePending = false;
            viewer.ScrollToVerticalOffset(Math.Min(_offset, viewer.ScrollableHeight));
            UpdatePageAvailability();
        }
        #endregion
    }
}
