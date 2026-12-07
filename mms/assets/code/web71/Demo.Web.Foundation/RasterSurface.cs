using System;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;

namespace IndependentDemo.Foundation
{
    // 맵/차트는 편집 가능한 픽셀 버퍼를 소유하고, View에는 BitmapSource만 공개한다.
    // 합성 이미지의 일회성 버퍼는 게시 이후 캐시에 보존하지 않는다.
    public sealed class RasterSurface : IDisposable
    {
        #region Fields
        private BitmapImage _source = new BitmapImage();
        private int[] _pixels;
        #endregion

        #region Properties
        public int PixelWidth
        {
            get;
        }

        public int PixelHeight
        {
            get;
        }

        public int[] Pixels
        {
            get
            {
                if (_source == null)
                {
                    throw new ObjectDisposedException(nameof(RasterSurface));
                }
                return _pixels ??= new int[checked(PixelWidth * PixelHeight)];
            }
        }

        public bool HasPixels => _pixels != null;

        public int RetainedPixelBytes => (_pixels?.Length ?? 0) * sizeof(int);

        public BitmapSource Source => _source;

        public int PublishedEncodedBytes
        {
            get;
            private set;
        }
        #endregion

        #region Constructors
        public RasterSurface(int width, int height)
        {
            PixelWidth = width;
            PixelHeight = height;
            if (width <= 0 || height <= 0)
            {
                throw new ArgumentOutOfRangeException(nameof(width));
            }
            _ = checked(width * height);
        }
        #endregion

        #region Methods
        public void Publish()
        {
            PublishedEncodedBytes = SetPixels(_source ?? throw new ObjectDisposedException(nameof(RasterSurface)),
                _pixels ?? throw new InvalidOperationException("No editable pixels to publish."), PixelWidth, PixelHeight);
        }

        // 게시 이미지를 바꾸지 않는다. 다음 렌더 시 실제 픽셀을 다시 생성한다.
        public void DiscardPixels() => _pixels = null;

        public static BitmapSource CreateImage(int[] pixels, int width, int height)
        {
            var image = new BitmapImage();
            SetPixels(image, pixels, width, height);
            return image;
        }

        private static int SetPixels(BitmapImage image, int[] pixels, int width, int height)
        {
            using var encoded = PngRasterEncoder.Encode(pixels, width, height);
            // OpenSilver SetSource는 호출 중 자체 스트림으로 복사한다. 호출자 스트림은 즉시 해제한다.
            image.SetSource(encoded);
            return checked((int)encoded.Length);
        }

        public void Dispose()
        {
            var source = _source;
            _source = null;
            _pixels = null;
            PublishedEncodedBytes = 0;
            source?.SetSource((System.IO.Stream)null);
        }
        #endregion
    }
}
