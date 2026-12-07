using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Controls.Primitives;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 브라우저용 입력 어댑터: 키보드/포커스는 컨트롤, 모델 범위 선택은 66차 ThumbnailViewModel.
    public sealed class ThumbnailListBox : ImageListBox
    {
        #region Fields
        private ScrollViewer _scrollViewer;
        private readonly PointerClickSequence _pointer = new PointerClickSequence();

        public static bool TracePointerInput
        {
            get;
            set;
        }
        private ButtonBase _first, _previous, _next, _last;
        private bool _pointerInside;
        private bool _keyboardInside;
        private bool _touchDevice;
        #endregion

        #region DependencyProperties
        public static readonly DependencyProperty LeftNavigationProperty = DependencyProperty.Register(nameof(LeftNavigation), typeof(Visibility), typeof(ThumbnailListBox), new PropertyMetadata(Visibility.Collapsed));

        public Visibility LeftNavigation
        {
            get => (Visibility)GetValue(LeftNavigationProperty);
            private set => SetValue(LeftNavigationProperty, value);
        }

        public static readonly DependencyProperty RightNavigationProperty = DependencyProperty.Register(nameof(RightNavigation), typeof(Visibility), typeof(ThumbnailListBox), new PropertyMetadata(Visibility.Collapsed));

        public Visibility RightNavigation
        {
            get => (Visibility)GetValue(RightNavigationProperty);
            private set => SetValue(RightNavigationProperty, value);
        }

        public static readonly DependencyProperty NavigateCommandProperty = DependencyProperty.Register(nameof(NavigateCommand), typeof(ICommand), typeof(ThumbnailListBox), new PropertyMetadata(null));

        public ICommand NavigateCommand
        {
            get => (ICommand)GetValue(NavigateCommandProperty);
            set => SetValue(NavigateCommandProperty, value);
        }
        #endregion

        #region Constructors
        public ThumbnailListBox()
        {
            VisualLifetimeProbe.Track("ThumbnailListBox", this);
            Loaded += OnLoaded;
            Unloaded += OnUnloaded;
            MouseEnter += (sender, args) => { _pointerInside = true; UpdateNavigation(); };
            MouseLeave += (sender, args) => { _pointerInside = false; UpdateNavigation(); };
            GotFocus += (sender, args) => { _keyboardInside = true; UpdateNavigation(); };
            LostFocus += (sender, args) => { _keyboardInside = false; UpdateNavigation(); };
        }
        #endregion

        #region Methods
        public override void OnApplyTemplate()
        {
            _pointer.Reset();
            DetachNavigation();
            base.OnApplyTemplate();
            AttachNavigation();
            UpdateNavigation();
        }

        private void AttachNavigation()
        {
            DetachNavigation();
            _scrollViewer = GetTemplateChild("ScrollViewer") as ScrollViewer;
            _first = GetTemplateChild("PART_ScrollFirst") as ButtonBase;
            _previous = GetTemplateChild("PART_ScrollPrevious") as ButtonBase;
            _next = GetTemplateChild("PART_ScrollNext") as ButtonBase;
            _last = GetTemplateChild("PART_ScrollLast") as ButtonBase;
            if (_first != null) _first.Click += FirstClick;
            if (_previous != null) _previous.Click += PreviousClick;
            if (_next != null) _next.Click += NextClick;
            if (_last != null) _last.Click += LastClick;
        }

        private void DetachNavigation()
        {
            if (_first != null) _first.Click -= FirstClick;
            if (_previous != null) _previous.Click -= PreviousClick;
            if (_next != null) _next.Click -= NextClick;
            if (_last != null) _last.Click -= LastClick;
            _first = _previous = _next = _last = null;
            _scrollViewer = null;
        }

        private void FirstClick(object sender, RoutedEventArgs e) => ScrollFirst();

        private void PreviousClick(object sender, RoutedEventArgs e) => ScrollPrevious();

        private void NextClick(object sender, RoutedEventArgs e) => ScrollNext();

        private void LastClick(object sender, RoutedEventArgs e) => ScrollLast();

        private void OnLoaded(object sender, RoutedEventArgs e)
        {
            _touchDevice = OpenSilver.Interop.ExecuteJavaScriptGetResult<bool>("window.matchMedia('(hover: none)').matches");
            AttachNavigation();
            LayoutUpdated -= OnLayoutUpdated;
            LayoutUpdated += OnLayoutUpdated;
            UpdateNavigation();
        }

        private void OnUnloaded(object sender, RoutedEventArgs e)
        {
            LayoutUpdated -= OnLayoutUpdated;
            DetachNavigation();
            _pointer.Reset();
            _pointerInside = false;
            _keyboardInside = false;
        }

        internal int RegisterPointer(int id, SelectionModifiers modifiers, MouseButtonEventArgs e)
        {
            // The browser adapter exposes event ordering only, no input content.
            // Selection, double-click recognition and commands remain in C#.
            long serial = (long)OpenSilver.Interop.ExecuteJavaScriptGetResult<double>(
                "window.__mmsInputSequence || 0");
            int count = _pointer.Register(id, modifiers, e.ClickCount, serial);
            if (TracePointerInput)
            {
                Console.WriteLine($"INPUT103_POINTER id={id} native={e.ClickCount} normalized={count} modifiers={modifiers} serial={serial}");
            }
            return count;
        }

        private void OnLayoutUpdated(object sender, EventArgs e) => UpdateNavigation();

        private void UpdateNavigation()
        {
            // OpenSilver ScrollViewer는 sealed이므로 템플릿과 탐색 어댑터로 조합한다.
            // 가상화 호스트의 실제 스크롤 범위만 사용하며 선택이나 이미지 조회를 발생시키지 않는다.
            var scroll = _scrollViewer;
            bool show = _pointerInside || _keyboardInside || _touchDevice;
            var left = show && scroll != null && scroll.HorizontalOffset > 0.01 ? Visibility.Visible : Visibility.Collapsed;
            var right = show && scroll != null && scroll.HorizontalOffset + 0.01 < scroll.ScrollableWidth ? Visibility.Visible : Visibility.Collapsed;
            if (LeftNavigation != left)
            {
                LeftNavigation = left;
            }

            if (RightNavigation != right)
            {
                RightNavigation = right;
            }
        }

        public void ScrollFirst()
        {
            _scrollViewer?.ScrollToHorizontalOffset(0);
        }

        public void ScrollLast()
        {
            if (_scrollViewer != null)
            {
                _scrollViewer.ScrollToHorizontalOffset(_scrollViewer.ScrollableWidth);
            }
        }

        public void ScrollPrevious()
        {
            _scrollViewer?.LineLeft();
        }

        public void ScrollNext()
        {
            _scrollViewer?.LineRight();
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            // Even a non-navigation key interrupts a pointer double-click sequence.
            _pointer.Reset();
            if (TracePointerInput) Console.WriteLine($"INPUT103_KEY {e.Key}");
            var keys = Keyboard.Modifiers;
            bool ctrl = keys.HasFlag(ModifierKeys.Control);
            var modifiers = ctrl ? SelectionModifiers.Toggle : SelectionModifiers.None;
            if (keys.HasFlag(ModifierKeys.Shift))
            {
                modifiers |= SelectionModifiers.Extend;
            }

            ListNavigation? action = e.Key switch
            {
                Key.Left => ListNavigation.Previous,
                Key.Right => ListNavigation.Next,
                Key.Home => ListNavigation.First,
                Key.End => ListNavigation.Last,
                Key.PageUp => ListNavigation.PagePrevious,
                Key.PageDown => ListNavigation.PageNext,
                Key.Enter => ListNavigation.OpenOriginal,
                Key.Escape => ListNavigation.Clear,
                Key.A when ctrl => ListNavigation.SelectAll,
                Key.Space when ctrl => ListNavigation.ToggleFocused,
                _ => null
            };
            if (action.HasValue)
            {
                var request = (action.Value, modifiers, Math.Max(1, (int)(ActualWidth / 122)));
                if (NavigateCommand?.CanExecute(request) == true)
                {
                    NavigateCommand.Execute(request);
                    e.Handled = true;
                    return;
                }
            }

            base.OnKeyDown(e);
        }
        #endregion
    }
}
