using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using System.Threading.Tasks;
using System.Threading;

namespace IndependentDemo.Core
{
    // 워크스페이스 변경은 UI 스레드에서 수행하고 비동기 작업의 수명은 각 탭이 관리한다.
    public interface ITabSession
    {
        string Title
        {
            get;
        }

        bool IsPinned
        {
            get;
        }

        Task CloseAsync();
    }
}
