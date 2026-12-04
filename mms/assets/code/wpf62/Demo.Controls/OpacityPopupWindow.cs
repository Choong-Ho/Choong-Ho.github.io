using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Shell;
using System.Windows;

namespace IndependentDemo.Controls
{
    // 공통 창의 표현과 이동·복원·닫기 동작을 업무별 Popup ViewModel에서 분리한다.
    // 원본의 사용자 정의 템플릿 계약을 계승하되 시스템 창 동작은 WindowChrome에 맡긴다.
    public class OpacityPopupWindow : Window
    {
        public static readonly DependencyProperty ContentBackgroundProperty =
            DependencyProperty.Register(
                nameof(ContentBackground),
                typeof(Brush),
                typeof(OpacityPopupWindow),
                new PropertyMetadata(Brushes.Silver));

        static OpacityPopupWindow()
        {
            DefaultStyleKeyProperty.OverrideMetadata(
                typeof(OpacityPopupWindow),
                new FrameworkPropertyMetadata(typeof(OpacityPopupWindow)));
        }

        public OpacityPopupWindow()
        {
            WindowStyle = WindowStyle.None;
            WindowStartupLocation = WindowStartupLocation.CenterOwner;
            WindowChrome.SetWindowChrome(this, new WindowChrome
            {
                CaptionHeight = 34,
                ResizeBorderThickness = new Thickness(6),
                GlassFrameThickness = new Thickness(0),
                CornerRadius = new CornerRadius(0),
                UseAeroCaptionButtons = false
            });

            // RoutedCommand를 창의 공통 계약으로 제공한다. 템플릿을 다시 적용해도
            // 버튼마다 이벤트 핸들러를 중복 등록하거나 업무 모델에 전달할 필요가 없다.
            CommandBindings.Add(new CommandBinding(SystemCommands.CloseWindowCommand,
                (sender, args) => SystemCommands.CloseWindow(this)));
            CommandBindings.Add(new CommandBinding(SystemCommands.RestoreWindowCommand,
                (sender, args) => SystemCommands.RestoreWindow(this),
                (sender, args) => args.CanExecute = WindowState != WindowState.Normal));
        }

        public Brush ContentBackground
        {
            get => (Brush)GetValue(ContentBackgroundProperty);
            set => SetValue(ContentBackgroundProperty, value);
        }
    }
}
