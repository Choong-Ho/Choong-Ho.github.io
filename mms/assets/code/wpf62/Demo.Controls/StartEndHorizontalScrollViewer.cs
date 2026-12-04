using System;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows;

namespace IndependentDemo.Controls
{
    public sealed class StartEndHorizontalScrollViewer : ScrollViewer
    {
        static StartEndHorizontalScrollViewer()
        {
            DefaultStyleKeyProperty.OverrideMetadata(typeof(StartEndHorizontalScrollViewer),
                new FrameworkPropertyMetadata(typeof(StartEndHorizontalScrollViewer)));
        }

        public static readonly RoutedCommand LeftCommand = new RoutedCommand(nameof(LeftCommand),
            typeof(StartEndHorizontalScrollViewer));
        public static readonly RoutedCommand LeftEndCommand = new RoutedCommand(nameof(LeftEndCommand),
            typeof(StartEndHorizontalScrollViewer));
        public static readonly RoutedCommand RightCommand = new RoutedCommand(nameof(RightCommand),
            typeof(StartEndHorizontalScrollViewer));
        public static readonly RoutedCommand RightEndCommand = new RoutedCommand(nameof(RightEndCommand),
            typeof(StartEndHorizontalScrollViewer));
        private static readonly DependencyPropertyKey CanMoveLeftKey =
            DependencyProperty.RegisterReadOnly(
                nameof(CanMoveLeft),
                typeof(bool),
                typeof(StartEndHorizontalScrollViewer),
                new PropertyMetadata(false));
        private static readonly DependencyPropertyKey CanMoveRightKey =
            DependencyProperty.RegisterReadOnly(
                nameof(CanMoveRight),
                typeof(bool),
                typeof(StartEndHorizontalScrollViewer),
                new PropertyMetadata(false));
        public static readonly DependencyProperty CanMoveLeftProperty = CanMoveLeftKey.DependencyProperty;
        public static readonly DependencyProperty CanMoveRightProperty = CanMoveRightKey.DependencyProperty;

        public bool CanMoveLeft => (bool)GetValue(CanMoveLeftProperty);

        public bool CanMoveRight => (bool)GetValue(CanMoveRightProperty);
        public bool IsScrollMoving { get; private set; }
        public StartEndHorizontalScrollViewer()
        {
            Bind(LeftCommand, LineLeft, () => CanMoveLeft);
            Bind(LeftEndCommand, ScrollToLeftEnd, () => CanMoveLeft);
            Bind(RightCommand, LineRight, () => CanMoveRight);
            Bind(RightEndCommand, ScrollToRightEnd, () => CanMoveRight);
            Loaded += (s, e) => UpdateEdges();
            SizeChanged += (s, e) => UpdateEdges();
        }

        private void Bind(RoutedCommand command, Action action, Func<bool> can)
        {
            CommandBindings.Add(new CommandBinding(
                command,
                (sender, args) =>
                {
                    IsScrollMoving = true;
                    action();
                    args.Handled = true;
                },
                (sender, args) =>
                {
                    args.CanExecute = can();
                    args.Handled = true;
                }));
        }

        protected override void OnScrollChanged(ScrollChangedEventArgs e)
        {
            base.OnScrollChanged(e);
            IsScrollMoving = false;
            UpdateEdges();
        }

        private void UpdateEdges()
        {
            bool canMoveLeft = HorizontalOffset > 0.01;
            bool canMoveRight = ScrollableWidth - HorizontalOffset > 0.01;

            // 이동 가능 상태가 달라졌을 때만 DP와 명령 상태를 갱신한다.
            if (canMoveLeft == CanMoveLeft && canMoveRight == CanMoveRight)
            {
                return;
            }

            SetValue(CanMoveLeftKey, canMoveLeft);
            SetValue(CanMoveRightKey, canMoveRight);
            CommandManager.InvalidateRequerySuggested();
        }
    }
}
