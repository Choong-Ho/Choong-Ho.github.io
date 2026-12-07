using MmsWebLab;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Windows.Input;
using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    public sealed class GroupingLineChartViewModel : AnalysisPanelViewModel
    {
        #region Properties
        public DistributionPlot Plot
        {
            get;
        }
        #endregion

        #region Commands
        private ICommand _hitCommand;
        public ICommand HitCommand => _hitCommand ??= CreateCommand<(double X, double Y, double EndX, double EndY, bool Toggle)>(request =>
        {
            if (Plot.CanHit) Select(Plot.Hit(request.X, request.Y, request.EndX, request.EndY), request.Toggle);
        });
        #endregion

        #region Constructors
        public GroupingLineChartViewModel(string parent, ReportMessageBus bus) : base(parent, typeof(ChartPanelView), "Chart", bus)
        {
            Plot = new DistributionPlot();
            Subscriptions.Add(Plot);
        }
        #endregion

        #region Methods
        public void Build(Measurement[] rows) => Plot.Build(rows);

        public Task BuildAsync(Measurement[] rows, CancellationToken token) => Plot.BuildAsync(rows, token);

        public void RenderSelection(IReadOnlySet<int> selected) => Plot.RenderSelection(selected);

        public void ApplySelection(SelectionDelta delta) => Plot.ApplySelection(delta);
        #endregion
    }
}
