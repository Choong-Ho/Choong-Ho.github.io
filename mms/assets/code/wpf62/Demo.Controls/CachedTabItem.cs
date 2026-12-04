using System.Windows.Controls;
using System.Windows;

namespace IndependentDemo.Controls
{
    [TemplatePart(Name = "PART_RemoveButton", Type = typeof(Button))]
    public class CachedTabItem : TabItem
    {
        private Button _removeButton;
        public static readonly DependencyProperty IsButtonVisibleProperty =
            DependencyProperty.Register(
                nameof(IsButtonVisible),
                typeof(bool),
                typeof(CachedTabItem),
                new PropertyMetadata(true));
        public bool IsButtonVisible
        {
            get => (bool)GetValue(IsButtonVisibleProperty);
            set => SetValue(IsButtonVisibleProperty, value);
        }

        public static readonly DependencyProperty IndexProperty = DependencyProperty.Register(nameof(Index),
            typeof(int), typeof(CachedTabItem), new PropertyMetadata(-1));
        public int Index
        {
            get => (int)GetValue(IndexProperty);
            set => SetValue(IndexProperty, value);
        }

        public static readonly DependencyProperty FirstTabProperty =
            DependencyProperty.Register(
                nameof(FirstTab),
                typeof(bool),
                typeof(CachedTabItem),
                new PropertyMetadata(false));
        public bool FirstTab
        {
            get => (bool)GetValue(FirstTabProperty);
            set => SetValue(FirstTabProperty, value);
        }

        public static readonly DependencyProperty ButtonTemplateProperty =
            DependencyProperty.Register(
                nameof(ButtonTemplate),
                typeof(ControlTemplate),
                typeof(CachedTabItem));
        public ControlTemplate ButtonTemplate
        {
            get => (ControlTemplate)GetValue(ButtonTemplateProperty);
            set => SetValue(ButtonTemplateProperty, value);
        }

        public static readonly DependencyProperty ButtonContentProperty =
            DependencyProperty.Register(
                nameof(ButtonContent),
                typeof(object),
                typeof(CachedTabItem),
                new PropertyMetadata("×"));
        public object ButtonContent
        {
            get => GetValue(ButtonContentProperty);
            set => SetValue(ButtonContentProperty, value);
        }

        public static readonly RoutedEvent RemoveClickEvent =
            EventManager.RegisterRoutedEvent(
                nameof(RemoveClick),
                RoutingStrategy.Direct,
                typeof(RoutedEventHandler),
                typeof(CachedTabItem));
        public event RoutedEventHandler RemoveClick
        {
            add => AddHandler(RemoveClickEvent, value);
            remove => RemoveHandler(RemoveClickEvent, value);
        }

        public override void OnApplyTemplate()
        {
            if (_removeButton != null) _removeButton.Click -= OnRemoveClick;
            base.OnApplyTemplate();
            _removeButton = GetTemplateChild("PART_RemoveButton") as Button;
            if (_removeButton != null)
            {
                if (ButtonTemplate != null) _removeButton.Template = ButtonTemplate;
                _removeButton.Click += OnRemoveClick;
            }
        }

        private void OnRemoveClick(object sender, RoutedEventArgs e)
        {
            if (IsButtonVisible) RaiseEvent(new RoutedEventArgs(RemoveClickEvent, this));
        }
    }
}
