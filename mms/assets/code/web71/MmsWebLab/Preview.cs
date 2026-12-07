using System;
using System.Windows.Input;
using IndependentDemo.Desktop;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    // 66차 Preview의 메타데이터/실제 Map 분리를 유지한다.
    public sealed class Preview : NotifyPropertyChanged, IDisposable
    {
        #region Fields
        private readonly Func<WaferMapViewModel> _acquire;
        private readonly Action _release;
        private bool _disposed;
        #endregion

        #region Properties
        public PreviewMetadata Metadata
        {
            get;
        }

        public string Header => Metadata.Header;

        public string Description => string.Join(" / ", Metadata.Values) + $" / {Metadata.Key}";

        private WaferMapViewModel _source;
        public WaferMapViewModel Source
        {
            get => _source;
            private set => SetPropertyChanged(ref _source, value);
        }

        public ICommand OpenCommand
        {
            get;
        }
        #endregion

        #region Constructors
        public Preview(PreviewMetadata metadata, Func<WaferMapViewModel> acquire, Action release, ICommand openCommand)
        {
            Metadata = metadata;
            _acquire = acquire;
            _release = release;
            OpenCommand = openCommand;
        }
        #endregion

        #region Methods
        public void SetView()
        {
            if (!_disposed && Source == null)
            {
                Source = _acquire();
            }
        }

        public void ReleaseView()
        {
            if (Source == null)
            {
                return;
            }

            Source = null;
            _release();
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            ReleaseView();
        }
        #endregion
    }
}
