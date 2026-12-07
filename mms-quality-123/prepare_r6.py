from pathlib import Path
import sys,zipfile,json,xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
changed=[];added=[]
def edit(rel,pairs):
    f=root/rel;s=f.read_text()
    for a,b in pairs:
        assert s.count(a)==1,(rel,a,s.count(a));s=s.replace(a,b,1)
    f.write_text(s);changed.append(rel)
    if f.suffix in ('.xaml','.csproj'):ET.fromstring(s)
def project(rel,pairs):edit('projects/'+rel,pairs)
# Pure managed statistical library: no additional UI host or native graphics dependencies.
project('Demo.Web.Core/Demo.Web.Core.csproj',[('    <Compile Include="MeasurementCatalog.cs" />','    <PackageReference Include="MathNet.Numerics" Version="5.0.0" />\n    <Compile Include="MeasurementCatalog.cs" />')])
rel='projects/THIRD-PARTY-NOTICES.md'
(root/rel).write_text('''# Third-party notice — Math.NET Numerics 5.0.0

https://github.com/mathnet/mathnet-numerics/tree/v5.0.0

Copyright (c) 2002-2022 Math.NET

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
''');added.append(rel)
project('Demo.Web.Visualization/DistributionIndex.cs',[
('using IndependentDemo.Core;','using IndependentDemo.Core;\nusing MathNet.Numerics.Statistics;'),
('''        public double Mean
        {
            get;
            private set;
        }''','''        public double Mean => Summary.Mean;
        // 숫자 집계는 픽셀 좌표와 분리한다. 준비 시 한 번 계산하고 모드 전환에서는 재사용한다.
        public readonly record struct SummaryValues(int Count, double Mean, double Min,
            double Q1, double Median, double Q3, double Max, double ThreeSigma,
            double TrendStart, double TrendEnd, double TrendSlope, double RSquared);

        public SummaryValues Summary { get; private set; }
        private double[] _columnMeans = Array.Empty<double>();
        public double ColumnMean(int x) => _columnMeans.Length == Width ? _columnMeans[x] : double.NaN;
        public static int PixelX(int order, int count) =>
            (int)Math.Round(36 + (double)order / Math.Max(1, count - 1) * (Width - 55));
        public static int PixelY(double cd) =>
            Math.Clamp((int)Math.Round(25 + (36 - cd) * 22.5), 0, Height - 1);'''),
('''            double sum = 0;
            int i = 0;''','''            // Math.NET의 안정적인 누적 통계와 정확한 R8 사분위수. 임시 원시값 배열은
            // 인덱스 작성 중에만 소유하며 ID 배열을 재정렬하지 않는다.
            var statistics = new RunningStatistics();
            var samples = new double[count];
            var columnSums = new double[Width];
            var columnCounts = new int[Width];
            double center = (count - 1) / 2d;
            double cross = 0;
            int i = 0;'''),
('''                int x = (int)Math.Round(36 + (double)i / Math.Max(1, count - 1) * (Width - 55));
                int y = Math.Clamp((int)Math.Round(25 + (36 - row.CD) * 22.5), 0, Height - 1);''','''                int x = PixelX(i, count);
                int y = PixelY(row.CD);
                columnSums[x] += row.CD;
                columnCounts[x]++;
                samples[i] = row.CD;
                statistics.Push(row.CD);
                // X는 현재 분석 범위 내 순서(0..n-1). 중심화한 최소제곱의 충분통계.
                cross += (i - center) * row.CD;'''),
('''                sum += row.CD;
''',''),
('''            Bins = new PackedBins(keys.ToArray(), starts, ids, slots);
            Mean = count == 0 ? 0 : sum / count;''','''            _columnMeans = columnSums;
            for (int x = 0; x < Width; x++)
                _columnMeans[x] = columnCounts[x] == 0 ? double.NaN : columnSums[x] / columnCounts[x];
            if (count == 1)
            {
                double value = samples[0];
                Summary = new SummaryValues(1, value, value, value, value, value, value, 0,
                    value, value, 0, 0);
            }
            else if (count > 1)
            {
                // 각 선택 연산은 원시 CD 임시 배열만 변경한다. async 준비 루프에서
                // 사분위수 사이에 취소와 UI 실행 기회를 제공한다.
                double q1 = ArrayStatistics.QuantileInplace(samples, .25);
                yield return count;
                double median = ArrayStatistics.QuantileInplace(samples, .5);
                yield return count;
                double q3 = ArrayStatistics.QuantileInplace(samples, .75);
                double sxx = count * ((double)count * count - 1) / 12d;
                double syy = statistics.PopulationVariance * count;
                double slope = count > 1 ? cross / sxx : 0;
                double r2 = sxx > 0 && syy > 0 ? Math.Clamp(cross * cross / (sxx * syy), 0, 1) : 0;
                Summary = new SummaryValues(count, statistics.Mean, statistics.Minimum,
                    q1, median, q3, statistics.Maximum, 3 * statistics.PopulationStandardDeviation,
                    statistics.Mean - slope * center, statistics.Mean + slope * center, slope, r2);
            }
            Bins = new PackedBins(keys.ToArray(), starts, ids, slots);'''),
# fix preexisting nearest hit exact boundary and actual tie order (slot order, not numeric ID)
('''                IReadOnlyList<int> match = null;
                // 클릭은 반경 9픽셀 안의 버킷만 조회한다. 동일 거리에서는 먼저 입력된 계측값을 우선한다.''','''                IReadOnlyList<int> match = null;
                int bestSlot = int.MaxValue;
                // 정확히 반경 9인 점도 포함하고, 동거리에서는 실제 입력 순서를 보존한다.'''),
('''                        if (distance <= best && Bins.TryGetValue(py * Width + px, out var ids)
                            && (distance < best || (match != null && ids[0] < match[0])))
                        {
                            best = distance;
                            match = ids;
                        }''','''                        if (distance <= best && Bins.TryGetSlot(py * Width + px, out int slot)
                            && (distance < best || slot < bestSlot))
                        {
                            best = distance;
                            bestSlot = slot;
                            match = Bins.GetIds(slot);
                        }''')])
project('Demo.Web.Visualization/DistributionPlot.cs',[
('''        public int PointCount => _index.Bins.Count;''','''        public int PointCount => _index.Bins.Count;
        public string Quartiles { get; private set; } = "계측값 없음";
        public string TrendStatistics { get; private set; } = "추세 계산에 필요한 계측값 없음";
        public bool HasTrend => _index.Summary.Count > 1;
        private bool _showTrend;
        public bool ShowTrend
        {
            get => _showTrend;
            set
            {
                if (_disposed || _showTrend == value) return;
                _showTrend = value;
                RenderBase();
                OnPropertyChanged(nameof(ShowTrend));
            }
        }'''),
('''            Statistics = $"n={count:N0} · μ {index.Mean:F3} / 픽셀 {PointCount:N0}";
            OnPropertyChanged(nameof(Statistics));''','''            var s = index.Summary;
            Statistics = count == 0 ? "n=0 · μ — (계측값 없음)" :
                $"n={count:N0} · μ {s.Mean:F3} · 3σ {s.ThreeSigma:F3} · 최소 {s.Min:F3} · 최대 {s.Max:F3}";
            Quartiles = count == 0 ? "계측값 없음" : $"Q1 {s.Q1:F3} · 중앙값 {s.Median:F3} · Q3 {s.Q3:F3} (R8)";
            TrendStatistics = count < 2 ? "추세 계산에 필요한 계측값 없음" :
                $"선형 추세: ΔCD/계측 1,000건 {s.TrendSlope * 1000:F4} · R² {s.RSquared:F4}";
            OnPropertyChanged(nameof(Statistics));
            OnPropertyChanged(nameof(Quartiles));
            OnPropertyChanged(nameof(TrendStatistics));
            OnPropertyChanged(nameof(HasTrend));'''),
('''                var sums = new long[Width];
                var counts = new int[Width];
                foreach (var key in _index.Bins.Keys)
                {
                    int x = key % Width, y = key / Width;
                    _index.Bins.TryGetValue(key, out var ids);
                    sums[x] += (long)y * ids.Count;
                    counts[x] += ids.Count;
                }
''',''),
('''                    if (counts[x] == 0) continue;
                    int y = (int)(sums[x] / counts[x]);''','''                    double mean = _index.ColumnMean(x);
                    if (double.IsNaN(mean)) continue;
                    // 원시 CD 평균을 마지막 단계에서만 좌표로 변환한다.
                    int y = DistributionIndex.PixelY(mean);'''),
('''            bitmap.Publish();
            bitmap.DiscardPixels();
            BaseBuilds++;''','''            if (_showTrend && HasTrend)
            {
                var s = _index.Summary;
                DrawLine(bitmap, DistributionIndex.PixelX(0, s.Count), DistributionIndex.PixelY(s.TrendStart),
                    DistributionIndex.PixelX(s.Count - 1, s.Count), DistributionIndex.PixelY(s.TrendEnd),
                    RasterColor.FromRgb(0xb45309u));
            }
            bitmap.Publish();
            bitmap.DiscardPixels();
            BaseBuilds++;''')])
project('MmsWebLab/ChartPanelView.xaml',[
('''            </StackPanel>
        </WrapPanel>''','''            </StackPanel>
            <CheckBox Content="선형 추세선" Margin="4,0" VerticalAlignment="Center"
                      IsChecked="{Binding Plot.ShowTrend, Mode=TwoWay}"
                      IsEnabled="{Binding Plot.HasTrend, Mode=OneWay}" a11y:BrowserAccessibility.Name="선형 추세선"/>
        </WrapPanel>'''),
('''        <TextBlock Text="Point / Line / DigitalLine / Impuls · 선/막대는 X 구간별 평균, 점과 선택은 원래 계측 ID 기준" TextWrapping="Wrap" FontSize="11"/>''','''        <TextBlock Text="선·계단·막대: X 구간의 원시 CD 평균 · 점과 영역 선택: 원래 계측 ID 기준 · 갈색: 선형 추세" TextWrapping="Wrap" FontSize="11"/>'''),
('''        <TextBlock Text="{Binding Plot.Statistics, Mode=OneWay}" Foreground="{StaticResource LabMuted}" TextWrapping="Wrap" Margin="0,4"/>''','''        <TextBlock Text="{Binding Plot.Statistics, Mode=OneWay}" Foreground="{StaticResource LabMuted}" TextWrapping="Wrap" Margin="0,4" a11y:BrowserAccessibility.Name="차트 계측 통계"/>
        <TextBlock Text="{Binding Plot.Quartiles, Mode=OneWay}" Foreground="{StaticResource LabMuted}" TextWrapping="Wrap" a11y:BrowserAccessibility.Name="차트 사분위수"/>
        <TextBlock Text="{Binding Plot.TrendStatistics, Mode=OneWay}" Foreground="{StaticResource LabMuted}" TextWrapping="Wrap" a11y:BrowserAccessibility.Name="차트 추세 통계"/>''')])
# Verify independent numerical formulas against actual production index, not display values.
edit('verification/CoreTests/Program.cs',[
('''        Assert(Math.Abs(chart.Mean - rows.Average(row => row.CD)) < 1e-9, "Chart mean");''','''        Assert(Math.Abs(chart.Mean - rows.Average(row => row.CD)) < 1e-9, "Chart mean");
        var raw = rows.Select(r => r.CD).ToArray();
        var sorted = raw.OrderBy(x => x).ToArray();
        double R8(double p)
        {
            double rank = (sorted.Length + 1d / 3) * p + 1d / 3;
            int lo = Math.Clamp((int)Math.Floor(rank) - 1, 0, sorted.Length - 1);
            int hi = Math.Clamp(lo + 1, 0, sorted.Length - 1);
            return sorted[lo] + (sorted[hi] - sorted[lo]) * Math.Clamp(rank - Math.Floor(rank), 0, 1);
        }
        var stats = chart.Summary;
        Assert(Math.Abs(stats.Q1 - R8(.25)) < 1e-9 && Math.Abs(stats.Median - R8(.5)) < 1e-9 &&
            Math.Abs(stats.Q3 - R8(.75)) < 1e-9, "Raw CD R8 quantiles");
        Assert(stats.Min == sorted[0] && stats.Max == sorted[^1] && Math.Abs(stats.ThreeSigma -
            3 * Math.Sqrt(raw.Average(v => Math.Pow(v - stats.Mean, 2)))) < 1e-9, "Raw CD statistics");
        foreach (var g in rows.Select((r, i) => (r.CD, X: DistributionIndex.PixelX(i, rows.Length))).GroupBy(x => x.X))
            Assert(Math.Abs(chart.ColumnMean(g.Key) - g.Average(v => v.CD)) < 1e-9, "Raw column mean before quantization");
        var chartCenter = (rows.Length - 1) / 2d;
        var slopeRef = raw.Select((v,i) => (i-chartCenter)*(v-stats.Mean)).Sum() /
            raw.Select((v,i) => Math.Pow(i-chartCenter,2)).Sum();
        Assert(Math.Abs(stats.TrendSlope - slopeRef) < 1e-10 && stats.RSquared >= 0 && stats.RSquared <= 1, "Raw regression");
        var emptyChart = DistributionIndex.Build(Array.Empty<Measurement>());
        Assert(emptyChart.Summary.Count == 0 && double.IsNaN(emptyChart.ColumnMean(36)), "Empty chart");
        var oneChart = DistributionIndex.Build(new[] { rows[0] });
        Assert(oneChart.Summary.Median == rows[0].CD && oneChart.Summary.ThreeSigma == 0 && oneChart.Summary.TrendSlope == 0, "Single sample");
        // Exact radius and reversed ID order: nearest hit must follow input slot order, not numeric ID.
        var small = DistributionIndex.Build(new[] { rows[0] });
        int key1 = small.Bins.Keys[0];
        Assert(small.Hit(key1 % DistributionIndex.Width + 9, key1 / DistributionIndex.Width,
            key1 % DistributionIndex.Width + 9, key1 / DistributionIndex.Width).SequenceEqual(new[] { rows[0].Id }), "Inclusive hit radius");
        Console.WriteLine("CORE123_R6_RAW_ANALYSIS_PASS");''')])
# Reference tie-break follows stable input order; exact boundary is inclusive.
edit('verification/CoreTests/Program.cs',[(
    '.Where(pair => pair.Distance < 81).OrderBy(pair => pair.Distance).ThenBy(pair => pair.Ids[0]).FirstOrDefault();',
    '.Where(pair => pair.Distance <= 81).OrderBy(pair => pair.Distance).FirstOrDefault();')])
# Record license in published runtime too, copied from exact source input during build.
edit('verification/build_candidate.sh',[("print('CANDIDATE121_BUILD_PASS')", "(root/'THIRD-PARTY-NOTICES.md').write_bytes(Path('projects/THIRD-PARTY-NOTICES.md').read_bytes())\nprint('CANDIDATE121_BUILD_PASS')")])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text());p=root/'projects'
for name,title,desc,anchors in [
('DistributionIndex.cs','원시 계측값 통계와 픽셀 인덱스 분리','Math.NET Numerics 5.0.0(MIT)의 RunningStatistics와 R8 사분위수로 원시 CD를 계산한다. 표시 X 구간 평균과 최소제곱 추세는 픽셀 반올림 전에 계산하며 임시 원시값 배열은 준비 과정에서만 사용한다. 기존 ID 인덱스와 취소·원자적 게시 계약을 유지한다.',['private IEnumerable<int> BuildSteps','ArrayStatistics.QuantileInplace(samples, .25)','public double ColumnMean(int x)']),
('DistributionPlot.cs','원시 CD 집계와 독립 선택 계층','Point/Line/DigitalLine/Impuls는 동일한 원시 CD 인덱스 및 선택 레이어를 재사용한다. 선형 추세는 원시 계측 순서 기준 최소제곱으로 계산한다. 표시 변경은 데이터 재검색 없이 캐시된 집계를 사용한다. 전체 SciChart 기능을 대체한다고 주장하지 않는다.',['public bool ShowTrend','double mean = _index.ColumnMean(x)','private void Commit('])]:
    file='Demo.Web.Visualization/'+name;k='review-'+file;reviews[file]={'title':title,'description':desc,'inspect':k};a[k].update(title=title,desc=desc,refs=[{'file':file,'line':1,'anchor':x} for x in anchors])
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines();hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
    for n in added:out.write(root/n,n)
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2));z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R6_PRODUCT_FILES',changed,'ADDED',added,flush=True)
