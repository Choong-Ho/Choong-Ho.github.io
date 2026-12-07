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
rel='projects/Demo.Web.Visualization/HistogramIndex.cs'
(root/rel).write_text('''using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 원시 CD의 동일 폭 구간을 분석 범위별로 한 번 구성한다.
    // 반올림된 차트 좌표가 아닌 CD로 분류하며 구간은 [lower, upper), 마지막만 upper 포함.
    // 계측 ID 배열과 역색인만 보유한다. 편집·선택 때 원본 행을 다시 찾지 않는다.
    internal sealed class HistogramIndex
    {
        private int[] _ids = Array.Empty<int>();
        private int[] _starts = new int[1];
        private double[] _edges = Array.Empty<double>();
        private readonly PagedIdIndex<byte> _slotById = new PagedIdIndex<byte>();
        public int BinCount => _starts.Length - 1;
        public int Count => _ids.Length;
        public double Min => BinCount == 0 ? 0 : _edges[0];
        public double Max => BinCount == 0 ? 0 : _edges[BinCount];
        public int Peak { get; private set; }
        // 4개 눈금 간격에 정수 빈도를 사용한다. 0건도 분모가 0이 되지 않는다.
        public int AxisMaximum => Math.Max(4, (int)((Peak + 3L) / 4 * 4));
        public int Frequency(int slot) => _starts[slot + 1] - _starts[slot];
        public double Lower(int slot) => _edges[slot];
        public double Upper(int slot) => _edges[slot + 1];
        public ArraySegment<int> Ids(int slot) => new ArraySegment<int>(_ids, _starts[slot], Frequency(slot));
        public bool TryGetSlot(int id, out byte slot) => _slotById.TryGetValue(id, out slot);

        // sqrt(n) 상한 64: 화면의 빈도를 읽을 수 있는 구간 수로 제한한다.
        // 기존 scatter 준비 배열을 재사용하고 512건마다 취소·UI 양보 지점을 둔다.
        // 준비가 끝날 때까지 인덱스는 아직 Report에 게시되지 않는다.
        public IEnumerable<int> BuildSteps(double[] samples, int[] ids, int[] scratch, double min, double max)
        {
            int count = samples.Length;
            if (count == 0) yield break;
            int bins = min == max ? 1 : Math.Clamp((int)Math.Ceiling(Math.Sqrt(count)), 1, 64);
            _edges = new double[bins + 1];
            for (int i = 0; i <= bins; i++) _edges[i] = i == bins ? max : min + (max - min) * i / bins;
            var counts = new int[bins];
            for (int i = 0; i < count; i++)
            {
                double value = samples[i];
                int slot = bins == 1 ? 0 : Math.Clamp((int)((value - min) / (max - min) * bins), 0, bins - 1);
                // 부동소수점 경계에서도 실제 경계 배열의 반개구간 계약을 유지한다.
                while (slot > 0 && value < _edges[slot]) slot--;
                while (slot < bins - 1 && value >= _edges[slot + 1]) slot++;
                scratch[i] = slot;
                counts[slot]++;
                _slotById.Add(ids[i], (byte)slot);
                if ((i & 511) == 511) yield return i;
            }
            _starts = new int[bins + 1];
            var cursor = new int[bins];
            for (int slot = 0; slot < bins; slot++)
            {
                cursor[slot] = _starts[slot];
                _starts[slot + 1] = _starts[slot] + counts[slot];
                Peak = Math.Max(Peak, counts[slot]);
            }
            _ids = new int[count];
            for (int i = 0; i < count; i++)
            {
                _ids[cursor[scratch[i]]++] = ids[i];
                if ((i & 511) == 511) yield return i;
            }
        }
    }

    // 그리기와 hit test가 동일한 사각형을 사용하므로 빈 구간과 막대 밖을 선택하지 않는다.
    internal readonly struct HistogramLayout
    {
        public const int Left = 36, Right = 905, Top = 25, Baseline = 205;
        private readonly HistogramIndex _index;
        public HistogramLayout(HistogramIndex index) => _index = index;
        public int BarLeft(int slot) => Left + (Right - Left) * slot / _index.BinCount + 1;
        public int BarRight(int slot) => Left + (Right - Left) * (slot + 1) / _index.BinCount - 1;
        public int BarTop(int count) => Baseline - (int)Math.Ceiling((Baseline - Top) * (double)count / _index.AxisMaximum);
        public int[] Hit(double x, double y, double endX, double endY)
        {
            double left = Math.Min(x, endX), right = Math.Max(x, endX);
            double top = Math.Min(y, endY), bottom = Math.Max(y, endY);
            var ids = new List<int>();
            for (int slot = 0; slot < _index.BinCount; slot++)
            {
                int frequency = _index.Frequency(slot);
                if (frequency == 0 || right < BarLeft(slot) || left >= BarRight(slot) ||
                    bottom < BarTop(frequency) || top >= Baseline) continue;
                ids.AddRange(_index.Ids(slot));
            }
            return ids.ToArray();
        }
    }
}
''');added.append(rel)
project('Demo.Web.Visualization/Demo.Web.Visualization.csproj',[('    <Compile Include="DistributionIndex.cs" />','    <Compile Include="DistributionIndex.cs" />\n    <Compile Include="HistogramIndex.cs" />')])
project('Demo.Web.Visualization/DistributionIndex.cs',[
('        public SummaryValues Summary { get; private set; }','        public SummaryValues Summary { get; private set; }\n        public HistogramIndex Histogram { get; } = new HistogramIndex();'),
('            _columnMeans = columnSums;','''            // samples는 아직 입력 순서 그대로다. 사분위수의 in-place 재정렬 전에
            // 기존 임시 inputSlots를 재사용하여 CD 구간의 ID 역색인을 준비한다.
            foreach (var step in Histogram.BuildSteps(samples, inputIds, inputSlots,
                count == 0 ? 0 : statistics.Minimum, count == 0 ? 0 : statistics.Maximum))
                yield return step;
            _columnMeans = columnSums;''')])
project('Demo.Web.Visualization/DistributionPlot.cs',[
('        private int[] _selectedCounts = Array.Empty<int>();','''        private int[] _selectedCounts = Array.Empty<int>();
        private int[] _histogramSelectedCounts = Array.Empty<int>();'''),
('        public bool HasTrend => _index.Summary.Count > 1;','''        private bool IsHistogram => _displayMode == "Histogram";
        public bool HasTrend => !IsHistogram && _index.Summary.Count > 1;
        public string AxisTitle => IsHistogram ? "건수" : "CD";
        public string Tick0 => AxisTick(4);
        public string Tick1 => AxisTick(3);
        public string Tick2 => AxisTick(2);
        public string Tick3 => AxisTick(1);
        public string Tick4 => AxisTick(0);
        public string XAxisTitle => !IsHistogram ? "계측 순서 →" : _index.Histogram.Count == 0 ? "CD · 계측값 없음" :
            $"CD {_index.Histogram.Min:F3} ~ {_index.Histogram.Max:F3} · {_index.Histogram.BinCount}개 구간";
        public string ModeHint => IsHistogram ? "동일 폭 CD 구간의 빈도 · 보라색: 선택 건수 · 막대 / 영역 / Ctrl 선택" :
            "선·계단·막대: X 구간의 원시 CD 평균 · 점과 영역 선택: 원래 계측 ID 기준 · 갈색: 선형 추세";
        private string AxisTick(int interval) => IsHistogram ? (_index.Histogram.AxisMaximum / 4 * interval).ToString("N0") : (28 + interval * 2).ToString();
        private void NotifyAxes()
        {
            OnPropertyChanged(nameof(AxisTitle));
            OnPropertyChanged(nameof(Tick0)); OnPropertyChanged(nameof(Tick1)); OnPropertyChanged(nameof(Tick2));
            OnPropertyChanged(nameof(Tick3)); OnPropertyChanged(nameof(Tick4));
            OnPropertyChanged(nameof(XAxisTitle)); OnPropertyChanged(nameof(ModeHint));
            OnPropertyChanged(nameof(HasTrend));
        }'''),
('new[] { "Point", "Line", "DigitalLine", "Impuls" }','new[] { "Point", "Line", "DigitalLine", "Impuls", "Histogram" }'),
('value != "DigitalLine" && value != "Impuls"))','value != "DigitalLine" && value != "Impuls" && value != "Histogram"))'),
('''                _displayMode = value;
                RenderBase();
                OnPropertyChanged(nameof(DisplayMode));''','''                bool changeProjection = IsHistogram != (value == "Histogram");
                _displayMode = value;
                RenderBase();
                // 두 투영의 선택은 동일한 delta에서 유지된다. 모드 변경은 재검색하지 않는다.
                if (changeProjection)
                {
                    if (_active) { PopulateSelectionLayer(); PublishSelection(); }
                    else _selectionNeedsPublish = true;
                }
                NotifyAxes();
                OnPropertyChanged(nameof(DisplayMode));'''),
('            _selectedCounts = new int[index.Bins.Count];','            _selectedCounts = new int[index.Bins.Count];\n            _histogramSelectedCounts = new int[index.Histogram.BinCount];'),
('''            OnPropertyChanged(nameof(TrendStatistics));
            OnPropertyChanged(nameof(HasTrend));''','''            OnPropertyChanged(nameof(TrendStatistics));
            NotifyAxes();'''),
('''            if (_displayMode != "Point")''','''            if (IsHistogram)
            {
                var histogram = _index.Histogram;
                for (int slot = 0; slot < histogram.BinCount; slot++)
                    DrawHistogramBar(bitmap, slot, histogram.Frequency(slot), point);
            }
            else
            {
            if (_displayMode != "Point")'''),
('''            bitmap.Publish();
            bitmap.DiscardPixels();''','''            }
            bitmap.Publish();
            bitmap.DiscardPixels();'''),
('''            Array.Clear(_selectedCounts, 0, _selectedCounts.Length);''','''            Array.Clear(_selectedCounts, 0, _selectedCounts.Length);
            Array.Clear(_histogramSelectedCounts, 0, _histogramSelectedCounts.Length);'''),
('''            if (render && (_coverage == null || _selectionSurface?.HasPixels != true))''','''            if (render && ((!IsHistogram && _coverage == null) || _selectionSurface?.HasPixels != true))'''),
('''                if (render)
                {
                    PublishSelection();''','''                if (render)
                {
                    if (IsHistogram) PopulateSelectionLayer();
                    PublishSelection();'''),
('''            _coverage ??= new byte[Width * Height];
            Array.Clear(_coverage, 0, _coverage.Length);
            _selectionSurface ??= NewBitmap();
            Array.Clear(_selectionSurface.Pixels, 0, _selectionSurface.Pixels.Length);''','''            _selectionSurface ??= NewBitmap();
            Array.Clear(_selectionSurface.Pixels, 0, _selectionSurface.Pixels.Length);
            if (IsHistogram)
            {
                _coverage = null;
                for (int slot = 0; slot < _histogramSelectedCounts.Length; slot++)
                    DrawHistogramBar(_selectionSurface, slot, _histogramSelectedCounts[slot], RasterColor.FromRgb(0x7c3aedu));
                return;
            }
            _coverage ??= new byte[Width * Height];
            Array.Clear(_coverage, 0, _coverage.Length);'''),
('''            int oldCount = _selectedCounts[slot];''','''            if (!_index.Histogram.TryGetSlot(id, out byte histogramSlot))
                throw new InvalidOperationException("Histogram index is out of sync.");
            int histogramCount = _histogramSelectedCounts[histogramSlot] + direction;
            if (histogramCount < 0 || histogramCount > _index.Histogram.Frequency(histogramSlot))
                throw new InvalidOperationException("Histogram selection is out of sync.");
            _histogramSelectedCounts[histogramSlot] = histogramCount;
            int oldCount = _selectedCounts[slot];'''),
('''            if ((oldCount == 0) == (count == 0))''','''            if (IsHistogram) return true;
            if ((oldCount == 0) == (count == 0))'''),
('''        public int[] Hit(double x, double y, double endX, double endY) => _index.Hit(x, y, endX, endY);''','''        public int[] Hit(double x, double y, double endX, double endY) => IsHistogram
            ? new HistogramLayout(_index.Histogram).Hit(x, y, endX, endY)
            : _index.Hit(x, y, endX, endY);

        private void DrawHistogramBar(RasterSurface bitmap, int slot, int count, int color)
        {
            if (count == 0) return;
            var layout = new HistogramLayout(_index.Histogram);
            int left = layout.BarLeft(slot), right = layout.BarRight(slot);
            for (int y = layout.BarTop(count); y < HistogramLayout.Baseline; y++)
                Array.Fill(bitmap.Pixels, color, y * Width + left, right - left);
        }'''),
('''            _selectedCounts = Array.Empty<int>();
            _coverage = null;''','''            _selectedCounts = Array.Empty<int>();
            _histogramSelectedCounts = Array.Empty<int>();
            _coverage = null;''')])
# indent existing non-histogram renderer to keep the two projection branches readable.
f=root/'projects/Demo.Web.Visualization/DistributionPlot.cs';s=f.read_text();a=s.index('            if (_displayMode != "Point")');b=s.index('            }\n            bitmap.Publish();',a);s=s[:a]+''.join('    '+line if line.strip() else line for line in s[a:b].splitlines(keepends=True))+s[b:];f.write_text(s)
project('MmsWebLab/ChartPanelView.xaml',[
('Text="CD Distribution · 계측 ID 보존"','Text="CD 분석 · Distribution / Histogram"'),
('Text="선·계단·막대: X 구간의 원시 CD 평균 · 점과 영역 선택: 원래 계측 ID 기준 · 갈색: 선형 추세"','Text="{Binding Plot.ModeHint, Mode=OneWay}"'),
('<ColumnDefinition Width="42"/>','<ColumnDefinition Width="58"/>'),
('Text="CD" FontSize="11" FontWeight="SemiBold"','Text="{Binding Plot.AxisTitle, Mode=OneWay}" FontSize="11" FontWeight="SemiBold"'),
('Text="36" FontSize="11"','Text="{Binding Plot.Tick0, Mode=OneWay}" FontSize="11"'),
('Text="34" FontSize="11"','Text="{Binding Plot.Tick1, Mode=OneWay}" FontSize="11"'),
('Text="32" FontSize="11"','Text="{Binding Plot.Tick2, Mode=OneWay}" FontSize="11"'),
('Text="30" FontSize="11"','Text="{Binding Plot.Tick3, Mode=OneWay}" FontSize="11"'),
('Text="28" FontSize="11"','Text="{Binding Plot.Tick4, Mode=OneWay}" FontSize="11"'),
('Text="계측 순서 →"','Text="{Binding Plot.XAxisTitle, Mode=OneWay}" a11y:BrowserAccessibility.Name="차트 X축"'),
('x:Name="PlotSurface"','x:Name="PlotSurface" a11y:BrowserAccessibility.Name="CD 분석 영역"'),
('한 픽셀에 밀집된 계측값도 전체 ID를 보존합니다. 점 / 영역 / Ctrl 선택 · 보라색: 선택','밀집된 점과 히스토그램 구간 모두 실제 계측 ID를 보존합니다. 보라색: 선택')])
edit('verification/CoreTests/CoreTests.csproj',[('    <Compile Include="../../projects/Demo.Web.Visualization/DistributionIndex.cs" Link="DistributionIndex.cs" />','    <Compile Include="../../projects/Demo.Web.Visualization/DistributionIndex.cs" Link="DistributionIndex.cs" />\n    <Compile Include="../../projects/Demo.Web.Visualization/HistogramIndex.cs" Link="HistogramIndex.cs" />')])
edit('verification/CoreTests/Program.cs',[
('        Console.WriteLine("CORE123_R6_RAW_ANALYSIS_PASS");','''        Console.WriteLine("CORE123_R6_RAW_ANALYSIS_PASS");
        // Independent raw-value grouping oracle: no pixel coordinates or production slot formula.
        var histogram = chart.Histogram;
        Assert(histogram.Count == rows.Length && histogram.BinCount == 64, "Histogram count and bound");
        var histogramLayout = new HistogramLayout(histogram);
        var allHistogramIds = new HashSet<int>();
        for (int slot = 0; slot < histogram.BinCount; slot++)
        {
            var expected = rows.Where(r => r.CD >= histogram.Lower(slot) &&
                (slot == histogram.BinCount - 1 ? r.CD <= histogram.Upper(slot) : r.CD < histogram.Upper(slot)))
                .Select(r => r.Id).ToArray();
            Assert(histogram.Ids(slot).SequenceEqual(expected), "Raw histogram bin membership/order");
            foreach (int id in expected)
                Assert(allHistogramIds.Add(id) && histogram.TryGetSlot(id, out byte found) && found == slot, "Histogram reverse index");
            int x = histogramLayout.BarLeft(slot), y = histogramLayout.BarTop(expected.Length);
            Assert(histogramLayout.Hit(x, y, x, y).SequenceEqual(expected), "Histogram raster geometry hit");
            Assert(histogramLayout.Hit(x, HistogramLayout.Baseline, x, HistogramLayout.Baseline).Length == 0, "Histogram baseline excludes blank hit");
        }
        Assert(allHistogramIds.Count == rows.Length, "Histogram ID conservation");
        Assert(histogramLayout.Hit(0, 0, 919, 229).Length == rows.Length, "Histogram region hit");
        Assert(emptyChart.Histogram.BinCount == 0 && new HistogramLayout(emptyChart.Histogram).Hit(0,0,919,229).Length == 0, "Histogram empty scope");
        Assert(oneChart.Histogram.BinCount == 1 && oneChart.Histogram.Min == rows[0].CD && oneChart.Histogram.Frequency(0) == 1, "Histogram singleton");
        Console.WriteLine("CORE123_R7_HISTOGRAM_PASS");''')])
# existing keyboard-navigation state is not selection. Use independent outline overlay without changing layout/hit testing.
project('MmsWebLab/LabTheme.xaml',[
('    <imaging:ThumbnailSelectionBrushConverter x:Key="ThumbnailSelectionBrush" NormalBrush="{StaticResource LabSurface}" SelectedBrush="{StaticResource LabSelection}" />','''    <imaging:ThumbnailSelectionBrushConverter x:Key="ThumbnailSelectionBrush" NormalBrush="{StaticResource LabSurface}" SelectedBrush="{StaticResource LabSelection}" />
    <imaging:ThumbnailSelectionBrushConverter x:Key="ThumbnailKeyboardBrush" NormalBrush="Transparent" SelectedBrush="{StaticResource LabAccent}" />''')])
project('Demo.Web.Imaging/ThumbnailCell.xaml',[
('''        </Grid>
    </Border>''','''            <Border Grid.RowSpan="4" BorderThickness="2" Margin="-2"
                    BorderBrush="{Binding IsKeyboardTarget, Mode=OneWay, Converter={StaticResource ThumbnailKeyboardBrush}}"
                    IsHitTestVisible="False"/>
        </Grid>
    </Border>''')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text());p=root/'projects'
for file,title,desc,anchors in [
('Demo.Web.Visualization/DistributionIndex.cs','원시 계측값·두 투영의 ID 인덱스','원시값으로 통계와 히스토그램을 준비하며 사분위수 배열 재정렬 전에 입력 ID와 CD의 관계를 유지한다. 기존 임시 슬롯 배열을 재사용하고 취소 및 원자적 게시 계약을 유지한다.',['private IEnumerable<int> BuildSteps','Histogram.BuildSteps','ArrayStatistics.QuantileInplace(samples, .25)','public double ColumnMean(int x)']),
('Demo.Web.Visualization/HistogramIndex.cs','원시 CD 구간 빈도와 선택 역색인','최대 64개 동일 폭 구간과 연속 ID 저장, byte 역색인으로 원시 CD 분류 및 선택을 보존한다. 그리기와 hit test가 동일한 막대 경계를 사용하며 빈 구간·빈 데이터·동일값 범위를 명시한다. 합성 데이터에 실제 공정 스펙을 부여하지 않는다.',['internal sealed class HistogramIndex','public IEnumerable<int> BuildSteps','internal readonly struct HistogramLayout']),
('Demo.Web.Visualization/DistributionPlot.cs','원시 CD 집계와 두 독립 투영','계측 순서 분포 및 원시 CD 히스토그램이 동일한 Report 선택 delta를 공유한다. 모드 전환은 준비된 인덱스를 재사용하며 빈도와 선택 건수를 같은 축에 표시한다. 추세 계산은 순서 분포에만 적용한다.',['public bool ShowTrend','double mean = _index.ColumnMean(x)','private void Commit(','private void DrawHistogramBar']),
('Demo.Web.Imaging/ThumbnailCell.xaml','가상화 셀의 선택과 탐색 표시 분리','기존 선택 배경과 독립적인 키보드 탐색 테두리를 XAML Binding으로 표시한다. 재활용 시 모델 값으로 다시 바인딩하며 입력 영역이나 원본 이미지 요청의 수명에 영향을 주지 않는다.',['Binding IsDataSelected','Binding IsKeyboardTarget'])]:
    key='review-'+file;reviews[file]={'title':title,'description':desc,'inspect':key}
    a.setdefault(key,{'source':'web'}).update(title=title,desc=desc,refs=[{'file':file,'line':1,'anchor':x} for x in anchors])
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
print('R7_PRODUCT_FILES',changed,'ADDED',added,flush=True)
