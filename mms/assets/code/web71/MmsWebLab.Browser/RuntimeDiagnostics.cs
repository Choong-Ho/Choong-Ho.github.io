using System;
using System.Runtime.InteropServices.JavaScript;
using System.Threading.Tasks;
using System.Windows;
using IndependentDemo.Core;

namespace MmsWebLab.Browser
{
    // 명시적인 외부 진단 요청에서만 관리 힙을 수집한다. 정상 UI 실행에는 GC 호출을 추가하지 않는다.
    public static partial class RuntimeDiagnostics
    {
        #region Methods
        [JSExport]
        public static async Task<bool> ShutdownLab()
        {
            if (Application.Current is not MmsWebLab.App app)
            {
                return false;
            }
            await app.ShutdownAsync();
            return true;
        }

        [JSExport]
        public static Task<bool> ProbeReportPhase(int stage, int count) =>
            ReportLifetimeDiagnostics.ProbeAsync(stage, count);

        [JSExport]
        public static void TraceThumbnailPointer(bool enabled) =>
            ThumbnailListBox.TracePointerInput = enabled;

        [JSExport]
        public static void TraceChartModeTransitions(bool enabled) => MmsWebLab.DistributionPlot.TraceModeTransitions = enabled;

        [JSExport]
        public static int RetainedRasterBytes() => ReportLifetimeDiagnostics.RetainedRasterBytes();

        [JSExport]
        public static void BeginVisualObservation() => VisualLifetimeProbe.Begin();

        [JSExport]
        public static string VisualSnapshot()
        {
            GC.GetTotalMemory(true);
            return VisualLifetimeProbe.Snapshot();
        }

        [JSExport]
        public static void EndVisualObservation() => VisualLifetimeProbe.End();

        [JSExport]
        public static void BeginLifetimeObservation() => ReportLifetimeDiagnostics.Begin();

        [JSExport]
        public static string LifetimeSnapshot()
        {
            GC.GetTotalMemory(true);
            return ReportLifetimeDiagnostics.Snapshot();
        }

        [JSExport]
        public static int AllocatedWrapperSlots() => ReportLifetimeDiagnostics.AllocatedWrapperSlots();

        [JSExport]
        public static void EndLifetimeObservation() => ReportLifetimeDiagnostics.End();

        [JSExport]
        public static string ManagedHeapSnapshot()
        {
            long liveBytes = GC.GetTotalMemory(true);
            return $"{liveBytes}|{GC.CollectionCount(0)}|{GC.CollectionCount(1)}|{GC.CollectionCount(2)}";
        }
        #endregion
    }
}
