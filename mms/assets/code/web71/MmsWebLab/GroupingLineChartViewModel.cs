using MmsWebLab;
using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    public sealed class GroupingLineChartViewModel : AnalysisPanelViewModel
    {
        public GroupingLineChartViewModel(string parent) : base(parent, typeof(ChartPanelView), "Chart", true)
        {
            Plot = new DistributionPlot();
            Subscriptions.Add(Plot);
        }

        public DistributionPlot Plot { get; }

        public void Build(Measurement[] rows) => Plot.Build(rows);

        public void RenderSelection(IReadOnlySet<int> selected) => Plot.RenderSelection(selected);
    }
}
