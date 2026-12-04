using System;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using IndependentDemo.Imaging;

namespace MmsWebLab
{
    public partial class ThumbnailCell : UserControl
    {
        private CancellationTokenSource _pending;
        private bool _loaded;
        private MeasureDataInfo _attached;
        public static readonly DependencyProperty ItemProperty = DependencyProperty.Register(nameof(Item), typeof(MeasureDataInfo), typeof(ThumbnailCell), new PropertyMetadata(null, ItemChanged));

        public MeasureDataInfo Item { get => (MeasureDataInfo)GetValue(ItemProperty); set => SetValue(ItemProperty, value); }

#region Commands
        private ICommand _focusListCommand;
        public ICommand FocusListCommand => _focusListCommand ??= new ViewCommand<MouseButtonEventArgs>(FocusList);
#endregion
        public ThumbnailCell()
        {
            InitializeComponent();
            Loaded += OnLoaded;
            Unloaded += OnUnloaded;
        }

        private void OnLoaded(object sender, RoutedEventArgs args)
        {
            _loaded = true;
            Refresh();
        }

        private void OnUnloaded(object sender, RoutedEventArgs args)
        {
            _loaded = false;
            Release();
        }

        private static void ItemChanged(DependencyObject source, DependencyPropertyChangedEventArgs args) => ((ThumbnailCell)source).Refresh();

        private void Release()
        {
            if (_attached != null)
            {
                _attached.ImageModeChanged -= Refresh;
                _attached.Release();
                _attached = null;
            }

            _pending?.Cancel();
            _pending = null;
            Picture.Source = null;
        }

        private void Refresh()
        {
            Release();
            if (!_loaded || Item == null)
            {
                return;
            }

            _attached = Item;
            _attached.Realize();
            _attached.ImageModeChanged += Refresh;
            Picture.Source = Item.Placeholder;
            var request = _pending = new CancellationTokenSource();
            _ = LoadAsync(Item, request);
        }

        private async Task LoadAsync(MeasureDataInfo item, CancellationTokenSource request)
        {
            try
            {
                var image = await item.GetImageAsync(item.ImageSize, request.Token);
                // Recycling으로 DataContext가 바뀐 경우 이전 요청의 결과를 표시하지 않는다.
                if (_loaded && ReferenceEquals(Item, item) && ReferenceEquals(_pending, request))
                {
                    Picture.Source = image;
                }
            }
            catch (OperationCanceledException)when (request.IsCancellationRequested)
            {
            // 컨테이너가 재활용되었거나 화면에서 제거된 경우이다.
            }
            finally
            {
                if (ReferenceEquals(_pending, request))
                {
                    _pending = null;
                }

                request.Dispose();
            }
        }

        // 이 명령은 포커스만 이동한다. 선택과 원본 조회는 XAML에서 소유 ViewModel에 연결한다.
        private void FocusList(MouseButtonEventArgs args)
        {
            DependencyObject ancestor = this;
            while ((ancestor = VisualTreeHelper.GetParent(ancestor)) != null)
            {
                if (ancestor is ThumbnailListBox list)
                {
                    list.Focus();
                    break;
                }
            }
        }
    }
}
