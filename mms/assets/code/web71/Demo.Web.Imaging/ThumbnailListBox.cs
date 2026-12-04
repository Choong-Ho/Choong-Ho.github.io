using System;
using System.Collections;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;

namespace MmsWebLab
{
    // 브라우저용 입력 어댑터: 키보드/포커스는 컨트롤, 모델 범위 선택은 66차 ThumbnailViewModel.
    public sealed class ThumbnailListBox : ImageListBox
    {
        #region Fields
        private ScrollViewer _scrollViewer;
        #endregion

        #region DependencyProperties
        public static readonly DependencyProperty LeftNavigationProperty = DependencyProperty.Register(
            nameof(LeftNavigation), typeof(Visibility), typeof(ThumbnailListBox), new PropertyMetadata(Visibility.Collapsed));

        public Visibility LeftNavigation
        {
            get => (Visibility)GetValue(LeftNavigationProperty);
            private set => SetValue(LeftNavigationProperty, value);
        }

        public static readonly DependencyProperty RightNavigationProperty = DependencyProperty.Register(
            nameof(RightNavigation), typeof(Visibility), typeof(ThumbnailListBox), new PropertyMetadata(Visibility.Collapsed));

        public Visibility RightNavigation
        {
            get => (Visibility)GetValue(RightNavigationProperty);
            private set => SetValue(RightNavigationProperty, value);
        }

        public static readonly DependencyProperty NavigateCommandProperty = DependencyProperty.Register(nameof(NavigateCommand), typeof(ICommand), typeof(ThumbnailListBox), new PropertyMetadata(null));

        public ICommand NavigateCommand { get => (ICommand)GetValue(NavigateCommandProperty); set => SetValue(NavigateCommandProperty, value); }

        #endregion

        #region Commands
        private ICommand _scrollCommand;
        public ICommand ScrollCommand
            => _scrollCommand ??= new ViewCommand<string>(NavigateViewport);
        #endregion

        #region Constructors
        public ThumbnailListBox()
        {
            Loaded += OnLoaded;
            Unloaded += OnUnloaded;
        }
        #endregion

        #region Methods
        public override void OnApplyTemplate()
        {
            base.OnApplyTemplate();
            _scrollViewer = GetTemplateChild("ScrollViewer") as ScrollViewer;
            UpdateNavigation();
        }

        private void OnLoaded(object sender, RoutedEventArgs e)
        {
            LayoutUpdated -= OnLayoutUpdated;
            LayoutUpdated += OnLayoutUpdated;
            UpdateNavigation();
        }

        private void OnUnloaded(object sender, RoutedEventArgs e)
            => LayoutUpdated -= OnLayoutUpdated;

        private void OnLayoutUpdated(object sender, EventArgs e)
            => UpdateNavigation();

        private void UpdateNavigation()
        {
            // OpenSilver ScrollViewer는 sealed이므로 템플릿과 탐색 어댑터로 조합한다.
            // 가상화 호스트의 실제 스크롤 범위만 사용하며 선택이나 이미지 조회를 발생시키지 않는다.
            var scroll = _scrollViewer;
            var left = scroll != null && scroll.HorizontalOffset > 0.01
                ? Visibility.Visible : Visibility.Collapsed;
            var right = scroll != null && scroll.HorizontalOffset + 0.01 < scroll.ScrollableWidth
                ? Visibility.Visible : Visibility.Collapsed;

            if (LeftNavigation != left)
            {
                LeftNavigation = left;
            }

            if (RightNavigation != right)
            {
                RightNavigation = right;
            }
        }

        private void NavigateViewport(string direction)
        {
            var scroll = _scrollViewer;
            if (scroll == null)
            {
                return;
            }

            switch (direction)
            {
                case "first":
                    scroll.ScrollToHorizontalOffset(0);
                    break;
                case "last":
                    scroll.ScrollToHorizontalOffset(scroll.ScrollableWidth);
                    break;
                case "prev":
                    scroll.LineLeft();
                    break;
                case "next":
                    scroll.LineRight();
                    break;
            }

            UpdateNavigation();
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            var modifiers = Keyboard.Modifiers;
            bool ctrl = modifiers.HasFlag(ModifierKeys.Control);
            bool supported = e.Key == Key.Left || e.Key == Key.Right || e.Key == Key.Home || e.Key == Key.End || e.Key == Key.PageUp || e.Key == Key.PageDown || e.Key == Key.Enter || e.Key == Key.Escape || (ctrl && (e.Key == Key.A || e.Key == Key.Space));
            var request = (e.Key, modifiers, Math.Max(1, (int)(ActualWidth / 122)));
            if (supported && NavigateCommand?.CanExecute(request) == true)
            {
                NavigateCommand.Execute(request);
                e.Handled = true;
                return;
            }

            base.OnKeyDown(e);
        }
        #endregion
    }
}
