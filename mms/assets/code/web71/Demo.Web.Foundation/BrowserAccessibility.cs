using System;
using System.Collections.Generic;
using System.Windows.Media;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using OpenSilver;

namespace MmsWebLab
{
    /// <summary>
    /// OpenSilver 3.3.3 keeps AutomationProperties.Name in its managed peer.
    /// Mirror the same bound name to the owned browser element on load and change.
    /// No DOM traversal outside the control, global registry, JS callback or VM logic.
    /// </summary>
    public static class BrowserAccessibility
    {
        #region Properties
        public static readonly DependencyProperty NameProperty =
            DependencyProperty.RegisterAttached("Name", typeof(string), typeof(BrowserAccessibility),
                new PropertyMetadata(string.Empty, OnNameChanged));

        public static string GetName(DependencyObject element) => (string)element.GetValue(NameProperty);
        public static void SetName(DependencyObject element, string value) => element.SetValue(NameProperty, value);


        // Only the managed ComboBox and its generated item containers establish
        // popup ownership. No global popup query, synthetic selection or JS input.
        public static readonly DependencyProperty ValueProperty =
            DependencyProperty.RegisterAttached("Value", typeof(string), typeof(BrowserAccessibility),
                new PropertyMetadata(null, OnValueChanged));

        public static string GetValue(DependencyObject element) => (string)element.GetValue(ValueProperty);
        public static void SetValue(DependencyObject element, string value) => element.SetValue(ValueProperty, value);

        private static readonly DependencyProperty LayoutHandlerProperty =
            DependencyProperty.RegisterAttached("LayoutHandler", typeof(EventHandler), typeof(BrowserAccessibility),
                new PropertyMetadata(null));

        private static readonly DependencyProperty PopupStateProperty =
            DependencyProperty.RegisterAttached("PopupState", typeof(PopupState), typeof(BrowserAccessibility),
                new PropertyMetadata(null));

        #endregion

        private sealed class PopupState
        {
            internal FrameworkElement List;
            internal List<(int Index, ComboBoxItem Item)> Items;
            internal int SelectedIndex;
            internal int Count;
        }

        #region Methods
        private static void OnValueChanged(DependencyObject sender, DependencyPropertyChangedEventArgs args)
        {
            if (sender is ComboBox combo) Apply(combo);
        }

        private static string CurrentValue(ComboBox combo)
        {
            if (combo.SelectedIndex < 0) return string.Empty;
            var explicitValue = GetValue(combo);
            if (explicitValue != null) return explicitValue;
            var item = combo.SelectedItem;
            if (item is ComboBoxItem container) item = container.Content;
            // Only the current UI's primitive items are formatted. Object
            // display paths (Report title) bind Value explicitly in XAML.
            if (item is string text) return text;
            if (item is int number) return number.ToString(System.Globalization.CultureInfo.InvariantCulture);
            if (item is Enum choice) return choice.ToString();
            return string.Empty;
        }

        private static void DetachComboLayout(ComboBox combo)
        {
            if (combo.GetValue(LayoutHandlerProperty) is EventHandler handler)
            {
                combo.LayoutUpdated -= handler;
                combo.ClearValue(LayoutHandlerProperty);
            }
        }

        private static void ObserveCombo(ComboBox combo)
        {
            DetachComboLayout(combo);
            combo.ClearValue(PopupStateProperty);
            if (combo.IsLoaded && combo.IsDropDownOpen && !string.IsNullOrWhiteSpace(GetName(combo)))
            {
                EventHandler handler = (_, __) => UpdateOptions(combo);
                combo.SetValue(LayoutHandlerProperty, handler);
                combo.LayoutUpdated += handler;
            }
        }

        private static void OnComboUnloaded(object sender, RoutedEventArgs args)
        {
            var combo = (ComboBox)sender;
            DetachComboLayout(combo);
            combo.ClearValue(PopupStateProperty);
        }

        private static void OnComboSelectionChanged(object sender, SelectionChangedEventArgs args)
        {
            var combo = (ComboBox)sender;
            Apply(combo);
            if (combo.IsDropDownOpen) UpdateOptions(combo);
        }

        private static void UpdateOptions(ComboBox combo)
        {
            if (!combo.IsLoaded || !combo.IsDropDownOpen ||
                Interop.GetDiv(combo) is not object root) return;
            FrameworkElement list = null;
            var items = new List<(int Index, ComboBoxItem Item)>();
            for (int index = 0; index < combo.Items.Count; index++)
            {
                var item = combo.ItemContainerGenerator.ContainerFromIndex(index) as ComboBoxItem ??
                    combo.Items[index] as ComboBoxItem;
                if (item == null || !item.IsLoaded) continue;
                if (VisualTreeHelper.GetParent(item) is not FrameworkElement parent) continue;
                if (list == null) list = parent;
                if (!ReferenceEquals(list, parent)) return; // do not claim an ambiguous ownership tree
                items.Add((index, item));
            }

            if (items.Count == 0 || list == null || Interop.GetDiv(list) is not object listRoot) return;
            var previous = (PopupState)combo.GetValue(PopupStateProperty);
            if (previous != null && ReferenceEquals(previous.List, list) &&
                previous.Count == combo.Items.Count && previous.SelectedIndex == combo.SelectedIndex &&
                previous.Items.Count == items.Count)
            {
                bool same = true;
                for (int index = 0; index < items.Count; index++)
                    if (previous.Items[index].Index != items[index].Index ||
                        !ReferenceEquals(previous.Items[index].Item, items[index].Item)) { same = false; break; }
                if (same) return;
            }

            // The snapshot is owned by this ComboBox only while the popup is
            // open. Closed, unloaded and name removal clear all references.
            combo.SetValue(PopupStateProperty, new PopupState
            {
                List = list, Items = items, Count = combo.Items.Count, SelectedIndex = combo.SelectedIndex
            });
            Interop.ExecuteJavaScriptVoidAsync(@"
                (() => {
                    const root=$0, list=$1, label=$2;
                    if (!root?.isConnected || !list?.isConnected || !list.id) return;
                    list.setAttribute('role','listbox');
                    list.setAttribute('aria-label',label);
                    list.setAttribute('data-mms-a11y','popup');
                    root.setAttribute('aria-controls',list.id);
                })();", root, listRoot, GetName(combo));
            foreach (var item in items)
            {
                if (Interop.GetDiv(item.Item) is not object option) continue;
                Interop.ExecuteJavaScriptVoidAsync(@"
                    (() => {
                        const list=$0, option=$1;
                        if (!list?.isConnected || !option?.isConnected || !list.contains(option)) return;
                        option.setAttribute('role','option');
                        option.setAttribute('aria-selected',$2);
                        option.setAttribute('aria-posinset',$3);
                        option.setAttribute('aria-setsize',$4);
                        option.setAttribute('data-mms-a11y','option');
                    })();", listRoot, option, item.Index == combo.SelectedIndex ? "true" : "false",
                    (item.Index + 1).ToString(System.Globalization.CultureInfo.InvariantCulture),
                    combo.Items.Count.ToString(System.Globalization.CultureInfo.InvariantCulture));
            }
        }

        private static void OnNameChanged(DependencyObject sender, DependencyPropertyChangedEventArgs args)
        {
            if (!(sender is FrameworkElement element)) return;

            string name = (string)args.NewValue ?? string.Empty;
            AutomationProperties.SetName(element, name);
            // The source owns static handlers; there is no external strong reference.
            element.Loaded -= OnLoaded;
            element.IsEnabledChanged -= OnEnabledChanged;
            if (element is CheckBox oldCheck)
            {
                oldCheck.Checked -= OnToggleChanged;
                oldCheck.Unchecked -= OnToggleChanged;
                oldCheck.Indeterminate -= OnToggleChanged;
            }
            if (element is ComboBox combo)
            {
                combo.DropDownOpened -= OnDropDownChanged;
                combo.DropDownClosed -= OnDropDownChanged;
                combo.SelectionChanged -= OnComboSelectionChanged;
                combo.Unloaded -= OnComboUnloaded;
                DetachComboLayout(combo);
                combo.ClearValue(PopupStateProperty);
            }

            if (!string.IsNullOrWhiteSpace(name))
            {
                element.Loaded += OnLoaded;
                element.IsEnabledChanged += OnEnabledChanged;
                if (element is CheckBox check)
                {
                    check.Checked += OnToggleChanged;
                    check.Unchecked += OnToggleChanged;
                    check.Indeterminate += OnToggleChanged;
                }
                if (element is ComboBox next)
                {
                    next.DropDownOpened += OnDropDownChanged;
                    next.DropDownClosed += OnDropDownChanged;
                    next.SelectionChanged += OnComboSelectionChanged;
                    next.Unloaded += OnComboUnloaded;
                    ObserveCombo(next);
                }
            }
            Apply(element);
        }

        private static void OnLoaded(object sender, RoutedEventArgs args)
        {
            var element = (FrameworkElement)sender;
            Apply(element);
            if (element is ComboBox combo) ObserveCombo(combo);
        }
        private static void OnEnabledChanged(object sender, DependencyPropertyChangedEventArgs args) => Apply((FrameworkElement)sender);
        // 체크 상태 변경은 이미 소유한 DOM의 상태 속성만 갱신한다.
        // 이름, 역할, 일반 컨트롤용 스크립트를 반복 전송하지 않는다.
        private static void OnToggleChanged(object sender, RoutedEventArgs args)
        {
            if (sender is not CheckBox check || !check.IsLoaded ||
                string.IsNullOrWhiteSpace(GetName(check)) || Interop.GetDiv(check) is not object root)
            {
                return;
            }

            Interop.ExecuteJavaScriptVoidAsync(@"
                (() => {
                    const root = $0;
                    if (root?.isConnected && root.getAttribute('data-mms-a11y') === 'control')
                        root.setAttribute('aria-checked', $1);
                })();", root, CheckedState(check));
        }

        private static string CheckedState(CheckBox check) =>
            check.IsChecked == true ? "true" : check.IsChecked == false ? "false" : "mixed";

        // 기존 OpenSilver DOM 생성 큐 및 명명된 컨트롤의 소유 경계를 그대로 따른다.
        private static void ApplyCheckBox(CheckBox check, object root, string name)
        {
            Interop.ExecuteJavaScriptVoidAsync(@"
                (() => {
                    const root = $0, name = $1;
                    if (!root?.isConnected) return;
                    if (!name.trim()) {
                        if (root.getAttribute('data-mms-a11y') !== 'control') return;
                        for (const key of ['aria-label','role','aria-disabled','aria-checked','data-mms-a11y'])
                            root.removeAttribute(key);
                        return;
                    }
                    root.setAttribute('role','checkbox');
                    root.setAttribute('aria-label',name);
                    root.setAttribute('data-mms-a11y','control');
                    root.setAttribute('aria-disabled',$2);
                    root.setAttribute('aria-checked',$3);
                })();", root, name, check.IsEnabled ? "false" : "true", CheckedState(check));
        }
        private static void OnDropDownChanged(object sender, EventArgs args)
        {
            var combo = (ComboBox)sender;
            Apply(combo);
            ObserveCombo(combo);
        }

        private static void Apply(FrameworkElement element)
        {
            if (!element.IsLoaded || Interop.GetDiv(element) is not object root) return;

            string name = GetName(element) ?? string.Empty;
            if (element is CheckBox check)
            {
                ApplyCheckBox(check, root, name);
                return;
            }

            // Composite list widgets are named groups for now, rather than
            // asserting an unsupported listbox/option selection-state contract.
            string role = element is Image ? "img" : element is ComboBox ? "combobox" :
                element is TextBox ? "native-input" : element is ButtonBase ? "button" : "group";
            string expanded = element is ComboBox combo ? (combo.IsDropDownOpen ? "true" : "false") : "";
            string value = element is ComboBox valueCombo ? CurrentValue(valueCombo) : "";
            string disabled = role == "button" || role == "combobox" ? (element.IsEnabled ? "false" : "true") : "";
            // DOM node ownership is supplied by OpenSilver.GetDiv. The only
            // descendant lookup is Image's native img, not template/business text.
            // Use the same pending JS queue as OpenSilver's DOM create/remove
            // operations. The parameterized synchronous void overload does
            // not flush that queue; Loaded may precede actual DOM creation.
            Interop.ExecuteJavaScriptVoidAsync(@"
                (() => {
                    const root = $0, name = $1, role = $2, expanded = $3, disabled = $4, value = $5;
                    if (!root || !root.isConnected) return;
                    if (role === 'native-input') {
                        root.__mmsInputNameCleanup?.();
                        const applyName = () => {
                            const input = root.matches('textarea.opensilver-textboxview')
                                ? root : root.querySelector('textarea.opensilver-textboxview');
                            if (!input) return false;
                            if (name.trim()) {
                                input.setAttribute('aria-label',name);
                                input.setAttribute('data-mms-a11y','input');
                            } else if (input.getAttribute('data-mms-a11y') === 'input') {
                                input.removeAttribute('aria-label');
                                input.removeAttribute('data-mms-a11y');
                            }
                            return true;
                        };
                        if (applyName() || !name.trim()) return;
                        const observer = new MutationObserver(() => {
                            if (!root.isConnected || applyName()) cleanup();
                        });
                        const timer = setTimeout(() => cleanup(), 2000);
                        const cleanup = () => {
                            observer.disconnect();
                            clearTimeout(timer);
                            delete root.__mmsInputNameCleanup;
                        };
                        root.__mmsInputNameCleanup = cleanup;
                        observer.observe(root, {childList:true, subtree:true});
                        return;
                    }
                    const node = role === 'img' ? root.querySelector('img') : root;
                    if (!node) return;
                    if (!name.trim()) {
                        if (!node.hasAttribute('data-mms-a11y')) return;
                        if (role === 'img') node.removeAttribute('alt');
                        else {
                            for (const key of ['aria-label','role','aria-expanded','aria-haspopup','aria-disabled','aria-controls','aria-description','aria-checked'])
                                node.removeAttribute(key);
                        }
                        node.removeAttribute('data-mms-a11y');
                        return;
                    }
                    if (role === 'img') {
                        node.setAttribute('alt', name);
                        node.setAttribute('data-mms-a11y', 'image');
                        return;
                    }
                    node.setAttribute('role', role);
                    node.setAttribute('aria-label', name);
                    node.setAttribute('data-mms-a11y', disabled ? 'control' : 'group');
                    if (disabled) node.setAttribute('aria-disabled', disabled);
                    if (expanded) {
                        node.setAttribute('aria-expanded', expanded);
                        node.setAttribute('aria-haspopup', 'listbox');
                        if (value) node.setAttribute('aria-description','현재 선택: '+value);
                        else node.removeAttribute('aria-description');
                        if (expanded === 'false') node.removeAttribute('aria-controls');
                    }
                })();", root, name, role, expanded, disabled, value);
        }
        #endregion
    }
}
