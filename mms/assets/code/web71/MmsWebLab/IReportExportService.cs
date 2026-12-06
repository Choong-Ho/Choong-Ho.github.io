using System;
using System.Threading.Tasks;
using IndependentDemo.Core;

namespace MmsWebLab
{
    public interface IReportExportService : IDisposable
    {
        Task ExportAsync(AnalysisState state);

        Task CloseAsync();
    }
}
