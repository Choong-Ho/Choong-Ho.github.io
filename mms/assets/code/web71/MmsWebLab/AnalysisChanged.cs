using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    public sealed class AnalysisChanged
    {
        #region Properties
        public string ParentGUID
        {
            get;
        }

        public string CurrentGUID
        {
            get;
        }

        public int SelectionCount
        {
            get;
        }

        public bool IsSelection
        {
            get;
        }

        public SelectionDelta Delta
        {
            get;
        }
        #endregion

        #region Constructors
        public AnalysisChanged(string parent, string source, int count, bool isSelection, SelectionDelta delta)
        {
            ParentGUID = parent;
            CurrentGUID = source;
            SelectionCount = count;
            IsSelection = isSelection;
            Delta = delta;
        }
        #endregion
    }
}
