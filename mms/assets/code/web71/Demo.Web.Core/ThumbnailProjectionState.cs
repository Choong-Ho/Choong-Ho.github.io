using System.Collections.Generic;

namespace IndependentDemo.Core
{
    // A plan is computed from the current report state and committed only after
    // the view-model projection succeeds. A failed projection stays dirty.
    public sealed class ThumbnailProjectionState
    {
        #region Fields
        private bool _selectedOnly;
        private bool _dirty;

        #endregion

        #region Properties
        public bool LastExternalSelection
        {
            get;
            private set;
        }
        #endregion

        #region Methods
        public void Invalidate() => _dirty = true;

        public Plan Prepare(AnalysisState state, bool showSelectedOnly,
            bool externalSelection, int selectionCount, SelectionDelta delta)
        {
            LastExternalSelection = externalSelection;
            bool selectedOnly = showSelectedOnly && externalSelection && selectionCount != 0;
            bool rebuild = _dirty || selectedOnly != _selectedOnly ||
                delta.FilterChanged || delta.ExclusionsChanged;
            if (!rebuild && !selectedOnly) return null;

            HashSet<int> jobs = null;
            if (!rebuild)
            {
                jobs = new HashSet<int>();
                foreach (int id in delta.Added) jobs.Add(state.DetailRows[id].JobID);
                foreach (int id in delta.Removed) jobs.Add(state.DetailRows[id].JobID);
                if (jobs.Count == 0) return null;
            }

            bool restoreDefault = !selectedOnly && !state.Lot.HasValue &&
                !state.Die.HasValue && state.ExclusionCount == 0;
            _dirty = true;
            return new Plan(selectedOnly, jobs, restoreDefault);
        }

        public void Commit(Plan plan)
        {
            _selectedOnly = plan.SelectedOnly;
            _dirty = false;
        }

        #endregion

        public sealed class Plan
        {
            internal Plan(bool selectedOnly, IReadOnlySet<int> changedJobs, bool restoreDefault)
            {
                SelectedOnly = selectedOnly;
                ChangedJobs = changedJobs;
                RestoreDefault = restoreDefault;
            }

            public bool SelectedOnly
            {
                get;
            }
            public IReadOnlySet<int> ChangedJobs
            {
                get;
            }
            public bool RestoreDefault
            {
                get;
            }

            public bool Includes(AnalysisState state, Measurement row) =>
                !state.IsExcluded(row.Id) &&
                (SelectedOnly ? state.IsSelected(row.Id) : state.MatchesFilter(row));
        }
    }
}
