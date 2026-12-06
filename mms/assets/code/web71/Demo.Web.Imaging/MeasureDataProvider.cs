using System;
using System.Collections.Generic;
using System.Windows.Input;
using IndependentDemo.Core;

namespace IndependentDemo.Imaging
{
    // 업무 데이터의 수명과 화면 래퍼의 수명을 분리한다. 리스트가 접근한 항목만 생성한다.
    public sealed class MeasureDataProvider
    {
        #region Fields
        private AnalysisState _state;
        private ThumbnailImageStore _store;
        private Func<ICommand> _detailCommand;
        private Func<ICommand> _detailInput;
        private SparseWeakIndex<MeasureDataInfo> _realized;
        private readonly Dictionary<int, ThumbnailViewModel> _groups = new Dictionary<int, ThumbnailViewModel>();
        #endregion
        #region Constructors
        public MeasureDataProvider(AnalysisState state, ThumbnailImageStore store, Func<ICommand> detailCommand, Func<ICommand> detailInput)
        {
            _state = state;
            _store = store;
            _detailCommand = detailCommand;
            _detailInput = detailInput;
            _realized = new SparseWeakIndex<MeasureDataInfo>(state.Count);
        }
        #endregion
        #region Methods
        public int AllocatedSlots => _realized?.AllocatedSlots ?? 0;

        public void RegisterGroup(ThumbnailViewModel group) => _groups.Add(group.JobID, group);

        public bool TryGet(int id, out MeasureDataInfo item)
        {
            item = null;
            return _realized != null && _realized.TryGet(id, out item);
        }

        public MeasureDataInfo Get(Measurement row)
        {
            if (_realized == null)
            {
                // 해제된 목록의 지연된 바인딩은 새 래퍼나 Command를 만들지 않는다.
                return null;
            }

            if (TryGet(row.Id, out var item))
            {
                return item;
            }

            _groups.TryGetValue(row.JobID, out var group);
            item = new MeasureDataInfo(row, _store, _detailCommand(), _detailInput())
            {
                Owner = group,
                IsDataSelected = _state.IsSelected(row.Id),
                IsDataExcluded = _state.IsExcluded(row.Id),
                IsKeyboardTarget = group?.FocusId == row.Id
            };
            _realized.Set(row.Id, item);

            return item;
        }

        public void ApplySelection(SelectionDelta delta)
        {
            if (_realized == null)
            {
                return;
            }

            // 전체 선택/제외/복원은 실체화된 항목만 갱신하고 작은 변경은 ID로 바로 조회한다.
            if (delta.ExclusionsChanged || delta.Added.Count + delta.Removed.Count > _realized.AllocatedSlots)
            {
                _realized.VisitLive(SynchronizeItem);
                return;
            }

            List<Exception> errors = null;
            foreach (int id in delta.Removed)
            {
                if (TryGet(id, out var item))
                {
                    try { item.IsDataSelected = false; }
                    catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
                }
            }

            foreach (int id in delta.Added)
            {
                if (TryGet(id, out var item))
                {
                    try { item.IsDataSelected = true; }
                    catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
                }
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        private void SynchronizeItem(MeasureDataInfo item)
        {
            var state = _state;
            if (state == null)
            {
                return;
            }

            Exception first = null;
            try { item.IsDataSelected = state.IsSelected(item.Data.Id); }
            catch (Exception error) { first = error; }
            try { item.IsDataExcluded = state.IsExcluded(item.Data.Id); }
            catch (Exception error)
            {
                if (first != null)
                {
                    throw new AggregateException(first, error);
                }

                throw;
            }

            if (first != null)
            {
                System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(first).Throw();
            }
        }

        public void Release()
        {
            var realized = _realized;
            if (realized == null)
            {
                return;
            }

            _realized = null;
            try
            {
                realized.VisitLive(item => item.Detach());
            }
            finally
            {
                _groups.Clear();
                _detailCommand = null;
                _detailInput = null;
                _state = null;
                _store = null;
            }
        }
        #endregion
    }
}
