using System.Collections.Generic;

namespace IndependentDemo.Desktop
{
    public sealed class AnalysisChanged
    {
        public AnalysisChanged(string parent, string source, int[] selectedIds, bool isSelection)
        {
            ParentGUID = parent;
            CurrentGUID = source;
            // 발행자가 준비한 배열을 전달받아 읽기 전용 계약으로 사용한다.
            SelectedIds = selectedIds;
            IsSelection = isSelection;
        }

        public IReadOnlyList<int> SelectedIds { get; }

        public bool IsSelection { get; }

        public string ParentGUID { get; }

        public string CurrentGUID { get; }
    }
}
