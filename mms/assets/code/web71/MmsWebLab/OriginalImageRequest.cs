namespace IndependentDemo.Desktop
{
    // 독립 분석 모듈 간 요청에는 Report 범위 및 계측 식별자만 전달한다.
    internal sealed class OriginalImageRequest
    {
        #region Properties
        public string ParentGUID
        {
            get;
        }

        public int MeasurementId
        {
            get;
        }

        public int JobId
        {
            get;
        }
        #endregion

        #region Constructors
        public OriginalImageRequest(string parent, int measurementId, int jobId)
        {
            ParentGUID = parent;
            MeasurementId = measurementId;
            JobId = jobId;
        }
        #endregion
    }
}
