using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;

namespace MmsWebLab
{
    // WPF의 ImageListBox.ItemApplied에 해당하는 컨테이너 적용 시점. 업무 명령은 VM에서 제공한다.
    public class ImageListBox : ListBox
    {
        #region Properties
        public static readonly DependencyProperty FocusTargetProperty = DependencyProperty.Register(nameof(FocusTarget), typeof(object), typeof(ImageListBox), new PropertyMetadata(null, FocusChanged));

        public object FocusTarget
        {
            get => GetValue(FocusTargetProperty);
            set => SetValue(FocusTargetProperty, value);
        }

        public static readonly DependencyProperty ItemAppliedCommandProperty = DependencyProperty.Register(nameof(ItemAppliedCommand), typeof(ICommand), typeof(ImageListBox), new PropertyMetadata(null));

        public ICommand ItemAppliedCommand
        {
            get => (ICommand)GetValue(ItemAppliedCommandProperty);
            set => SetValue(ItemAppliedCommandProperty, value);
        }

        public static readonly DependencyProperty ItemReleasedCommandProperty = DependencyProperty.Register(nameof(ItemReleasedCommand), typeof(ICommand), typeof(ImageListBox), new PropertyMetadata(null));

        public ICommand ItemReleasedCommand
        {
            get => (ICommand)GetValue(ItemReleasedCommandProperty);
            set => SetValue(ItemReleasedCommandProperty, value);
        }

        #endregion
        #region Constructors
        public ImageListBox()
        {
            DefaultStyleKey = typeof(ListBox);
        }

        #endregion
        #region Methods
        protected override void PrepareContainerForItemOverride(DependencyObject element, object item)
        {
            base.PrepareContainerForItemOverride(element, item);
            if (item != null && ItemAppliedCommand?.CanExecute(item) == true)
            {
                ItemAppliedCommand.Execute(item);
            }
        }

        protected override void ClearContainerForItemOverride(DependencyObject element, object item)
        {
            if (item != null && ItemReleasedCommand?.CanExecute(item) == true)
            {
                ItemReleasedCommand.Execute(item);
            }

            base.ClearContainerForItemOverride(element, item);
        }

        private static void FocusChanged(DependencyObject source, DependencyPropertyChangedEventArgs args)
        {
            var list = (ImageListBox)source;
            if (args.NewValue != null && list.Items.Contains(args.NewValue))
            {
                list.ScrollIntoView(args.NewValue);
            }
        }
        #endregion
    }
}
