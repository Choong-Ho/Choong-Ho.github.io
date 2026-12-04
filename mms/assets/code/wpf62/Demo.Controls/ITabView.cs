using System;

namespace IndependentDemo.Controls
{
    public interface ITabView : IDisposable
    {
        void Activate();
        void Deactivate();
    }
}
