using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace IndependentDemo.Foundation
{
    // 등록 중에는 소유권만 관리한다. 실제 해제 콜백은 잠금 밖에서 실행한다.
    public sealed class OwnedSubscriptions : IDisposable
    {
        #region Fields
        private readonly object _gate = new object();
        private List<IDisposable> _resources = new List<IDisposable>();
        #endregion

        #region Methods
        public void Add(IDisposable resource)
        {
            ArgumentNullException.ThrowIfNull(resource);
            lock (_gate)
            {
                if (_resources != null)
                {
                    _resources.Add(resource);
                    return;
                }
            }
            // 이미 닫힌 소유자에게 늦게 전달된 자원은 즉시 해제한다.
            resource.Dispose();
        }

        public void Dispose()
        {
            List<IDisposable> resources;
            lock (_gate)
            {
                resources = _resources;
                _resources = null;
            }
            if (resources != null)
            {
                ResourceCleanup.DisposeAll(resources);
            }
        }
        #endregion
    }
}
