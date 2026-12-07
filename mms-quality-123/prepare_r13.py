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
('        private Trend[] _trends = Array.Empty<Trend>();','''        private Trend[] _trends = Array.Empty<Trend>();
        private PolynomialTrend[] _quadratic = Array.Empty<PolynomialTrend>();
        private PolynomialTrend[] _cubic = Array.Empty<PolynomialTrend>();

        // Discrete orthogonal basis on the symmetric normalized ordinal domain.
        // Only six accumulated moments per group; no second copy of raw samples.
        internal readonly record struct PolynomialTrend(int Degree, double Mean, double Linear,
            double Quadratic, double Cubic, double MeanSquare, double CubicRatio, double RSquared)
        {
            public double Evaluate(double t) => Mean + Linear * t +
                Quadratic * (t*t - MeanSquare) + Cubic * (t*t*t - CubicRatio*t);
        }

        private struct Moments
        {
            private double _s2, _s4, _s6, _v1, _v2, _v3;

            public void Add(double t, double residual)
            {
                double t2 = t*t;
                _s2 += t2; _s4 += t2*t2; _s6 += t2*t2*t2;
                _v1 += t*residual; _v2 += t2*residual; _v3 += t2*t*residual;
            }

            public PolynomialTrend Fit(int degree, int count, double mean, double yy)
            {
                if (count <= degree || _s2 <= 0) return default;
                double m2 = _s2 / count;
                double norm2 = _s4 - _s2*m2;
                double ratio = _s4 / _s2;
                double norm3 = _s6 - _s4*ratio;
                if (norm2 <= 1e-12 || (degree == 3 && norm3 <= 1e-12)) return default;
                double c1 = _v1 / _s2, c2 = _v2 / norm2;
                double v3 = _v3 - ratio*_v1;
                double c3 = degree == 3 ? v3 / norm3 : 0;
                double explained = c1*_v1 + c2*_v2 + c3*v3;
                double r2 = yy > 0 ? Math.Clamp(explained/yy, 0, 1) : 0;
                return new PolynomialTrend(degree, mean, c1, c2, c3, m2, ratio, r2);
            }
        }

        public PolynomialTrend PolynomialAt(int slot, int degree) =>
            degree == 2 ? _quadratic[slot] : _cubic[slot];'''),
('            var centeredXY = new double[groups.Count];','''            var centeredXY = new double[groups.Count];
            var moments = new Moments[groups.Count];'''),
('''                centeredXY[member.Slot] += (member.Ordinal - (statistics.Count - 1) * .5) *
                    (samples[i] - statistics.Mean);''','''                double centered = member.Ordinal - (statistics.Count - 1) * .5;
                double residual = samples[i] - statistics.Mean;
                centeredXY[member.Slot] += centered * residual;
                if (statistics.Count > 2)
                    moments[member.Slot].Add(2 * centered / (statistics.Count - 1), residual);'''),
('            _trends = new Trend[groups.Count];','''            _trends = new Trend[groups.Count];
            _quadratic = new PolynomialTrend[groups.Count];
            _cubic = new PolynomialTrend[groups.Count];'''),
('                _trends[slot] = new Trend(group.Mean - half, group.Mean + half, slope, r2);','''                _trends[slot] = new Trend(group.Mean - half, group.Mean + half, slope, r2);
                _quadratic[slot] = moments[slot].Fit(2, group.Count, group.Mean, yy);
                _cubic[slot] = moments[slot].Fit(3, group.Count, group.Mean, yy);'''),
('        public int[] Hit(double x, double y, double endX, double endY)','''        public IEnumerable<int> VisibleKeys(int focusSlot)
        {
            if (focusSlot < 0)
            {
                foreach (int key in _keys) yield return key;
                yield break;
            }
            if (_groups == null || focusSlot >= _groups.Count) yield break;
            foreach (int id in _groups.Ids(focusSlot))
                if (TryGetPixelSlot(id, out int key, out _)) yield return key;
        }

        public int[] Hit(double x, double y, double endX, double endY, int focusSlot = -1)'''),
('            if (Count == 0) return Array.Empty<int>();','''            if (Count == 0 || focusSlot >= _groups.Count) return Array.Empty<int>();'''),
('''                for (int py = Math.Max(0, (int)Math.Floor(y - 9));''','''                if (focusSlot >= 0)
                {
                    var ids = _groups.Ids(focusSlot);
                    int first = LowerBound(ids.Count, (int)Math.Floor(x - 9));
                    int end = LowerBound(ids.Count, (int)Math.Ceiling(x + 9) + 1);
                    for (int i = first; i < end; i++)
                    {
                        if (!TryGetPixelSlot(ids[i], out int candidateKey, out int slot)) continue;
                        double dx = candidateKey % width - x, dy = candidateKey / width - y, distance = dx*dx + dy*dy;
                        if (distance <= best && (distance < best || slot < bestSlot))
                        { best = distance; bestSlot = slot; }
                    }
                }
                else
                for (int py = Math.Max(0, (int)Math.Floor(y - 9));'''),
('return CollectIds(key % width, key % width, key / width, key / width);','return CollectIds(key % width, key % width, key / width, key / width, focusSlot);'),
('CollectIds(left, right, top, bottom) : Array.Empty<int>();','CollectIds(left, right, top, bottom, focusSlot) : Array.Empty<int>();'),
('private int[] CollectIds(int left, int right, int top, int bottom)','private int[] CollectIds(int left, int right, int top, int bottom, int focusSlot)'),
('''            for (int slot = 0; slot < _groups.Count; slot++)
            {
                var ids = _groups.Ids(slot);''','''            int startSlot = focusSlot < 0 ? 0 : focusSlot;
            int endSlot = focusSlot < 0 ? _groups.Count : focusSlot + 1;
            for (int slot = startSlot; slot < endSlot; slot++)
            {
                var ids = _groups.Ids(slot);''')])
edit('projects/Demo.Web.Visualization/DistributionPlot.cs',[
('using System.Collections.Generic;','using System.Collections.Generic;\nusing System.Collections;'),
('        private int[] _seriesSelectedCounts = Array.Empty<int>();','''        private int[] _seriesSelectedCounts = Array.Empty<int>();
        // Membership is a derived bitset, not another selection authority.
        // It retains hidden selections when the display projection is narrowed.
        private BitArray[] _selectedMembers = Array.Empty<BitArray>();
        private int[] _focusedSeriesCounts = Array.Empty<int>();
        private int _focusSlot = -1;
        private const string AllGroups = "모든 그룹";
        private string[] _focusChoices = new[] { AllGroups };
        private int _trendDegree = 1;'''),
('        public string TrendTitle => IsGroupSeries ? "그룹별 선형 추세선" : "선형 추세선";','''        public string TrendTitle => IsGroupSeries ? $"그룹별 {GroupTrendMode} 추세선" : "선형 추세선";
        public IReadOnlyList<string> FocusChoices => _focusChoices;
        public string FocusSeries
        {
            get => _focusChoices[_focusSlot + 1];
            set
            {
                int choice = Array.IndexOf(_focusChoices, value);
                if (_disposed || choice < 0 || choice - 1 == _focusSlot) return;
                _focusSlot = choice - 1;
                RebuildFocusCounts();
                if (IsGroupSeries)
                {
                    RenderBase();
                    if (_active) { PopulateSelectionLayer(); PublishSelection(); }
                    else _selectionNeedsPublish = true;
                }
                OnPropertyChanged(nameof(FocusSeries));
                OnPropertyChanged(nameof(GroupTrendStatistics));
            }
        }
        public IReadOnlyList<string> GroupTrendModes { get; } = new[] { "선형", "2차", "3차" };
        public string GroupTrendMode
        {
            get => GroupTrendModes[_trendDegree - 1];
            set
            {
                int degree = value == "선형" ? 1 : value == "2차" ? 2 : value == "3차" ? 3 : 0;
                if (_disposed || degree == 0 || degree == _trendDegree) return;
                _trendDegree = degree;
                if (IsGroupSeries && _showTrend) RenderBase();
                OnPropertyChanged(nameof(GroupTrendMode));
                OnPropertyChanged(nameof(TrendTitle));
                OnPropertyChanged(nameof(GroupTrendStatistics));
            }
        }

        private void RebuildFocusCounts()
        {
            if (_focusSlot < 0)
            {
                _focusedSeriesCounts = Array.Empty<int>();
                return;
            }
            if (_focusedSeriesCounts.Length != _index.GroupSeries.Count)
                _focusedSeriesCounts = new int[_index.GroupSeries.Count];
            else Array.Clear(_focusedSeriesCounts, 0, _focusedSeriesCounts.Length);
            var ids = _index.Groups.Ids(_focusSlot);
            for (int i = 0; i < ids.Count; i++)
                if (_selectedMembers[_focusSlot][i] &&
                    _index.GroupSeries.TryGetPixelSlot(ids[i], out _, out int slot))
                    _focusedSeriesCounts[slot]++;
        }'''),
('''                for (int slot = 0; slot < _index.Groups.Count; slot++)
                {
                    var group = _index.Groups[slot];''','''                for (int slot = 0; slot < _index.Groups.Count; slot++)
                {
                    if (_focusSlot >= 0 && slot != _focusSlot) continue;
                    var group = _index.Groups[slot];'''),
('''                    text.Append(group.Count < 2 ? "추세 계산에 필요한 계측값 없음" :
                        $"ΔCD/계측 1,000건 {trend.Slope * 1000:F4} · R² {trend.RSquared:F4}");''','''                    if (_trendDegree == 1)
                        text.Append(group.Count < 2 ? "추세 계산에 필요한 계측값 없음" :
                            $"ΔCD/계측 1,000건 {trend.Slope * 1000:F4} · R² {trend.RSquared:F4}");
                    else
                    {
                        var polynomial = _index.GroupSeries.PolynomialAt(slot, _trendDegree);
                        text.Append(polynomial.Degree == 0 ? "추세 계산에 필요한 계측값 없음" :
                            $"{_trendDegree}차 추세 · R² {polynomial.RSquared:F4}");
                    }'''),
('점선: 그룹별 선형 추세(선택 시) · 회녹색 점: 원시 계측 · 점/영역/Ctrl 선택은 원래 ID 기준.','점선: 선택한 추세 · 회녹색 점: 원시 계측 · 그룹 집중 표시는 차트와 차트 입력만 제한하며 Report 선택 및 통계는 유지.'),
('            OnPropertyChanged(nameof(SeriesTicks));','''            OnPropertyChanged(nameof(SeriesTicks));
            OnPropertyChanged(nameof(FocusChoices));
            OnPropertyChanged(nameof(FocusSeries));'''),
('''            _index = index;
            _selectedCounts''','''            string previousFocus = FocusSeries;
            _index = index;
            _selectedCounts'''),
('''            var labels = new string[index.Groups.Count];
            var legend''','''            _selectedMembers = new BitArray[index.Groups.Count];
            _focusedSeriesCounts = Array.Empty<int>();
            _focusChoices = new string[index.Groups.Count + 1];
            _focusChoices[0] = AllGroups;
            var labels = new string[index.Groups.Count];
            var legend'''),
('''                legend[slot] = new SeriesLegendEntry(index.Groups[slot].Key);''','''                legend[slot] = new SeriesLegendEntry(index.Groups[slot].Key);
                _focusChoices[slot + 1] = legend[slot].Name;
                _selectedMembers[slot] = new BitArray(index.Groups[slot].Count);'''),
('''            _seriesLegend = legend;
            RenderBase();''','''            _seriesLegend = legend;
            _focusSlot = Math.Max(-1, Array.IndexOf(_focusChoices, previousFocus) - 1);
            RebuildFocusCounts();
            RenderBase();'''),
('foreach (int key in series.Keys) Draw(bitmap, key, 1, point);','foreach (int key in series.VisibleKeys(_focusSlot)) Draw(bitmap, key, 1, point);'),
('''                    int ink = RasterColor.FromRgb(GroupSeriesIndex.SeriesColor(_index.Groups[slot].Key));''','''                    if (_focusSlot >= 0 && slot != _focusSlot) continue;
                    int ink = RasterColor.FromRgb(GroupSeriesIndex.SeriesColor(_index.Groups[slot].Key));'''),
('''                    if (_showTrend && count > 1)
                    {
                        var trend = series.TrendAt(slot);''','''                    if (_showTrend && count > _trendDegree)
                    {
                        var trend = series.TrendAt(slot);
                        var polynomial = _trendDegree == 1 ? default : series.PolynomialAt(slot, _trendDegree);
                        if (_trendDegree != 1 && polynomial.Degree == 0) continue;'''),
('''                            int y1 = DistributionIndex.PixelY(trend.Start + (trend.End - trend.Start) * (x - left) / domain);
                            int y2 = DistributionIndex.PixelY(trend.Start + (trend.End - trend.Start) * (end - left) / domain);
                            DrawLine(bitmap, x, y1, end, y2, ink);''','''                            double Value(int px)
                            {
                                double fraction = (px - left) / domain;
                                return _trendDegree == 1 ? trend.Start + (trend.End - trend.Start) * fraction :
                                    polynomial.Evaluate(2*fraction - 1);
                            }
                            int y1 = DistributionIndex.PixelY(Value(x));
                            int y2 = DistributionIndex.PixelY(Value(end));
                            DrawLine(bitmap, x, y1, end, y2, ink);'''),
('''            Array.Clear(_seriesSelectedCounts, 0, _seriesSelectedCounts.Length);
            if (selected != null)''','''            Array.Clear(_seriesSelectedCounts, 0, _seriesSelectedCounts.Length);
            Array.Clear(_focusedSeriesCounts, 0, _focusedSeriesCounts.Length);
            foreach (var membership in _selectedMembers) membership.SetAll(false);
            if (selected != null)'''),
('''            var counts = IsGroupSeries ? _seriesSelectedCounts : _selectedCounts;''','''            var counts = IsGroupSeries ? (_focusSlot < 0 ? _seriesSelectedCounts : _focusedSeriesCounts) : _selectedCounts;'''),
('''            if (!_index.Groups.TryGetSlot(id, out int groupSlot))
                throw new InvalidOperationException("Group index is out of sync.");
            int groupCount''','''            if (!_index.Groups.TryGetLocation(id, out var location))
                throw new InvalidOperationException("Group index is out of sync.");
            int groupSlot = location.Slot;
            bool selecting = direction > 0;
            if (_selectedMembers[groupSlot][location.Ordinal] == selecting)
                throw new InvalidOperationException("Group member selection is out of sync.");
            _selectedMembers[groupSlot][location.Ordinal] = selecting;
            int groupCount'''),
('''            _seriesSelectedCounts[seriesSlot] = seriesCount;
            int oldCount''','''            _seriesSelectedCounts[seriesSlot] = seriesCount;
            int oldFocusedCount = 0, focusedCount = 0;
            if (_focusSlot == groupSlot)
            {
                oldFocusedCount = _focusedSeriesCounts[seriesSlot];
                focusedCount = oldFocusedCount + direction;
                if (focusedCount < 0) throw new InvalidOperationException("Focused selection is out of sync.");
                _focusedSeriesCounts[seriesSlot] = focusedCount;
            }
            int oldCount'''),
('''                key = seriesKey;
                oldCount = oldSeriesCount;
                count = seriesCount;''','''                if (_focusSlot >= 0 && _focusSlot != groupSlot) return false;
                key = seriesKey;
                oldCount = _focusSlot < 0 ? oldSeriesCount : oldFocusedCount;
                count = _focusSlot < 0 ? seriesCount : focusedCount;'''),
('_index.GroupSeries.Hit(x, y, endX, endY)','_index.GroupSeries.Hit(x, y, endX, endY, _focusSlot)'),
('''            _seriesSelectedCounts = Array.Empty<int>();
            _groupLabels''','''            _seriesSelectedCounts = Array.Empty<int>();
            _selectedMembers = Array.Empty<BitArray>();
            _focusedSeriesCounts = Array.Empty<int>();
            _focusChoices = new[] { AllGroups };
            _focusSlot = -1;
            _groupLabels''')])
edit('projects/MmsWebLab/ChartPanelView.xaml',[
('''            <CheckBox Content="{Binding Plot.TrendTitle, Mode=OneWay}"''','''            <StackPanel Style="{StaticResource LabFieldGroup}" Visibility="{Binding Plot.SeriesLegendVisibility, Mode=OneWay}">
                <TextBlock Text="표시 그룹" Style="{StaticResource LabFieldLabel}"/>
                <ComboBox Width="140" ItemsSource="{Binding Plot.FocusChoices, Mode=OneWay}" SelectedItem="{Binding Plot.FocusSeries, Mode=TwoWay}" a11y:BrowserAccessibility.Name="표시 그룹"/>
            </StackPanel>
            <StackPanel Style="{StaticResource LabFieldGroup}" Visibility="{Binding Plot.SeriesLegendVisibility, Mode=OneWay}">
                <TextBlock Text="추세 유형" Style="{StaticResource LabFieldLabel}"/>
                <ComboBox Width="82" ItemsSource="{Binding Plot.GroupTrendModes, Mode=OneTime}" SelectedItem="{Binding Plot.GroupTrendMode, Mode=TwoWay}" a11y:BrowserAccessibility.Name="그룹 추세 유형"/>
            </StackPanel>
            <CheckBox Content="{Binding Plot.TrendTitle, Mode=OneWay}"''')])
edit('verification/CoreTests/Program.cs',[
('        Console.WriteLine("CORE123_R12_GROUP_TREND_AXIS_PASS");','''        Console.WriteLine("CORE123_R12_GROUP_TREND_AXIS_PASS");
        for (int slot = 0; slot < groupOracle.Length; slot++)
        {
            var members = groupOracle[slot].ToArray();
            Assert(seriesIndex.Hit(0,0,919,229,slot).ToHashSet().SetEquals(members.Select(v=>v.Id)),
                "Focused series only original IDs");
            var keys = members.Select(v=>seriesOracle[v.Id]).ToHashSet();
            Assert(seriesIndex.VisibleKeys(slot).ToHashSet().SetEquals(keys),"Focused visible raster keys");
            foreach (int key in keys.Take(5))
                Assert(seriesIndex.Hit(key%920,key/920,key%920,key/920,slot).ToHashSet().SetEquals(
                    members.Where(v=>seriesOracle[v.Id]==key).Select(v=>v.Id)), "Focused overlapping IDs");
            var values = members.Select(v=>v.CD).ToArray();
            var ts = Enumerable.Range(0,values.Length).Select(i=>2.0*i/(values.Length-1)-1).ToArray();
            for (int degree = 2; degree <= 3; degree++)
            {
                var polynomial = seriesIndex.PolynomialAt(slot,degree);
                var coefficients = MathNet.Numerics.Fit.Polynomial(ts,values,degree);
                double Ref(double t) => coefficients.Select((v,i)=>v*Math.Pow(t,i)).Sum();
                double mean = values.Average();
                double total = values.Select(v=>Math.Pow(v-mean,2)).Sum();
                double error = values.Select((v,i)=>Math.Pow(v-Ref(ts[i]),2)).Sum();
                Assert(polynomial.Degree == degree && Math.Abs(polynomial.RSquared-(1-error/total))<1e-8,
                    "Independent QR polynomial R2");
                foreach(double t in new[]{-1.0,-.41,0,.27,1})
                    Assert(Math.Abs(polynomial.Evaluate(t)-Ref(t))<1e-8,"Independent raw polynomial prediction");
            }
        }
        Assert(oneChart.GroupSeries.PolynomialAt(0,2).Degree==0 && oneChart.GroupSeries.PolynomialAt(0,3).Degree==0,
            "Insufficient observations do not produce polynomial");
        Console.WriteLine("CORE123_R13_FOCUS_POLYNOMIAL_PASS");''')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
for file,desc,anchors in [
('Demo.Web.Visualization/GroupSeriesIndex.cs','그룹 순번 및 공통 원시 ID 역색인, 집중 표시의 실제 픽셀/입력 범위, 원시값의 정규화 직교 기저 누적 모멘트로 2·3차 최소제곱 추세를 계산한다. 전체 원시 ID 사본을 다시 만들지 않으며 표본 부족의 경우 곡선을 표시하지 않는다.', ['public PolynomialTrend PolynomialAt','public IEnumerable<int> VisibleKeys','public int[] Hit(']),
('Demo.Web.Visualization/DistributionPlot.cs','그룹 집중 표시는 원래 Report의 선택/통계를 변경하지 않는다. 그룹 내 순번의 파생 bitset과 집중 픽셀 참조 개수를 이용하여 숨은 그룹의 선택까지 유지하고 현재 표시 범위만 입력 및 강조에 반영한다. 전역/그룹별 선형·다항 추세의 표현도 분리한다.', ['public string FocusSeries','private void RebuildFocusCounts','public string GroupTrendMode'])]:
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
print('R13_PRODUCT_AND_TEST_FILES',changed)
