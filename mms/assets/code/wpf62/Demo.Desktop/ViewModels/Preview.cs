using System;
using IndependentDemo.Core;
using IndependentDemo.Foundation;
using IndependentDemo.Visualization;

namespace IndependentDemo.Desktop
{
    public sealed class Preview : NotifyPropertyChanged, IDisposable
    {
        #region Properties
        public PreviewMetadata Metadata { get; }

        public string Header => Metadata.Header;

        private WaferMapViewModel _source;
        public WaferMapViewModel Source
        {
            get => _source;
            private set => SetPropertyChanged(ref _source, value);
        }
        #endregion

        #region Constructors
        public Preview(PreviewMetadata data)
        {
            Metadata = data;
        }
        #endregion

        #region Methods
        // 메타데이터 목록을 만들 때가 아니라 표시 컨테이너가 준비될 때 실행한다.
        public bool SetView()
        {
            if (Source != null)
            {
                return false;
            }

            var map = new WaferMapViewModel();
            try
            {
                map.InitializePreview(new AnalysisState(Metadata.Count, Metadata.Seed), 0);
                Source = map;
            }
            catch
            {
                map.Dispose();
                throw;
            }
            return true;
        }

        public void Dispose()
        {
            Source?.Dispose();
            Source = null;
        }
        #endregion
    }
}
