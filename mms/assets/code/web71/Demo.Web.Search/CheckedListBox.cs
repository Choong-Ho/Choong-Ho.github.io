using System;
using System.Collections;
using System.Collections.Generic;
using System.ComponentModel;
using System.Windows;
using System.Windows.Controls;
using IndependentDemo.Search;

namespace MmsWebLab
{
    // 표시 중인 컨테이너가 아니라 Items와 SelectedItems를 기준으로 선택 상태를 관리한다.
    public sealed class CheckedListBox : ListBox
    {
        #region Fields
        private readonly List<StandardData> _subscribed = new List<StandardData>();
        private bool _synchronizing;
        private bool _loaded;
        #endregion

        #region DependencyProperties
        public static readonly DependencyProperty IsAllProperty = DependencyProperty.Register(
            nameof(IsAll),
            typeof(bool),
            typeof(CheckedListBox),
            new PropertyMetadata(false));

        public bool IsAll
        {
            get => (bool)GetValue(IsAllProperty);
            private set => SetValue(IsAllProperty, value);
        }
        #endregion

        #region Constructors
        public CheckedListBox()
        {
            DefaultStyleKey = typeof(ListBox);
            SelectionMode = SelectionMode.Multiple;
            Loaded += OnLoaded;
            Unloaded += OnUnloaded;
        }
        #endregion

        #region Methods
        // Click만 받는다. 개별 선택으로 헤더의 IsChecked가 바뀌더라도 전체 해제를 재호출하지 않는다.
        public void ToggleAll()
        {
            if (IsAll)
            {
                UnselectAll();
            }
            else
            {
                SelectAll();
            }
        }

        protected override void OnItemsSourceChanged(IEnumerable oldValue, IEnumerable newValue)
        {
            _synchronizing = true;
            try
            {
                DetachItems();
                // 필터 교체 중 발생하는 제거 이벤트는 숨겨진 모델의 선택 해제가 아니다.
                base.OnItemsSourceChanged(oldValue, newValue);
                if (_loaded)
                {
                    RestoreSelection();
                }
            }
            finally
            {
                _synchronizing = false;
                UpdateHeader();
            }
        }

        protected override void OnSelectionChanged(SelectionChangedEventArgs e)
        {
            if (_loaded && !_synchronizing)
            {
                _synchronizing = true;
                try
                {
                    foreach (StandardData item in e.RemovedItems)
                    {
                        item.Checked = false;
                    }
                    foreach (StandardData item in e.AddedItems)
                    {
                        item.Checked = true;
                    }
                }
                finally
                {
                    _synchronizing = false;
                }
            }
            base.OnSelectionChanged(e);
            if (!_synchronizing)
            {
                UpdateHeader();
            }
        }

        private void OnLoaded(object sender, RoutedEventArgs e)
        {
            if (_loaded)
            {
                return;
            }
            _loaded = true;
            _synchronizing = true;
            try
            {
                RestoreSelection();
            }
            finally
            {
                _synchronizing = false;
                UpdateHeader();
            }
        }

        private void OnUnloaded(object sender, RoutedEventArgs e)
        {
            _loaded = false;
            DetachItems();
        }

        private void RestoreSelection()
        {
            SelectedItems.Clear();
            foreach (StandardData item in Items)
            {
                _subscribed.Add(item);
                item.PropertyChanged += OnItemChanged;
                if (item.Checked)
                {
                    SelectedItems.Add(item);
                }
            }
        }

        private void DetachItems()
        {
            foreach (var item in _subscribed)
            {
                item.PropertyChanged -= OnItemChanged;
            }
            _subscribed.Clear();
        }

        private void OnItemChanged(object sender, PropertyChangedEventArgs e)
        {
            if (_synchronizing || e.PropertyName != nameof(StandardData.Checked) || sender is not StandardData item)
            {
                return;
            }
            _synchronizing = true;
            try
            {
                if (item.Checked && !SelectedItems.Contains(item))
                {
                    SelectedItems.Add(item);
                }
                else if (!item.Checked && SelectedItems.Contains(item))
                {
                    SelectedItems.Remove(item);
                }
            }
            finally
            {
                _synchronizing = false;
                UpdateHeader();
            }
        }

        private void UpdateHeader()
        {
            bool isAll = Items.Count > 0 && SelectedItems.Count == Items.Count;
            if (IsAll != isAll)
            {
                IsAll = isAll;
            }
        }
        #endregion
    }
}
