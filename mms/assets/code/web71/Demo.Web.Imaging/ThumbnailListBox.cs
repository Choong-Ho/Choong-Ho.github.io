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
        public static readonly DependencyProperty NavigateCommandProperty = DependencyProperty.Register(nameof(NavigateCommand), typeof(ICommand), typeof(ThumbnailListBox), new PropertyMetadata(null));

        public ICommand NavigateCommand { get => (ICommand)GetValue(NavigateCommandProperty); set => SetValue(NavigateCommandProperty, value); }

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
    }
}
