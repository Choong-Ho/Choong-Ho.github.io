using System;
using System.Collections.Generic;
using IndependentDemo.Core;
using IndependentDemo.Imaging;

namespace MmsWebLab
{
    // Report의 이미지 저장소를 빌리되 창 및 창 전용 VM은 이 서비스가 소유한다.
    internal sealed class OriginalImageService : IOriginalImageService
    {
        #region Fields
        private readonly ThumbnailImageStore _store;
        private readonly OwnedChildWindow _owner = new OwnedChildWindow();
        #endregion

        #region Constructors
        public OriginalImageService(ThumbnailImageStore store)
        {
            _store = store;
        }
        #endregion

        #region Methods
        public void Show(string parent, List<Measurement> rows, int index)
        {
            _owner.Close();
            var model = new OriginalImageViewModel(parent, rows, index, _store);
            OriginalImageWindow window;
            try
            {
                window = new OriginalImageWindow
                {
                    DataContext = model
                };
            }
            catch (Exception error)
            {
                try { model.Dispose(); }
                catch (Exception cleanup) { throw new AggregateException(error, cleanup); }
                throw;
            }

            _owner.Show(window, model, window.DetachInput);
            model.Initialize();
        }

        public void Dispose()
        {
            _owner.Dispose();
        }
        #endregion
    }
}
