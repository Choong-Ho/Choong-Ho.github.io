using System;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows;

namespace IndependentDemo.Imaging
{
    public sealed class ThumbnailListBox : ListBox
    {
        #region DependencyProperties
        public static readonly DependencyProperty SelectItemCommandProperty = DependencyProperty.Register(
            nameof(SelectItemCommand), typeof(ICommand), typeof(ThumbnailListBox));
        public ICommand SelectItemCommand
        {
            get => (ICommand)GetValue(SelectItemCommandProperty);
            set => SetValue(SelectItemCommandProperty, value);
        }

        public static readonly DependencyProperty OpenOriginalCommandProperty = DependencyProperty.Register(
            nameof(OpenOriginalCommand), typeof(ICommand), typeof(ThumbnailListBox));
        public ICommand OpenOriginalCommand
        {
            get => (ICommand)GetValue(OpenOriginalCommandProperty);
            set => SetValue(OpenOriginalCommandProperty, value);
        }

        public static readonly DependencyProperty NavigateCommandProperty = DependencyProperty.Register(
            nameof(NavigateCommand), typeof(ICommand), typeof(ThumbnailListBox));
        public ICommand NavigateCommand
        {
            get => (ICommand)GetValue(NavigateCommandProperty);
            set => SetValue(NavigateCommandProperty, value);
        }

        public static readonly DependencyProperty FocusTargetProperty = DependencyProperty.Register(
            nameof(FocusTarget), typeof(object), typeof(ThumbnailListBox),
            new PropertyMetadata(null, OnFocusTargetChanged));
        public object FocusTarget
        {
            get => GetValue(FocusTargetProperty);
            set => SetValue(FocusTargetProperty, value);
        }
        #endregion

        #region Constructors
        static ThumbnailListBox()
        {
            DefaultStyleKeyProperty.OverrideMetadata(typeof(ThumbnailListBox),
                new FrameworkPropertyMetadata(typeof(ThumbnailListBox)));
        }
        #endregion

        #region Methods
        // Visual Tree의 실제 컨테이너 조회와 포커스 처리는 컨트롤의 책임이다.
        protected override void OnPreviewMouseLeftButtonDown(MouseButtonEventArgs e)
        {
            var container = ContainerFromElement(this, e.OriginalSource as DependencyObject) as ListBoxItem;
            if (container == null || !(container.DataContext is MeasureDataInfo item))
            {
                base.OnPreviewMouseLeftButtonDown(e);
                return;
            }

            Focus();
            e.Handled = e.ClickCount == 2
                ? Execute(OpenOriginalCommand, item)
                : Execute(SelectItemCommand, (item, Keyboard.Modifiers));
        }

        protected override void OnPreviewKeyDown(KeyEventArgs e)
        {
            var modifiers = Keyboard.Modifiers;
            bool ctrl = modifiers.HasFlag(ModifierKeys.Control);
            bool supported = e.Key == Key.Left || e.Key == Key.Right || e.Key == Key.Home ||
                e.Key == Key.End || e.Key == Key.PageUp || e.Key == Key.PageDown ||
                e.Key == Key.Enter || e.Key == Key.Escape ||
                (ctrl && (e.Key == Key.A || e.Key == Key.Space));

            if (!supported || !Execute(NavigateCommand,
                (e.Key, modifiers, Math.Max(1, (int)(ActualWidth / 104)))))
            {
                base.OnPreviewKeyDown(e);
                return;
            }

            e.Handled = true;
        }

        private static void OnFocusTargetChanged(DependencyObject source, DependencyPropertyChangedEventArgs args)
        {
            var list = (ThumbnailListBox)source;
            if (args.NewValue != null && list.IsLoaded && list.IsKeyboardFocusWithin)
            {
                list.ScrollIntoView(args.NewValue);
            }
        }

        private static bool Execute(ICommand command, object parameter)
        {
            if (command?.CanExecute(parameter) != true)
            {
                return false;
            }

            command.Execute(parameter);
            return true;
        }
        #endregion
    }
}
