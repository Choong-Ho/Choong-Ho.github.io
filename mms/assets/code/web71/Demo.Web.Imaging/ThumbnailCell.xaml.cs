using IndependentDemo.Core;
using System;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Input;
using IndependentDemo.Imaging;

namespace MmsWebLab
{
    public partial class ThumbnailCell : UserControl
    {
        #region Fields
        private CancellationTokenSource _pending;
        private bool _loaded;
        private MeasureDataInfo _attached;
        #endregion

        #region Properties
        public static readonly DependencyProperty ItemProperty = DependencyProperty.Register(nameof(Item), typeof(MeasureDataInfo), typeof(ThumbnailCell), new PropertyMetadata(null, ItemChanged));

        public static readonly DependencyProperty ImageInputCommandProperty =
            DependencyProperty.Register(nameof(ImageInputCommand), typeof(ICommand),
                typeof(ThumbnailCell), new PropertyMetadata(null));

        public ICommand ImageInputCommand
        {
            get => (ICommand)GetValue(ImageInputCommandProperty);
            set => SetValue(ImageInputCommandProperty, value);
        }

        public MeasureDataInfo Item
        {
            get => (MeasureDataInfo)GetValue(ItemProperty);
            set => SetValue(ItemProperty, value);
        }
        #endregion

        #region Constructors
        public ThumbnailCell()
        {
            InitializeComponent();
            VisualLifetimeProbe.Track("ThumbnailCell", this);
            VisualLifetimeProbe.Track("ThumbnailImage", Picture);
            Loaded += OnLoaded;
            Unloaded += OnUnloaded;
        }
        #endregion

        #region Methods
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

        private static void ItemChanged(DependencyObject source, DependencyPropertyChangedEventArgs args)
        {
            var cell = (ThumbnailCell)source;
            BrowserAccessibility.SetName(cell, cell.Item?.ImageName ?? string.Empty);
            cell.Refresh();
        }

        private void Release()
        {
            CancelRequest();
            Picture.Source = null;
            if (_attached != null)
            {
                _attached.ImageModeChanged -= Reload;
                _attached.Release();
                _attached = null;
            }
        }

        private void CancelRequest()
        {
            var request = _pending;
            _pending = null;
            request?.Cancel();
        }

        private void Refresh()
        {
            if (ReferenceEquals(_attached, Item) && _loaded)
            {
                return;
            }

            Release();
            if (!_loaded || Item == null)
            {
                return;
            }

            _attached = Item;
            _attached.Realize();
            _attached.ImageModeChanged += Reload;
            Reload();
        }

        private void Reload()
        {
            CancelRequest();
            if (!_loaded || _attached == null)
            {
                Picture.Source = null;
                return;
            }

            Picture.Source = _attached.Placeholder;
            var request = _pending = new CancellationTokenSource();
            _ = LoadAsync(_attached, request);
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
            catch (OperationCanceledException) when (request.IsCancellationRequested)
            {
                // 컨테이너가 재활용되었거나 화면에서 제거된 경우이다.
            }
            catch (Exception error)
            {
                // fire-and-forget 조회의 오류는 이 경계에서 관찰한다.
                Console.Error.WriteLine(error);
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

        // UI input adapter only. The XAML-bound command owns selection and original lookup.
        private void OnImagePointerDown(object sender, MouseButtonEventArgs e)
        {
            var item = Item;
            var command = ImageInputCommand;
            if (!_loaded || item == null || command == null)
            {
                return;
            }

            var list = FindList();
            if (list == null)
            {
                return;
            }

            list.Focus();
            var modifiers = SelectionModifiers.None;
            var keys = Keyboard.Modifiers;
            if ((keys & ModifierKeys.Control) != 0) modifiers |= SelectionModifiers.Toggle;
            if ((keys & ModifierKeys.Shift) != 0) modifiers |= SelectionModifiers.Extend;
            var request = (item, modifiers, list.RegisterPointer(item.Data.Id, modifiers, e));
            if (command.CanExecute(request)) command.Execute(request);
        }

        private ThumbnailListBox FindList()
        {
            DependencyObject ancestor = this;
            while ((ancestor = VisualTreeHelper.GetParent(ancestor)) != null)
            {
                if (ancestor is ThumbnailListBox list) return list;
            }
            return null;
        }
        #endregion
    }
}
