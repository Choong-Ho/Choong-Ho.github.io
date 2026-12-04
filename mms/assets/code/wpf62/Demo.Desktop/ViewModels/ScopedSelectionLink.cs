using System;
using System.Reactive.Linq;
using ReactiveUI;

namespace IndependentDemo.Desktop
{
    // 메시지 연결은 포함 관계로 재사용한다. 서로 다른 Item과 Tab 계약을 억지로 상속시키지 않는다.
    internal sealed class ScopedSelectionLink : IDisposable
    {
        #region Fields
        private readonly string _parent;
        private readonly string _current;
        private readonly bool _rebuildProjection;
        private readonly IDisposable _subscription;
        private bool _disposed;
        #endregion

        #region Events
        public event Action<AnalysisChanged> Received;

        public event Action Changed;
        #endregion

        #region Constructors
        public ScopedSelectionLink(string parent, string current, bool rebuildProjection)
        {
            _parent = parent;
            _current = current;
            _rebuildProjection = rebuildProjection;
            _subscription = MessageBus.Current.Listen<AnalysisChanged>()
                .Where(x => x.ParentGUID == _parent && x.CurrentGUID != _current)
            .Subscribe(message =>
            {
                Received?.Invoke(message);
                Changed?.Invoke();
            });
        }
        #endregion

        #region Methods
        public void Select(int[] ids, bool toggle, int? jobId = null)
        {
            if (_disposed)
            {
                return;
            }

            // 선택 메시지는 한 번 발행하고 수신 모듈은 자신에게 필요한 표시 상태만 변경한다.
            MessageBus.Current.SendMessage(new SelectionRequest(_parent, _current, ids, toggle,
                _rebuildProjection, jobId));
            Changed?.Invoke();
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            _subscription.Dispose();
            Changed = null;
            Received = null;
        }
        #endregion
    }
}
