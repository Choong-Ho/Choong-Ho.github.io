using System;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    public interface IDialogService : IDisposable
    {
        void Show<T>(T model, Action<T> confirm, double width = 400, double height = 360) where T : DialogBaseViewModel;
    }
}
