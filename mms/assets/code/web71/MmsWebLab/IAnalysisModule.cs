using System;
using IndependentDemo.Foundation;

namespace IndependentDemo.Desktop
{
    public interface IAnalysisModule : IParent, ICurrent, IDisposable
    {
        event Action Changed;

        void Select(int[] ids, bool toggle);
    }
}
