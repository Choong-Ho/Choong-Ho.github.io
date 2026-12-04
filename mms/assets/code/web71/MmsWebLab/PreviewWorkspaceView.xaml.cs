using System;
using System.Windows;
using System.Windows.Controls;

namespace MmsWebLab
{
    public partial class PreviewWorkspaceView : UserControl
    {
        #region Constructors
        public PreviewWorkspaceView()
        {
            InitializeComponent();
            PreviewList.SizeChanged += OnPreviewSizeChanged;
            Loaded += OnLoaded;
        }
        #endregion

        #region Methods
        private void OnLoaded(object sender, RoutedEventArgs e)
            => ResizePreview();

        private void OnPreviewSizeChanged(object sender, SizeChangedEventArgs e)
            => ResizePreview();

        private void ResizePreview()
        {
            if (DataContext is LotVariablePreviewModel model)
            {
                // 스크롤바 및 테두리 폭을 제외한 실제 배치 가능 폭을 전달한다.
                model.ResizeViewport(Math.Max(0, PreviewList.ActualWidth - 24));
            }
        }
        #endregion
    }
}
