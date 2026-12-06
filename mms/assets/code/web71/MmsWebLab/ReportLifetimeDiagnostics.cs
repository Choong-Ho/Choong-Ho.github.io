using System;
using System.Collections.Generic;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;
using System.Windows;
using System.Windows.Controls;
using IndependentDemo.Desktop;

namespace MmsWebLab
{
    // 외부 진단이 요청한 경우에만 객체 수명을 관찰한다. 관리 객체를 강하게 참조하지 않는다.
    public static class ReportLifetimeDiagnostics
    {
        #region Fields
        private sealed class Observation
        {
            public int Created;
            public readonly List<WeakReference<object>> References = new List<WeakReference<object>>();
        }

        private static readonly Dictionary<string, Observation> _observations = new Dictionary<string, Observation>();
        private static bool _enabled;
        private static bool _probeRunning;
        private static readonly List<WeakReference<IndependentDemo.Imaging.MeasureDataProvider>> _providers =
            new List<WeakReference<IndependentDemo.Imaging.MeasureDataProvider>>();

        #endregion
        #region Methods
        public static void Begin()
        {
            _observations.Clear();
            _providers.Clear();
            _enabled = true;
        }

        public static void End()
        {
            _enabled = false;
            _observations.Clear();
            _providers.Clear();
        }

        internal static void Track(string kind, object value)
        {
            if (!_enabled)
            {
                return;
            }

            if (!_observations.TryGetValue(kind, out var observation))
            {
                observation = new Observation();
                _observations.Add(kind, observation);
            }

            observation.Created++;
            if ((observation.Created & 31) == 0)
            {
                observation.References.RemoveAll(reference => !reference.TryGetTarget(out _));
            }
            observation.References.Add(new WeakReference<object>(value));
        }

        internal static void TrackProvider(IndependentDemo.Imaging.MeasureDataProvider provider)
        {
            if (_enabled)
            {
                _providers.Add(new WeakReference<IndependentDemo.Imaging.MeasureDataProvider>(provider));
            }
        }

        public static int AllocatedWrapperSlots()
        {
            int slots = 0;
            for (int i = _providers.Count - 1; i >= 0; i--)
            {
                if (_providers[i].TryGetTarget(out var provider))
                {
                    slots += provider.AllocatedSlots;
                }
                else
                {
                    _providers.RemoveAt(i);
                }
            }
            return slots;
        }

        // 진단은 사용자 탭에 게시하지 않는다. 데이터/VM/계산/미부착 View 비용을 분리한다.
        // 실제 표시된 View와는 별도의 시험이며, 정상 실행에는 호출되지 않는다.
        public static async Task<bool> ProbeAsync(int stage, int count)
        {
            if (!_enabled || _probeRunning || stage < 0 || stage > 8 ||
                (count != 640 && count != 100000))
            {
                return false;
            }

            _probeRunning = true;
            ReportSession report = null;
            FrameworkElement view = null;
            try
            {
                var state = await AnalysisState.CreateAsync(count, 95, CancellationToken.None);
                Track("ProbeState", state);
                if (stage == 0)
                {
                    return true;
                }

                report = await App.CreateReport("diagnostic", "diagnostic", state);
                if (stage >= 2)
                {
                    await report.InitializeAsync(CancellationToken.None);
                }
                if (stage == 3)
                {
                    view = new ReportView { DataContext = report };
                }
                else if (stage >= 4)
                {
                    if (Application.Current is not App app)
                    {
                        return false;
                    }

                    view = CreateAttachedProbe(stage, report);
                    Track("AttachedProbeView", view);
                    await app.ProbeAttachedViewAsync(view);
                }

                await Task.Delay(1);
                return true;
            }
            finally
            {
                try
                {
                    if (view != null)
                    {
                        view.DataContext = null;
                    }
                }
                finally
                {
                    try
                    {
                        if (report != null)
                        {
                            await report.CloseAsync();
                        }
                    }
                    finally
                    {
                        _probeRunning = false;
                    }
                }
            }
        }

        private static FrameworkElement CreateAttachedProbe(int stage, ReportSession report)
        {
            switch (stage)
            {
                case 4:
                    var panel = new WrapPanel();
                    panel.Children.Add(CreateMapProbe(report, report.Map, 0, false));
                    panel.Children.Add(CreateMapProbe(report, report.MapB, 1, false));
                    panel.Children.Add(CreateMapProbe(report, report.DieMap, 0, true));
                    panel.Children.Add(CreateMapProbe(report, report.DieMapB, 1, true));
                    return panel;
                case 5:
                    return new ChartPanelView { DataContext = report.ChartModule, HitCommand = report.ChartModule.HitCommand };
                case 6:
                    return new DetailPanelView { DataContext = report.DetailModule };
                case 7:
                    return new ThumbnailPanelView { DataContext = report.ThumbnailModule };
                case 8:
                    return new ReportView { DataContext = report };
                default:
                    throw new ArgumentOutOfRangeException(nameof(stage));
            }
        }

        private static MapView CreateMapProbe(ReportSession report, WaferMapViewModel model, int lot, bool isDie)
        {
            return new MapView
            {
                Width = 250,
                Model = model,
                Lot = lot,
                IsDie = isDie,
                PointCommand = report.PointCommand,
                RegionCommand = report.RegionCommand,
                FocusCommand = report.FocusCommand,
                OriginalImageCommand = report.OriginalImageCommand
            };
        }

        public static int RetainedRasterBytes()
        {
            int bytes = 0;
            if (_observations.TryGetValue("Report", out var observation))
            {
                foreach (var reference in observation.References)
                {
                    if (reference.TryGetTarget(out var value) && value is ReportSession report)
                    {
                        bytes += report.RetainedRasterBytes;
                    }
                }
            }
            return bytes;
        }

        public static string Snapshot()
        {
            _providers.RemoveAll(reference => !reference.TryGetTarget(out _));
            var text = new StringBuilder();
            foreach (var pair in _observations)
            {
                var observation = pair.Value;
                observation.References.RemoveAll(reference => !reference.TryGetTarget(out _));
                if (text.Length != 0)
                {
                    text.Append(';');
                }
                text.Append(pair.Key).Append(':').Append(observation.Created).Append(':').Append(observation.References.Count);
            }

            return text.ToString();
        }
        #endregion
    }
}
