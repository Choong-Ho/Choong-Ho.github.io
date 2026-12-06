using System.Windows.Media.Imaging;

namespace IndependentDemo.Imaging
{
    public enum ImageFetchStatus
    {
        Loaded,
        Missing,
        Unavailable
    }

    public readonly struct ImageFetchResult
    {
        public BitmapSource Image
        {
            get;
        }

        public ImageFetchStatus Status
        {
            get;
        }

        public long EstimatedDecodedBytes
        {
            get;
        }

        public ImageFetchResult(BitmapSource image, ImageFetchStatus status, long estimatedDecodedBytes = 0)
        {
            Image = image;
            Status = status;
            EstimatedDecodedBytes = estimatedDecodedBytes;
        }
    }
}
