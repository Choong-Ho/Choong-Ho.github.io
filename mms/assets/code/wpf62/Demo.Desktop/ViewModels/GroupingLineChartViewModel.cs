namespace IndependentDemo.Desktop
{
    public sealed class GroupingLineChartViewModel : AnalysisPanelViewModel
    {
        public GroupingLineChartViewModel(string parent) : base(parent, typeof(ChartPanelView), "Chart", true)
        {
        }
    }
}
