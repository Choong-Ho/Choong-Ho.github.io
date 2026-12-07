using System.Windows;
using System.Windows.Controls;

namespace MmsWebLab
{
    // 공통 탭 컨테이너는 업무 세션을 참조하지 않는다.
    public sealed class CachedTabItem : TabItem
    {
        #region DependencyProperties
        public static readonly DependencyProperty IndexProperty = DependencyProperty.Register(nameof(Index), typeof(int), typeof(CachedTabItem), new PropertyMetadata(-1));

        public int Index
        {
            get => (int)GetValue(IndexProperty);
            set => SetValue(IndexProperty, value);
        }

        public static readonly DependencyProperty FirstTabProperty = DependencyProperty.Register(nameof(FirstTab), typeof(bool), typeof(CachedTabItem), new PropertyMetadata(false));

        public bool FirstTab
        {
            get => (bool)GetValue(FirstTabProperty);
            set => SetValue(FirstTabProperty, value);
        }

        public static readonly DependencyProperty IsButtonVisibleProperty = DependencyProperty.Register(nameof(IsButtonVisible), typeof(bool), typeof(CachedTabItem), new PropertyMetadata(true));

        public bool IsButtonVisible
        {
            get => (bool)GetValue(IsButtonVisibleProperty);
            set => SetValue(IsButtonVisibleProperty, value);
        }
        #endregion

        #region Constructors
        public CachedTabItem()
        {
            DefaultStyleKey = typeof(TabItem);
        }
        #endregion
    }
}
