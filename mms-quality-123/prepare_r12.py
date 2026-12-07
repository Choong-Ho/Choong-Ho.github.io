from pathlib import Path
import sys,zipfile,json,xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[]
def edit(f,pairs):
    path=root/f;s=path.read_text()
    for a,b in pairs:
        assert s.count(a)==1,(f,a,s.count(a));s=s.replace(a,b,1)
    path.write_text(s);changed.append(f)
    if path.suffix in ('.xaml','.csproj'):ET.fromstring(s)
edit('projects/Demo.Web.Visualization/GroupSeriesIndex.cs',[
('    internal sealed class GroupSeriesIndex','''    public sealed record OrdinalAxisTick(int Ordinal, int Pixel)
    {
        public string Label => Ordinal.ToString("N0");
    }

    internal sealed class GroupSeriesIndex'''),
('        public int MaximumCount { get; private set; }','''        internal readonly record struct Trend(double Start, double End, double Slope, double RSquared);
        private Trend[] _trends = Array.Empty<Trend>();
        public Trend TrendAt(int slot) => _trends[slot];
        public bool HasTrend => MaximumCount > 1;
        public int MaximumCount { get; private set; }
        public IReadOnlyList<OrdinalAxisTick> AxisTicks { get; private set; } = Array.Empty<OrdinalAxisTick>();

        public static OrdinalAxisTick[] CreateTicks(int count)
        {
            if (count <= 0) return Array.Empty<OrdinalAxisTick>();
            int ticks = Math.Min(count, 5);
            var result = new OrdinalAxisTick[ticks];
            for (int i = 0; i < ticks; i++)
            {
                int ordinal = (int)Math.Round((double)i * (count - 1) / Math.Max(1, ticks - 1));
                result[i] = new OrdinalAxisTick(ordinal + 1, DistributionIndex.PixelX(ordinal, count));
            }
            return result;
        }'''),
('            var keys = new List<int>();','''            AxisTicks = CreateTicks(MaximumCount);
            var centeredXY = new double[groups.Count];
            var keys = new List<int>();'''),
('                int x = PixelX(member.Ordinal);','''                var statistics = groups[member.Slot];
                centeredXY[member.Slot] += (member.Ordinal - (statistics.Count - 1) * .5) *
                    (samples[i] - statistics.Mean);
                int x = PixelX(member.Ordinal);'''),
('''            for (int slot = 0; slot < groups.Count; slot++)
                _columns[slot] = columns[slot].ToArray();''','''            _trends = new Trend[groups.Count];
            for (int slot = 0; slot < groups.Count; slot++)
            {
                _columns[slot] = columns[slot].ToArray();
                var group = groups[slot];
                double n = group.Count;
                double xx = n * (n * n - 1) / 12;
                double yy = n * Math.Pow(group.ThreeSigma / 3, 2);
                double slope = xx > 0 ? centeredXY[slot] / xx : 0;
                double half = slope * (n - 1) * .5;
                double r2 = xx > 0 && yy > 0 ? Math.Clamp(slope * centeredXY[slot] / yy, 0, 1) : 0;
                _trends[slot] = new Trend(group.Mean - half, group.Mean + half, slope, r2);
            }''')])
edit('projects/Demo.Web.Visualization/GroupAxisPanel.cs',[
('    public sealed class GroupAxisPanel : Panel','''    // Arrange each ordinal at the very same pixel coordinate as the data projection.
    // Labels that do not fit are clipped rather than displacing the axis coordinates.
    public sealed class OrdinalAxisPanel : Panel
    {
        protected override Size MeasureOverride(Size availableSize)
        {
            double height = 0;
            foreach (UIElement child in Children)
            {
                child.Measure(new Size(double.PositiveInfinity, availableSize.Height));
                height = Math.Max(height, child.DesiredSize.Height);
            }
            return new Size(double.IsInfinity(availableSize.Width) ? 0 : availableSize.Width, height);
        }

        protected override Size ArrangeOverride(Size finalSize)
        {
            double scale = finalSize.Width / DistributionIndex.Width;
            foreach (UIElement child in Children)
            {
                var tick = (child as ContentPresenter)?.Content as OrdinalAxisTick ??
                    (child as FrameworkElement)?.DataContext as OrdinalAxisTick;
                if (tick == null)
                {
                    child.Arrange(new Rect(0, 0, 0, 0));
                    continue;
                }
                double center = tick.Pixel * scale;
                double width = Math.Min(child.DesiredSize.Width, 2 * Math.Min(center, finalSize.Width - center));
                child.Arrange(new Rect(center - width / 2, 0, Math.Max(0, width), finalSize.Height));
            }
            return finalSize;
        }
    }

    public sealed class GroupAxisPanel : Panel''')])
edit('projects/Demo.Web.Visualization/DistributionPlot.cs',[
('        public bool HasTrend => IsPointProjection && !IsGroupSeries && _index.Summary.Count > 1;','''        public bool HasTrend => IsGroupSeries ? _index.GroupSeries.HasTrend : IsPointProjection && _index.Summary.Count > 1;
        public string TrendTitle => IsGroupSeries ? "그룹별 선형 추세선" : "선형 추세선";
        public Visibility GlobalTrendVisibility => IsPointProjection && !IsGroupSeries ? Visibility.Visible : Visibility.Collapsed;
        public Visibility GroupTrendVisibility => IsGroupSeries && _showTrend ? Visibility.Visible : Visibility.Collapsed;
        public IReadOnlyList<OrdinalAxisTick> SeriesTicks => IsGroupSeries ? _index.GroupSeries.AxisTicks : Array.Empty<OrdinalAxisTick>();
        public string GroupStatisticsTitle => IsGroupSeries ? "그룹별 원시 CD 통계 · 범례 순서" : "그룹별 원시 CD 통계 · 축 번호 순서";
        public string GroupTrendStatistics
        {
            get
            {
                if (!IsGroupSeries) return string.Empty;
                var text = new StringBuilder();
                for (int slot = 0; slot < _index.Groups.Count; slot++)
                {
                    var group = _index.Groups[slot];
                    if (text.Length > 0) text.AppendLine();
                    text.Append($"Job {group.Key.Job} / G {group.Key.Group} · ");
                    var trend = _index.GroupSeries.TrendAt(slot);
                    text.Append(group.Count < 2 ? "추세 계산에 필요한 계측값 없음" :
                        $"ΔCD/계측 1,000건 {trend.Slope * 1000:F4} · R² {trend.RSquared:F4}");
                }
                return text.Length == 0 ? "계측값 없음" : text.ToString();
            }
        }'''),
('''IsGroupSeries ? $"그룹 내 계측 순서 · 1 ~ {_index.GroupSeries.MaximumCount:N0}"''','''IsGroupSeries ? (_index.GroupSeries.MaximumCount == 0 ? "그룹 내 계측 순서 · 계측값 없음" : $"그룹 내 계측 순서 · 1 ~ {_index.GroupSeries.MaximumCount:N0}")'''),
('색상 선: X 구간 원시 평균 · 회녹색 점: 원시 계측','색상 실선: X 구간 원시 평균 · 점선: 그룹별 선형 추세(선택 시) · 회녹색 점: 원시 계측'),
('            OnPropertyChanged(nameof(SeriesLegend));','''            OnPropertyChanged(nameof(SeriesLegend));
            OnPropertyChanged(nameof(SeriesTicks));
            OnPropertyChanged(nameof(TrendTitle));
            OnPropertyChanged(nameof(GlobalTrendVisibility));
            OnPropertyChanged(nameof(GroupTrendVisibility));
            OnPropertyChanged(nameof(GroupStatisticsTitle));
            OnPropertyChanged(nameof(GroupTrendStatistics));'''),
('                OnPropertyChanged(nameof(ShowTrend));','''                OnPropertyChanged(nameof(ShowTrend));
                OnPropertyChanged(nameof(GroupTrendVisibility));'''),
('''                        previousY = y;
                    }
                }
            }
            else if (IsHistogram)''','''                        previousY = y;
                    }
                    int count = _index.Groups[slot].Count;
                    if (_showTrend && count > 1)
                    {
                        var trend = series.TrendAt(slot);
                        int left = series.PixelX(0), right = series.PixelX(count - 1);
                        // Trend is derived from all raw group samples, not the rasterized means.
                        for (int x = left; x <= right; x += 10)
                        {
                            int end = Math.Min(right, x + 4);
                            double domain = Math.Max(1, right - left);
                            int y1 = DistributionIndex.PixelY(trend.Start + (trend.End - trend.Start) * (x - left) / domain);
                            int y2 = DistributionIndex.PixelY(trend.Start + (trend.End - trend.Start) * (end - left) / domain);
                            DrawLine(bitmap, x, y1, end, y2, ink);
                        }
                    }
                }
            }
            else if (IsHistogram)'''),
('if (_showTrend && HasTrend)','if (_showTrend && HasTrend && !IsGroupSeries)')])
edit('projects/MmsWebLab/ChartPanelView.xaml',[
('Content="선형 추세선"','Content="{Binding Plot.TrendTitle, Mode=OneWay}"'),
('Text="{Binding Plot.TrendStatistics, Mode=OneWay}"','Text="{Binding Plot.TrendStatistics, Mode=OneWay}" Visibility="{Binding Plot.GlobalTrendVisibility, Mode=OneWay}"'),
('''            <TextBlock Grid.Row="1" Grid.Column="1" Text="{Binding Plot.XAxisTitle, Mode=OneWay}" a11y:BrowserAccessibility.Name="차트 X축" Visibility="{Binding Plot.OrdinaryAxisVisibility, Mode=OneWay}" HorizontalAlignment="Center" FontSize="11" Margin="0,4"/>''','''            <StackPanel Grid.Row="1" Grid.Column="1" Visibility="{Binding Plot.OrdinaryAxisVisibility, Mode=OneWay}">
                <ItemsControl ItemsSource="{Binding Plot.SeriesTicks, Mode=OneWay}" Visibility="{Binding Plot.SeriesLegendVisibility, Mode=OneWay}"
                              a11y:BrowserAccessibility.Name="그룹 순번 눈금">
                    <ItemsControl.ItemsPanel><ItemsPanelTemplate><viz:OrdinalAxisPanel/></ItemsPanelTemplate></ItemsControl.ItemsPanel>
                    <ItemsControl.ItemTemplate><DataTemplate><TextBlock Text="{Binding Label, Mode=OneTime}" FontSize="10" TextAlignment="Center"/></DataTemplate></ItemsControl.ItemTemplate>
                </ItemsControl>
                <TextBlock Text="{Binding Plot.XAxisTitle, Mode=OneWay}" a11y:BrowserAccessibility.Name="차트 X축" HorizontalAlignment="Center" FontSize="11" Margin="0,4"/>
            </StackPanel>'''),
('Text="그룹별 원시 CD 통계 · 축 번호 순서"','Text="{Binding Plot.GroupStatisticsTitle, Mode=OneWay}"'),
('''                    <TextBlock Text="{Binding Plot.GroupStatistics, Mode=OneWay}" FontSize="12" a11y:BrowserAccessibility.Name="그룹 계측 통계"/>
                </ScrollViewer>''','''                    <TextBlock Text="{Binding Plot.GroupStatistics, Mode=OneWay}" FontSize="12" a11y:BrowserAccessibility.Name="그룹 계측 통계"/>
                </ScrollViewer>
                <ScrollViewer Visibility="{Binding Plot.GroupTrendVisibility, Mode=OneWay}" MaxHeight="96" VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Auto">
                    <TextBlock Text="{Binding Plot.GroupTrendStatistics, Mode=OneWay}" FontSize="11" a11y:BrowserAccessibility.Name="그룹 추세 통계"/>
                </ScrollViewer>''')])
edit('projects/Demo.Web.Core/SpatialFieldInterpolator.cs',[
('using System.Threading;','using System.Threading;\nusing MathNet.Numerics.LinearAlgebra;'),
('        public bool UsesTrendCorrection { get; }','''        private readonly double[] _rbf = Array.Empty<double>();
        public bool UsesRbf => _rbf.Length != 0;
        public double RbfValidationRmse { get; } = double.NaN;
        public bool UsesTrendCorrection { get; }'''),
('''            if (!double.IsFinite(TrendValidationRmse) || !(TrendValidationRmse < .95 * BaselineValidationRmse)) return;''','''            bool useTrend = double.IsFinite(TrendValidationRmse) && TrendValidationRmse < .95 * BaselineValidationRmse;
            double incumbent = useTrend ? TrendValidationRmse : BaselineValidationRmse;
            // A thin-plate spline with affine tail is evaluated only for bounded, full-rank inputs.
            // One LU factorization supplies both coefficients and exact leave-one-out residuals.
            // Do not choose it from in-sample error (which is zero by construction).
            if (_samples.Length >= 6 && TryFitRbf(token, out var coefficients, out double rbfError))
            {
                RbfValidationRmse = rbfError;
                if (rbfError < .95 * incumbent)
                {
                    _rbf = coefficients;
                    return;
                }
            }
            if (!useTrend) return;'''),
('        private bool TryFit(int skip, out Plane plane)','''        private static double ThinPlate(double distanceSquared) =>
            distanceSquared <= 0 ? 0 : .5 * distanceSquared * Math.Log(distanceSquared);

        private bool TryFitRbf(CancellationToken token, out double[] coefficients, out double rmse)
        {
            coefficients = Array.Empty<double>();
            rmse = double.NaN;
            int n = _samples.Length, size = n + 3;
            var matrix = Matrix<double>.Build.Dense(size, size);
            var rhs = Vector<double>.Build.Dense(size);
            double origin = _samples[0].Value;
            for (int i = 0; i < n; i++)
            {
                token.ThrowIfCancellationRequested();
                var sample = _samples[i];
                rhs[i] = sample.Value - origin;
                for (int j = 0; j < i; j++)
                {
                    double kernel = ThinPlate(DistanceSquared(sample.Position.X, sample.Position.Y, _samples[j].Position));
                    matrix[i,j] = matrix[j,i] = kernel;
                }
                matrix[i,n] = matrix[n,i] = 1;
                matrix[i,n+1] = matrix[n+1,i] = sample.Position.X;
                matrix[i,n+2] = matrix[n+2,i] = sample.Position.Y;
            }
            try
            {
                token.ThrowIfCancellationRequested();
                var factor = matrix.LU();
                var result = factor.Solve(rhs);
                var inverse = factor.Solve(Matrix<double>.Build.DenseIdentity(size));
                token.ThrowIfCancellationRequested();
                // Reject unstable geometry even when a solver returns a finite value.
                double scale = matrix.InfinityNorm() * inverse.InfinityNorm();
                if (!double.IsFinite(scale) || scale > 1e10 ||
                    (matrix * result - rhs).InfinityNorm() > 1e-8 * Math.Max(1, rhs.InfinityNorm())) return false;
                double error = 0;
                for (int i = 0; i < n; i++)
                {
                    token.ThrowIfCancellationRequested();
                    double diagonal = inverse[i,i];
                    if (!double.IsFinite(diagonal) || Math.Abs(diagonal) < 1e-12) return false;
                    double prediction = _samples[i].Value - result[i] / diagonal;
                    if (!double.IsFinite(prediction)) return false;
                    double lo = double.PositiveInfinity, hi = double.NegativeInfinity;
                    for (int j = 0; j < n; j++)
                    {
                        if (i == j) continue;
                        lo = Math.Min(lo, _samples[j].Value);
                        hi = Math.Max(hi, _samples[j].Value);
                    }
                    error += Square(Math.Clamp(prediction, lo, hi) - _samples[i].Value);
                }
                rmse = Math.Sqrt(error / n);
                if (!double.IsFinite(rmse)) return false;
                coefficients = result.ToArray();
                foreach (double coefficient in coefficients)
                    if (!double.IsFinite(coefficient)) return false;
                return true;
            }
            catch (ArgumentException) { return false; }
            catch (InvalidOperationException) { return false; }
        }

        private bool TryFit(int skip, out Plane plane)'''),
('''            double sum = 0, weights = 0;
            // Same O(n) evaluation as IDW; the optional residuals are precomputed.''','''            if (UsesRbf)
            {
                int n = _samples.Length;
                double value = _samples[0].Value + _rbf[n] + _rbf[n+1] * x + _rbf[n+2] * y;
                for (int i = 0; i < n; i++)
                {
                    double d = DistanceSquared(x, y, _samples[i].Position);
                    if (d == 0) return _samples[i].Value;
                    value += _rbf[i] * ThinPlate(d);
                }
                return Math.Clamp(value, _min, _max);
            }
            double sum = 0, weights = 0;
            // Same O(n) evaluation as IDW; the optional residuals are precomputed.''')])
edit('verification/CoreTests/Program.cs',[
('''        Console.WriteLine($"CORE123_R11_GROUP_SERIES_PASS rows={rows.Length} groups={groupOracle.Length} occupied={seriesIndex.Count}");''','''        Console.WriteLine($"CORE123_R11_GROUP_SERIES_PASS rows={rows.Length} groups={groupOracle.Length} occupied={seriesIndex.Count}");
        for (int slot = 0; slot < groupOracle.Length; slot++)
        {
            var values = groupOracle[slot].Select(v => v.CD).ToArray();
            double mean = values.Average(), center = (values.Length - 1) * .5;
            double xx = values.Select((v,i) => Math.Pow(i-center,2)).Sum();
            double xy = values.Select((v,i) => (i-center)*(v-mean)).Sum();
            double yy = values.Select(v => Math.Pow(v-mean,2)).Sum();
            var trend = seriesIndex.TrendAt(slot);
            double slope = xx > 0 ? xy/xx : 0;
            Assert(Math.Abs(trend.Slope-slope)<1e-10 && Math.Abs(trend.Start-(mean-slope*center))<1e-9 &&
                Math.Abs(trend.End-(mean+slope*center))<1e-9 &&
                Math.Abs(trend.RSquared-(xx>0&&yy>0?xy*xy/(xx*yy):0))<1e-9,"Independent raw group trend");
        }
        foreach (int n in new[] {0,1,2,3,4,5,6,107,100000})
        {
            var ticks = GroupSeriesIndex.CreateTicks(n);
            Assert(ticks.Length == Math.Min(5,n), "Ordinal tick count");
            if(n==0) continue;
            Assert(ticks[0].Ordinal==1 && ticks[^1].Ordinal==n, "Ordinal endpoints");
            for(int i=0;i<ticks.Length;i++)
            {
                Assert(ticks[i].Pixel==(int)Math.Round(36+(double)(ticks[i].Ordinal-1)/Math.Max(1,n-1)*865),"Raster-aligned tick");
                Assert(i==0 || ticks[i].Ordinal>ticks[i-1].Ordinal,"Distinct ordinals");
            }
        }
        Console.WriteLine("CORE123_R12_GROUP_TREND_AXIS_PASS");'''),
('if(kind==1) Assert(model.UsesTrendCorrection&&newRmse<oldRmse*.4,"Smooth gradient held-out improvement");','if(kind==1) Assert((model.UsesTrendCorrection||model.UsesRbf)&&newRmse<oldRmse*.4,"Smooth gradient held-out improvement");'),
('if(!model.UsesTrendCorrection) Assert(Math.Abs(newRmse-oldRmse)<1e-7,"Fallback preserves baseline away from samples");','''if(!model.UsesTrendCorrection&&!model.UsesRbf) Assert(Math.Abs(newRmse-oldRmse)<1e-7,"Fallback preserves baseline away from samples");
            if(model.UsesRbf)
            {
                double incumbent=model.TrendValidationRmse<.95*model.BaselineValidationRmse?model.TrendValidationRmse:model.BaselineValidationRmse;
                Assert(model.RbfValidationRmse<.95*incumbent,"RBF chosen only from held-out improvement");
            }
            if(kind==1) Assert(model.UsesRbf && newRmse<.008,"Curvature reference improvement");
            if(kind==2) Assert(model.UsesRbf && newRmse<.04,"Localized peak reference improvement");
            if(kind==3) Assert(!model.UsesRbf,"High frequency rejection");
            Console.WriteLine($"RBF_BENCH kind={kind} chosen={model.UsesRbf} loo={model.RbfValidationRmse:R} interior={newRmse:R}");''')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
for file,desc,anchors in [
('Demo.Web.Visualization/GroupSeriesIndex.cs','그룹별 독립 순번, 기존 ID와 CD 픽셀 역색인 공유, 원시 X 구간 평균과 원시값 기반 최소제곱 추세를 준비한다. 공통 X축의 눈금은 실제 투영 픽셀과 동일하고 선택 범위는 이분 탐색한다.', ['public static OrdinalAxisTick[] CreateTicks','public Trend TrendAt','private int LowerBound']),
('Demo.Web.Visualization/GroupAxisPanel.cs','범주 축과 그룹 순번 축은 각각 실제 래스터의 슬롯 경계와 순번 픽셀을 사용한다. View만 배치하며 선택 상태를 소유하지 않는다.', ['public sealed class OrdinalAxisPanel','public sealed class GroupAxisPanel']),
('Demo.Web.Visualization/DistributionPlot.cs','원시 CD 투영별 선택 권위는 공통 Report에 유지한다. 그룹별 원시값으로 계산한 선형 추세와 전역 추세를 구분하고, 빈 순번 범위와 실제 좌표 눈금을 제공한다.', ['public string GroupTrendStatistics','public IReadOnlyList<OrdinalAxisTick> SeriesTicks']),
('Demo.Web.Core/SpatialFieldInterpolator.cs','실제 집계점은 정확히 반환한다. 제한된 표본·조건수에서 Math.NET LU 기반 thin-plate spline과 affine tail을 정확한 leave-one-out 잔차로 비교하며 기존 IDW/평면 잔차 IDW보다 5% 이상 개선될 때만 채택한다. 원본 ALGLIB 실행과 동일하다는 의미는 아니다.', ['private bool TryFitRbf','public bool UsesRbf','public double Evaluate('])]:
    key='review-'+file
    assert key in a and file in reviews
    a[key]['desc']=desc;reviews[file]['description']=desc
    known={r['anchor'] for r in a[key]['refs']}
    a[key]['refs'] += [{'file':file,'line':1,'anchor':anchor} for anchor in anchors if anchor not in known]
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines();hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2));z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R12_PRODUCT_AND_TEST_FILES',changed)
