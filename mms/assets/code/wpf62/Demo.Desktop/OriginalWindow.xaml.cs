using System;
using IndependentDemo.Controls;

namespace IndependentDemo.Desktop
{
    // 창의 실제 종료 시에만 모델의 수명을 해제한다.
    public sealed partial class OriginalWindow : OpacityPopupWindow
    {
        #region Fields
        private readonly OriginalImagePopupViewModel _model;
        #endregion

        #region Constructors
        public OriginalWindow(OriginalImagePopupViewModel model)
        {
            _model = model;
            InitializeComponent();
            DataContext = model;
        }
        #endregion

        #region Methods
        protected override void OnClosed(EventArgs e)
        {
            DataContext = null;
            try
            {
                _model.Dispose();
            }
            finally
            {
                base.OnClosed(e);
            }
        }
        #endregion
    }
}
