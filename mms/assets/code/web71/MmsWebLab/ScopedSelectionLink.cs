using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    // 메시지 연결은 포함 관계로 재사용한다. 서로 다른 Item과 Tab 계약을 억지로 상속시키지 않는다.
    internal sealed class ScopedSelectionLink : IDisposable
    {
        #region Fields
        private readonly string _parent;
        private readonly string _current;
        private IDisposable _subscription;
        private ReportMessageBus _bus;
        private bool _disposed;
        #endregion

        #region Events
        public event Action<AnalysisChanged> Received;

        public event Action Changed;
        #endregion

        #region Constructors
        public ScopedSelectionLink(string parent, string current, ReportMessageBus bus)
        {
            _parent = parent;
            _current = current;
            _bus = bus ?? throw new ArgumentNullException(nameof(bus));
            _subscription = _bus.Subscribe<AnalysisChanged>(message =>
            {
                if (_disposed || message.ParentGUID != _parent || message.CurrentGUID == _current)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => Receive(message),
                    () => ResourceCleanup.RunNotifications(Changed));
            });
        }
        #endregion

        #region Methods
        private void Receive(AnalysisChanged message)
        {
            List<Exception> errors = null;
            foreach (var handler in Delegate.EnumerateInvocationList(Received))
            {
                try
                {
                    handler(message);
                }
                catch (Exception error)
                {
                    (errors ??= new List<Exception>()).Add(error);
                }
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        private void SendSelection(SelectionRequest request)
        {
            var bus = _bus;
            ResourceCleanup.RunAll(
                () => bus.SendMessage(request),
                () => ResourceCleanup.RunNotifications(Changed));
        }

        public void Select(int[] ids, bool toggle, int? jobId = null)
        {
            if (_disposed)
            {
                return;
            }

            // 선택 메시지는 한 번 발행하고 수신 모듈은 자신에게 필요한 표시 상태만 변경한다.
            SendSelection(new SelectionRequest(_parent, _current, ids, toggle, jobId));
        }

        public void SelectOrderedRange(MeasurementOrder order, int first, int last, bool toggle)
        {
            if (_disposed)
            {
                return;
            }

            SendSelection(new SelectionRequest(_parent, _current, order, first, last, toggle));
        }

        public void SelectEntireReport()
        {
            if (_disposed)
            {
                return;
            }

            SendSelection(new SelectionRequest(_parent, _current, Array.Empty<int>(), false, entireReport: true));
        }

        public void RequestOriginal(int id, int jobId)
        {
            if (!_disposed)
            {
                _bus.SendMessage(new OriginalImageRequest(_parent, id, jobId));
            }
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            var subscription = _subscription;
            _subscription = null;
            _bus = null;
            Changed = null;
            Received = null;
            subscription.Dispose();
        }
        #endregion
    }
}
