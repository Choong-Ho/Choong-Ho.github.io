using System;
using System.Collections;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace MmsWebLab
{
    // 목록 자체의 스크롤 상태는 View의 수명에 속한다.
    public sealed class PagedListBox : ListBox
    {
        #region Fields
        private ScrollViewer _viewer;
        private double _offset;
        private bool _loaded;
        private bool _restorePending;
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

        public void PreviousPage() => GetViewer()?.PageUp();

        public void NextPage() => GetViewer()?.PageDown();

        private ScrollViewer GetViewer()
        {
            AttachViewer();
            return _viewer;
        }

        private void AttachViewer()
        {
            if (!_loaded || _viewer != null)
            {
                return;
            }

            _viewer = GetTemplateChild("ScrollViewer") as ScrollViewer ?? FindScrollViewer(this);
            if (_viewer != null)
            {
                _viewer.ScrollChanged += OnScrollChanged;
            }
        }

        private void DetachViewer()
        {
            if (_viewer != null)
            {
                _viewer.ScrollChanged -= OnScrollChanged;
                _viewer = null;
            }
        }

        private void RequestRestore()
        {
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
        }
        #endregion
    }
}
