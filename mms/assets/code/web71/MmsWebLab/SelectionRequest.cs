using System.Collections.Generic;

namespace IndependentDemo.Desktop
{
    public sealed class SelectionRequest
    {
        public SelectionRequest(string parent, string source, int[] ids, bool toggle, bool rebuildProjection, int? jobId = null)
        {
            ParentGUID = parent;
            CurrentGUID = source;
            // 발행자가 준비한 배열을 전달받아 읽기 전용 계약으로 사용한다.
            Ids = ids;
            Toggle = toggle;
            RebuildProjection = rebuildProjection;
            JobId = jobId;
        }

        public string ParentGUID { get; }

        public string CurrentGUID { get; }

        public IReadOnlyList<int> Ids { get; }

        public bool Toggle { get; }

        public bool RebuildProjection { get; }

        public int? JobId { get; }
    }
}
