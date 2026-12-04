using System.Windows.Controls.Primitives;
using System.Windows.Media;
using System.Windows;

namespace IndependentDemo.Controls
{
    /// <summary>
    /// 반복 입력은 WPF에 맡기고 아이콘과 표현 정책은 DP 및 템플릿으로 분리한다.
    /// 썸네일 탐색과 원본 이미지 창이 같은 컨트롤을 재사용한다.
    /// </summary>
    public sealed class PathRepeatButton : RepeatButton
    {
        static PathRepeatButton()
        {
            DefaultStyleKeyProperty.OverrideMetadata(
                typeof(PathRepeatButton),
                new FrameworkPropertyMetadata(typeof(PathRepeatButton)));
        }

        public static readonly DependencyProperty DataProperty =
            DependencyProperty.Register(
                nameof(Data),
                typeof(Geometry),
                typeof(PathRepeatButton),
                new PropertyMetadata(null));

        public Geometry Data
        {
            get => (Geometry)GetValue(DataProperty);
            set => SetValue(DataProperty, value);
        }

        public static readonly DependencyProperty PathColorProperty =
            DependencyProperty.Register(
                nameof(PathColor),
                typeof(Brush),
                typeof(PathRepeatButton),
                new PropertyMetadata(Brushes.Black));

        public Brush PathColor
        {
            get => (Brush)GetValue(PathColorProperty);
            set => SetValue(PathColorProperty, value);
        }

        public static readonly DependencyProperty MouseOverColorProperty =
            DependencyProperty.Register(
                nameof(MouseOverColor),
                typeof(Brush),
                typeof(PathRepeatButton),
                new PropertyMetadata(Brushes.LightGray));

        public Brush MouseOverColor
        {
            get => (Brush)GetValue(MouseOverColorProperty);
            set => SetValue(MouseOverColorProperty, value);
        }

        public static readonly DependencyProperty MousePressColorProperty =
            DependencyProperty.Register(
                nameof(MousePressColor),
                typeof(Brush),
                typeof(PathRepeatButton),
                new PropertyMetadata(Brushes.SlateGray));

        public Brush MousePressColor
        {
            get => (Brush)GetValue(MousePressColorProperty);
            set => SetValue(MousePressColorProperty, value);
        }

        public static readonly DependencyProperty PathBgOpacityProperty =
            DependencyProperty.Register(
                nameof(PathBgOpacity),
                typeof(double),
                typeof(PathRepeatButton),
                new PropertyMetadata(0.5d));

        public double PathBgOpacity
        {
            get => (double)GetValue(PathBgOpacityProperty);
            set => SetValue(PathBgOpacityProperty, value);
        }

        public static readonly DependencyProperty PathStretchProperty =
            DependencyProperty.Register(
                nameof(PathStretch),
                typeof(Stretch),
                typeof(PathRepeatButton),
                new PropertyMetadata(Stretch.Uniform));

        public Stretch PathStretch
        {
            get => (Stretch)GetValue(PathStretchProperty);
            set => SetValue(PathStretchProperty, value);
        }

        public static readonly DependencyProperty PathMarginProperty =
            DependencyProperty.Register(
                nameof(PathMargin),
                typeof(Thickness),
                typeof(PathRepeatButton),
                new PropertyMetadata(new Thickness(3)));

        public Thickness PathMargin
        {
            get => (Thickness)GetValue(PathMarginProperty);
            set => SetValue(PathMarginProperty, value);
        }
    }
}
