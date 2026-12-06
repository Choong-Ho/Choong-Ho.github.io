using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace MmsWebLab
{
    public interface IOriginalImageService : IDisposable
    {
        void Show(string parent, List<Measurement> rows, int index);
    }
}
