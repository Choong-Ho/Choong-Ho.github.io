using System;
using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    /// <summary>Report-scoped selection policy, independent of bus and ViewModel lifetime.</summary>
    public sealed class ReportSelectionRouter
    {
        #region Fields
        private readonly AnalysisState _state;
        private readonly string _parent, _wafer, _die, _chart, _detail, _thumbnail;
        private readonly Func<bool> _analysisReady;
        private readonly Func<bool> _isClosed;
        private readonly Func<int, Predicate<int>> _thumbnailScope;

        #endregion

        #region Constructors
        public ReportSelectionRouter(AnalysisState state, string parent,
            string wafer, string die, string chart, string detail, string thumbnail,
            Func<bool> analysisReady, Func<int, Predicate<int>> thumbnailScope, Func<bool> isClosed = null)
        {
            _state = state;
            _parent = parent;
            _wafer = wafer;
            _die = die;
            _chart = chart;
            _detail = detail;
            _thumbnail = thumbnail;
            _analysisReady = analysisReady;
            _isClosed = isClosed;
            _thumbnailScope = thumbnailScope;
        }

        #endregion

        #region Properties
        public string CurrentSender
        {
            get;
            private set;
        }
        #endregion

        #region Methods
        public bool Route(SelectionRequest message)
        {
            if (_isClosed?.Invoke() == true || message == null || message.ParentGUID != _parent) return false;
            string sender = message.CurrentGUID;
            if (sender != _wafer && sender != _die && sender != _chart &&
                sender != _detail && sender != _thumbnail) return false;
            if (!_analysisReady() && (sender == _wafer || sender == _die || sender == _chart))
                return false;
            if ((message.EntireReport || message.Order != null) && sender != _detail)
                return false;

            // The state owns the transaction. A request received while
            // publishing is accepted now and applied in FIFO order later.
            // Its sender is installed at execution, not admission.
            _state.ExecuteChange(() => ApplyRequest(message, sender));
            return true;
        }

        private void ApplyRequest(SelectionRequest message, string sender)
        {
            // Admission can precede a reentrant Report close. Revalidate
            // the owner when the deferred state transaction actually runs.
            if (_isClosed?.Invoke() == true)
            {
                return;
            }

            if (!_analysisReady() && (sender == _wafer || sender == _die || sender == _chart))
            {
                return;
            }

            string previous = CurrentSender;
            CurrentSender = sender;
            try
            {
                if (message.EntireReport)
                    _state.SelectAll(entireReport: true);
                else if (message.Order != null)
                    _state.SelectOrderedRange(message.Order, message.First, message.Last, message.Toggle);
                else
                    _state.Select(message.Ids, message.Toggle, GetSelectionScope(message));
            }
            finally
            {
                CurrentSender = previous;
            }
        }

        private Predicate<int> GetSelectionScope(SelectionRequest message)
        {
            if (message.CurrentGUID == _thumbnail && message.JobId.HasValue)
                return _thumbnailScope(message.JobId.Value);
            if (message.CurrentGUID == _detail) return _ => true;
            if (message.CurrentGUID == _wafer)
                return id => !_state.Lot.HasValue || _state.DetailRows[id].Lot == _state.Lot.Value;
            if (message.CurrentGUID == _die)
                return id => (!_state.Lot.HasValue || _state.DetailRows[id].Lot == _state.Lot.Value)
                    && _state.DetailRows[id].Die == (_state.Die ?? 0);
            return _state.InFilter;
        }
        #endregion
    }
}
