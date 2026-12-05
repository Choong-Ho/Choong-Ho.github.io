using System;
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
        public static readonly DependencyProperty NameProperty =
            DependencyProperty.RegisterAttached("Name", typeof(string), typeof(BrowserAccessibility),
                new PropertyMetadata(string.Empty, OnNameChanged));

        public static string GetName(DependencyObject element) => (string)element.GetValue(NameProperty);
        public static void SetName(DependencyObject element, string value) => element.SetValue(NameProperty, value);

        private static void OnNameChanged(DependencyObject sender, DependencyPropertyChangedEventArgs args)
        {
            if (!(sender is FrameworkElement element)) return;

            string name = (string)args.NewValue ?? string.Empty;
            AutomationProperties.SetName(element, name);
            // The source owns static handlers; there is no external strong reference.
            element.Loaded -= OnLoaded;
            element.IsEnabledChanged -= OnEnabledChanged;
            if (element is ComboBox combo)
            {
                combo.DropDownOpened -= OnDropDownChanged;
                combo.DropDownClosed -= OnDropDownChanged;
            }

            if (!string.IsNullOrWhiteSpace(name))
            {
                element.Loaded += OnLoaded;
                element.IsEnabledChanged += OnEnabledChanged;
                if (element is ComboBox next)
                {
                    next.DropDownOpened += OnDropDownChanged;
                    next.DropDownClosed += OnDropDownChanged;
                }
            }
            Apply(element);
        }

        private static void OnLoaded(object sender, RoutedEventArgs args) => Apply((FrameworkElement)sender);
        private static void OnEnabledChanged(object sender, DependencyPropertyChangedEventArgs args) => Apply((FrameworkElement)sender);
        private static void OnDropDownChanged(object sender, EventArgs args) => Apply((FrameworkElement)sender);

        private static void Apply(FrameworkElement element)
        {
            if (!element.IsLoaded || Interop.GetDiv(element) is not object root) return;

            string name = GetName(element) ?? string.Empty;
            // Composite list widgets are named groups for now, rather than
            // asserting an unsupported listbox/option selection-state contract.
            string role = element is Image ? "img" : element is ComboBox ? "combobox" :
                element is ButtonBase ? "button" : "group";
            string expanded = element is ComboBox combo ? (combo.IsDropDownOpen ? "true" : "false") : "";
            string disabled = role == "button" || role == "combobox" ? (element.IsEnabled ? "false" : "true") : "";
            // DOM node ownership is supplied by OpenSilver.GetDiv. The only
            // descendant lookup is Image's native img, not template/business text.
            // Use the same pending JS queue as OpenSilver's DOM create/remove
            // operations. The parameterized synchronous void overload does
            // not flush that queue; Loaded may precede actual DOM creation.
            Interop.ExecuteJavaScriptVoidAsync(@"
                (() => {
                    const root = $0, name = $1, role = $2, expanded = $3, disabled = $4;
                    if (!root || !root.isConnected) return;
                    const node = role === 'img' ? root.querySelector('img') : root;
                    if (!node) return;
                    if (!name.trim()) {
                        if (!node.hasAttribute('data-mms-a11y')) return;
                        if (role === 'img') node.removeAttribute('alt');
                        else {
                            for (const key of ['aria-label','role','aria-expanded','aria-haspopup','aria-disabled'])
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
                    }
                })();", root, name, role, expanded, disabled);
        }
    }
}
