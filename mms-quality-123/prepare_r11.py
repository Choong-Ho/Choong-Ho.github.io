from pathlib import Path
import sys,zipfile,json,xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[];added=[]
def edit(f,pairs):
    path=root/f;s=path.read_text()
    for a,b in pairs:
        assert s.count(a)==1,(f,a,s.count(a));s=s.replace(a,b,1)
    path.write_text(s);changed.append(f)
    if path.suffix=='.xaml':ET.fromstring(s)
def add(f,s):
    path=root/f;assert not path.exists();path.write_text(s);added.append(f)
edit('projects/Demo.Web.Visualization/GroupComparisonIndex.cs',[
('        private readonly PagedIdIndex<int> _slotById = new PagedIdIndex<int>();','''        // 슬롯과 그룹 내부 순번을 같은 역색인에 둔다. 별도의 계측 ID 배열을
        // 생성하지 않고 다중 시리즈의 X 위치를 계산할 수 있다.
        internal readonly record struct MemberLocation(int Slot, int Ordinal);
        private readonly PagedIdIndex<MemberLocation> _locationById = new PagedIdIndex<MemberLocation>();'''),
('        public bool TryGetSlot(int id, out int slot) => _slotById.TryGetValue(id, out slot);','''        public bool TryGetLocation(int id, out MemberLocation location) => _locationById.TryGetValue(id, out location);
        public bool TryGetSlot(int id, out int slot)
        {
            bool found = TryGetLocation(id, out var location);
            slot = location.Slot;
            return found;
        }'''),
('''                    packed[cursor[slot]++] = ids[i];
                    target._slotById.Add(ids[i], slot);''','''                    int position = cursor[slot]++;
                    packed[position] = ids[i];
                    target._locationById.Add(ids[i], new MemberLocation(slot, position - starts[slot]));''')])
add('projects/Demo.Web.Visualization/GroupSeriesIndex.cs','''using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 그룹별 순번을 공통 X축에 놓는다. 원시 Y와 그룹의 연속 ID 배열은
    // 기존 인덱스를 공유하고, 추가로 보유하는 것은 점유 픽셀과 희소 X 집계뿐이다.
    internal sealed class GroupSeriesIndex
    {
        internal readonly record struct Column(int X, int Count, double Sum)
        {
            public double Mean => Sum / Count;
        }
        private GroupComparisonIndex _groups;
        private PagedIdIndex<int> _sourceBins;
        private readonly PagedIdIndex<int> _slots = new PagedIdIndex<int>();
        private int[] _keys = Array.Empty<int>();
        private Column[][] _columns = Array.Empty<Column[]>();
        public int MaximumCount { get; private set; }
        public int Count => _keys.Length;
        public IReadOnlyList<int> Keys => _keys;
        public IReadOnlyList<Column> Columns(int slot) => _columns[slot];
        public int PixelX(int ordinal) => DistributionIndex.PixelX(ordinal, MaximumCount);

        // Job/Group 키로 색을 결정하므로 제외/복원 후에도 남은 그룹의 색이 바뀌지 않는다.
        private static readonly uint[] Palette = {
            0x1d4ed8u,0x0f766eu,0xb45309u,0xb91c1cu,0x4338cau,0x047857u,
            0x0369a1u,0xa21cafu,0x9a3412u,0x4d7c0fu,0xbe185du,0x334155u,
            0x2563ebu,0x0d9488u,0x92400eu,0x991b1bu,0x6366f1u,0x15803du,
            0x0891b2u,0x86198fu,0xc2410cu,0x365314u,0x9d174du,0x475569u,
            0x1e40afu,0x115e59u,0xca8a04u,0xdc2626u,0x3730a3u,0x166534u,
            0x155e75u,0xc026d3u,0x7c2d12u,0x65a30du,0xdb2777u,0x64748bu };
        public static uint SeriesColor(GroupComparisonIndex.Key key)
        {
            long ordinal = ((long)key.Job - 1) * 3 + key.Group - 1;
            return Palette[(int)((ordinal % Palette.Length + Palette.Length) % Palette.Length)];
        }

        public IEnumerable<int> BuildSteps(GroupComparisonIndex groups, PagedIdIndex<int> sourceBins,
            int[] ids, double[] samples)
        {
            _groups = groups;
            _sourceBins = sourceBins;
            var columns = new List<Column>[groups.Count];
            for (int slot = 0; slot < groups.Count; slot++)
            {
                MaximumCount = Math.Max(MaximumCount, groups[slot].Count);
                columns[slot] = new List<Column>();
            }
            var keys = new List<int>();
            for (int i = 0; i < ids.Length; i++)
            {
                int id = ids[i];
                if (!groups.TryGetLocation(id, out var member))
                    throw new InvalidOperationException("Group member is missing.");
                int x = PixelX(member.Ordinal);
                int key = sourceBins[id] / DistributionIndex.Width * DistributionIndex.Width + x;
                if (!_slots.TryGetValue(key, out _))
                {
                    _slots.Add(key, keys.Count);
                    keys.Add(key);
                }
                var series = columns[member.Slot];
                int last = series.Count - 1;
                if (last >= 0 && series[last].X == x)
                {
                    var c = series[last];
                    series[last] = new Column(x, c.Count + 1, c.Sum + samples[i]);
                }
                else series.Add(new Column(x, 1, samples[i]));
                if ((i & 511) == 511) yield return i;
            }
            _keys = keys.ToArray();
            _columns = new Column[groups.Count][];
            for (int slot = 0; slot < groups.Count; slot++)
                _columns[slot] = columns[slot].ToArray();
        }

        public bool TryGetPixelSlot(int id, out int key, out int slot)
        {
            key = slot = 0;
            if (_groups == null || !_groups.TryGetLocation(id, out var member) ||
                !_sourceBins.TryGetValue(id, out int source)) return false;
            key = source / DistributionIndex.Width * DistributionIndex.Width + PixelX(member.Ordinal);
            return _slots.TryGetValue(key, out slot);
        }

        public int[] Hit(double x, double y, double endX, double endY)
        {
            const int width = DistributionIndex.Width, height = DistributionIndex.Height;
            if (Count == 0) return Array.Empty<int>();
            if (Math.Abs(x - endX) + Math.Abs(y - endY) < 5)
            {
                double best = 81;
                int bestSlot = int.MaxValue;
                for (int py = Math.Max(0, (int)Math.Floor(y - 9)); py <= Math.Min(height - 1, (int)Math.Ceiling(y + 9)); py++)
                for (int px = Math.Max(0, (int)Math.Floor(x - 9)); px <= Math.Min(width - 1, (int)Math.Ceiling(x + 9)); px++)
                {
                    double dx = px - x, dy = py - y, distance = dx * dx + dy * dy;
                    if (distance <= best && _slots.TryGetValue(py * width + px, out int slot) &&
                        (distance < best || slot < bestSlot))
                    {
                        best = distance;
                        bestSlot = slot;
                    }
                }
                if (bestSlot == int.MaxValue) return Array.Empty<int>();
                int key = _keys[bestSlot];
                return CollectIds(key % width, key % width, key / width, key / width);
            }
            int left = Math.Max(0, (int)Math.Ceiling(Math.Min(x, endX)));
            int right = Math.Min(width - 1, (int)Math.Floor(Math.Max(x, endX)));
            int top = Math.Max(0, (int)Math.Ceiling(Math.Min(y, endY)));
            int bottom = Math.Min(height - 1, (int)Math.Floor(Math.Max(y, endY)));
            return left <= right && top <= bottom ? CollectIds(left, right, top, bottom) : Array.Empty<int>();
        }

        // X는 각 그룹에서 단조 증가한다. 좁은 선택에서는 이분 탐색으로
        // 해당 순번 범위만 읽고, 겹친 점도 원래 ID를 전부 반환한다.
        private int LowerBound(int count, int x)
        {
            int lo = 0, hi = count;
            while (lo < hi)
            {
                int mid = lo + (hi - lo) / 2;
                if (PixelX(mid) < x) lo = mid + 1;
                else hi = mid;
            }
            return lo;
        }

        private int[] CollectIds(int left, int right, int top, int bottom)
        {
            var result = new List<int>();
            for (int slot = 0; slot < _groups.Count; slot++)
            {
                var ids = _groups.Ids(slot);
                int first = LowerBound(ids.Count, left), end = LowerBound(ids.Count, right + 1);
                for (int i = first; i < end; i++)
                {
                    int id = ids[i], py = _sourceBins[id] / DistributionIndex.Width;
                    if (py >= top && py <= bottom) result.Add(id);
                }
            }
            return result.ToArray();
        }
    }
}
''')
edit('projects/Demo.Web.Visualization/DistributionIndex.cs',[
('        public GroupComparisonIndex Groups { get; } = new GroupComparisonIndex();','''        public GroupComparisonIndex Groups { get; } = new GroupComparisonIndex();
        public GroupSeriesIndex GroupSeries { get; } = new GroupSeriesIndex();'''),
('''            foreach (var step in groupBuilder.Complete(Groups, inputIds, groupSlots))
                yield return step;
            _columnMeans = columnSums;''','''            foreach (var step in groupBuilder.Complete(Groups, inputIds, groupSlots))
                yield return step;
            foreach (var step in GroupSeries.BuildSteps(Groups, BinById, inputIds, samples))
                yield return step;
            _columnMeans = columnSums;''')])
edit('projects/Demo.Web.Visualization/DistributionPlot.cs',[
('using System.Windows.Media.Imaging;','using System.Windows.Media.Imaging;\nusing System.Windows.Media;'),
('        private int[] _groupSelectedCounts = Array.Empty<int>();','        private int[] _groupSelectedCounts = Array.Empty<int>();\n        private int[] _seriesSelectedCounts = Array.Empty<int>();'),
('''        private bool IsPointProjection => !IsHistogram && !IsGroupComparison;
        public bool HasTrend => IsPointProjection && _index.Summary.Count > 1;
        public Visibility GroupVisibility => IsGroupComparison ? Visibility.Visible : Visibility.Collapsed;''','''        private bool IsGroupSeries => _displayMode == "GroupLine";
        private bool IsPointProjection => !IsHistogram && !IsGroupComparison;
        public bool HasTrend => IsPointProjection && !IsGroupSeries && _index.Summary.Count > 1;
        public Visibility GroupVisibility => IsGroupComparison || IsGroupSeries ? Visibility.Visible : Visibility.Collapsed;
        public Visibility GroupAxisVisibility => IsGroupComparison ? Visibility.Visible : Visibility.Collapsed;
        public Visibility SeriesLegendVisibility => IsGroupSeries ? Visibility.Visible : Visibility.Collapsed;
        public sealed class SeriesLegendEntry
        {
            public string Name { get; }
            public Brush Swatch { get; }
            internal SeriesLegendEntry(GroupComparisonIndex.Key key)
            {
                Name = $"Job {key.Job} / G {key.Group}";
                uint rgb = GroupSeriesIndex.SeriesColor(key);
                Swatch = new SolidColorBrush(Color.FromArgb(255, (byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb));
            }
        }
        private SeriesLegendEntry[] _seriesLegend = Array.Empty<SeriesLegendEntry>();
        public IReadOnlyList<SeriesLegendEntry> SeriesLegend => IsGroupSeries ? _seriesLegend : Array.Empty<SeriesLegendEntry>();'''),
('            if (!IsGroupComparison) return;','            if (!IsGroupComparison && !IsGroupSeries) return;'),
('''        public string XAxisTitle => !IsHistogram ? "계측 순서 →"''','''        public string XAxisTitle => IsGroupSeries ? $"그룹 내 계측 순서 · 1 ~ {_index.GroupSeries.MaximumCount:N0}" : !IsHistogram ? "계측 순서 →"'''),
('''        public string ModeHint => IsGroupComparison ?''','''        public string ModeHint => IsGroupSeries ? "Job / Group별 독립 순번 · 색상 선: X 구간 원시 평균 · 회녹색 점: 원시 계측 · 점/영역/Ctrl 선택은 원래 ID 기준." : IsGroupComparison ?'''),
('''            OnPropertyChanged(nameof(GroupVisibility));
            OnPropertyChanged(nameof(OrdinaryAxisVisibility));''','''            OnPropertyChanged(nameof(GroupVisibility));
            OnPropertyChanged(nameof(GroupAxisVisibility));
            OnPropertyChanged(nameof(SeriesLegendVisibility));
            OnPropertyChanged(nameof(SeriesLegend));
            OnPropertyChanged(nameof(OrdinaryAxisVisibility));'''),
('''"Histogram", "GroupMean" };''','''"Histogram", "GroupMean", "GroupLine" };'''),
('''value != "DigitalLine" && value != "Impuls" && value != "Histogram" && value != "GroupMean")) return;
                bool changeProjection = IsHistogram != (value == "Histogram") || IsGroupComparison != (value == "GroupMean");''','''value != "DigitalLine" && value != "Impuls" && value != "Histogram" && value != "GroupMean" && value != "GroupLine")) return;
                bool changeProjection = IsHistogram != (value == "Histogram") || IsGroupComparison != (value == "GroupMean") || IsGroupSeries != (value == "GroupLine");'''),
('''            _groupSelectedCounts = new int[index.Groups.Count];
            var labels = new string[index.Groups.Count];
            for (int slot = 0; slot < labels.Length; slot++) labels[slot] = (slot + 1).ToString("D2");
            _groupLabels = labels;''','''            _groupSelectedCounts = new int[index.Groups.Count];
            _seriesSelectedCounts = new int[index.GroupSeries.Count];
            var labels = new string[index.Groups.Count];
            var legend = new SeriesLegendEntry[index.Groups.Count];
            for (int slot = 0; slot < labels.Length; slot++)
            {
                labels[slot] = (slot + 1).ToString("D2");
                legend[slot] = new SeriesLegendEntry(index.Groups[slot].Key);
            }
            _groupLabels = labels;
            _seriesLegend = legend;'''),
('''            else if (IsHistogram)
            {
                var histogram = _index.Histogram;''','''            else if (IsGroupSeries)
            {
                var series = _index.GroupSeries;
                foreach (int key in series.Keys) Draw(bitmap, key, 1, point);
                for (int slot = 0; slot < _index.Groups.Count; slot++)
                {
                    int ink = RasterColor.FromRgb(GroupSeriesIndex.SeriesColor(_index.Groups[slot].Key));
                    int previousX = -1, previousY = 0;
                    foreach (var column in series.Columns(slot))
                    {
                        int y = DistributionIndex.PixelY(column.Mean);
                        if (previousX >= 0) DrawLine(bitmap, previousX, previousY, column.X, y, ink);
                        Draw(bitmap, y * Width + column.X, 0, ink);
                        previousX = column.X;
                        previousY = y;
                    }
                }
            }
            else if (IsHistogram)
            {
                var histogram = _index.Histogram;'''),
('''            Array.Clear(_groupSelectedCounts, 0, _groupSelectedCounts.Length);
            if (selected != null)''','''            Array.Clear(_groupSelectedCounts, 0, _groupSelectedCounts.Length);
            Array.Clear(_seriesSelectedCounts, 0, _seriesSelectedCounts.Length);
            if (selected != null)'''),
('''            if (changed)
            {
                PublishGroupStatistics();''','''            // 여러 원시 ID가 같은 시리즈 픽셀을 공유할 때 픽셀의 점유 여부는
            // 그대로여도 그룹별 선택 건수는 달라질 수 있다.
            if (IsGroupSeries) PublishGroupStatistics();
            if (changed)
            {
                if (!IsGroupSeries) PublishGroupStatistics();'''),
('''            for (int slot = 0; slot < _selectedCounts.Length; slot++)
            {
                if (_selectedCounts[slot] > 0)
                {
                    PaintSelection(_index.Bins.Keys[slot], 1);
                }
            }''','''            var counts = IsGroupSeries ? _seriesSelectedCounts : _selectedCounts;
            var keys = IsGroupSeries ? _index.GroupSeries.Keys : _index.Bins.Keys;
            for (int slot = 0; slot < counts.Length; slot++)
            {
                if (counts[slot] > 0) PaintSelection(keys[slot], 1);
            }'''),
('''            _groupSelectedCounts[groupSlot] = groupCount;
            int oldCount = _selectedCounts[slot];''','''            _groupSelectedCounts[groupSlot] = groupCount;
            if (!_index.GroupSeries.TryGetPixelSlot(id, out int seriesKey, out int seriesSlot))
                throw new InvalidOperationException("Group series index is out of sync.");
            int oldSeriesCount = _seriesSelectedCounts[seriesSlot];
            int seriesCount = oldSeriesCount + direction;
            if (seriesCount < 0) throw new InvalidOperationException("Group series selection is out of sync.");
            _seriesSelectedCounts[seriesSlot] = seriesCount;
            int oldCount = _selectedCounts[slot];'''),
('''            if (!IsPointProjection) return true;
            if ((oldCount == 0) == (count == 0))''','''            if (!IsPointProjection) return true;
            if (IsGroupSeries)
            {
                key = seriesKey;
                oldCount = oldSeriesCount;
                count = seriesCount;
            }
            if ((oldCount == 0) == (count == 0))'''),
('''            : IsHistogram ? new HistogramLayout(_index.Histogram).Hit(x, y, endX, endY)
            : _index.Hit(x, y, endX, endY);''','''            : IsHistogram ? new HistogramLayout(_index.Histogram).Hit(x, y, endX, endY)
            : IsGroupSeries ? _index.GroupSeries.Hit(x, y, endX, endY)
            : _index.Hit(x, y, endX, endY);'''),
('''            _groupSelectedCounts = Array.Empty<int>();
            _groupLabels = Array.Empty<string>();''','''            _groupSelectedCounts = Array.Empty<int>();
            _seriesSelectedCounts = Array.Empty<int>();
            _groupLabels = Array.Empty<string>();
            _seriesLegend = Array.Empty<SeriesLegendEntry>();''')])
# Replace separate visibility for category axis; legend binds to actual raster color.
edit('projects/MmsWebLab/ChartPanelView.xaml',[
('''Visibility="{Binding Plot.GroupVisibility, Mode=OneWay}" a11y:BrowserAccessibility.Name="그룹 축 번호"''','''Visibility="{Binding Plot.GroupAxisVisibility, Mode=OneWay}" a11y:BrowserAccessibility.Name="그룹 축 번호"'''),
('''        <Border Visibility="{Binding Plot.GroupVisibility, Mode=OneWay}"''','''        <ScrollViewer Visibility="{Binding Plot.SeriesLegendVisibility, Mode=OneWay}" MaxHeight="96" VerticalScrollBarVisibility="Auto" Margin="0,4">
            <ItemsControl ItemsSource="{Binding Plot.SeriesLegend, Mode=OneWay}" a11y:BrowserAccessibility.Name="다중 시리즈 범례">
                <ItemsControl.ItemsPanel><ItemsPanelTemplate><WrapPanel/></ItemsPanelTemplate></ItemsControl.ItemsPanel>
                <ItemsControl.ItemTemplate>
                    <DataTemplate>
                        <StackPanel Orientation="Horizontal" Margin="0,2,12,2">
                            <Border Width="14" Height="4" Background="{Binding Swatch, Mode=OneTime}" Margin="0,0,4,0" VerticalAlignment="Center"/>
                            <TextBlock Text="{Binding Name, Mode=OneTime}" FontSize="11" VerticalAlignment="Center"/>
                        </StackPanel>
                    </DataTemplate>
                </ItemsControl.ItemTemplate>
            </ItemsControl>
        </ScrollViewer>
        <Border Visibility="{Binding Plot.GroupVisibility, Mode=OneWay}"''')])
edit('projects/Demo.Web.Visualization/Demo.Web.Visualization.csproj',[
('    <Compile Include="GroupComparisonIndex.cs" />','    <Compile Include="GroupComparisonIndex.cs" />\n    <Compile Include="GroupSeriesIndex.cs" />')])
edit('verification/CoreTests/CoreTests.csproj',[
('    <Compile Include="../../projects/Demo.Web.Visualization/GroupComparisonIndex.cs" Link="GroupComparisonIndex.cs" />','    <Compile Include="../../projects/Demo.Web.Visualization/GroupComparisonIndex.cs" Link="GroupComparisonIndex.cs" />\n    <Compile Include="../../projects/Demo.Web.Visualization/GroupSeriesIndex.cs" Link="GroupSeriesIndex.cs" />')])
edit('verification/CoreTests/Program.cs',[
('        Console.WriteLine("CORE123_R10_GROUP_ANALYSIS_PASS");','''        Console.WriteLine("CORE123_R10_GROUP_ANALYSIS_PASS");
        // 독립 원시값 oracle: 공통 축은 가장 긴 그룹의 순번 길이를 사용한다.
        var seriesIndex = chart.GroupSeries;
        int seriesMaximum = groupOracle.Max(g => g.Count());
        Assert(seriesIndex.MaximumCount == seriesMaximum, "Series common ordinal domain");
        var seriesOracle = new Dictionary<int, int>();
        for (int seriesSlot = 0; seriesSlot < groupOracle.Length; seriesSlot++)
        {
            var source = groupOracle[seriesSlot].Select((row, ordinal) => (Row: row,
                X: (int)Math.Round(36 + (double)ordinal / Math.Max(1, seriesMaximum - 1) * 865),
                Y: Math.Clamp((int)Math.Round(25 + (36 - row.CD) * 22.5), 0, 229))).ToArray();
            var expectedColumns = source.GroupBy(v => v.X).ToArray();
            var seriesColumns = seriesIndex.Columns(seriesSlot);
            Assert(seriesColumns.Count == expectedColumns.Length, "Sparse series columns");
            for (int columnIndex = 0; columnIndex < expectedColumns.Length; columnIndex++)
            {
                var expected = expectedColumns[columnIndex];
                var actual = seriesColumns[columnIndex];
                Assert(actual.X == expected.Key && actual.Count == expected.Count() &&
                    Math.Abs(actual.Mean - expected.Average(v => v.Row.CD)) < 1e-10, "Raw group column mean");
            }
            foreach (var value in source)
            {
                int key = value.Y * 920 + value.X;
                seriesOracle.Add(value.Row.Id, key);
                Assert(seriesIndex.TryGetPixelSlot(value.Row.Id, out int actualKey, out int actualSlot) &&
                    actualKey == key && seriesIndex.Keys[actualSlot] == key, "Group ordinal raw ID projection");
            }
        }
        Assert(seriesIndex.Count == seriesOracle.Values.Distinct().Count() && seriesOracle.Count == rows.Length, "All series IDs conserved");
        Assert(seriesIndex.Hit(0, 0, 919, 229).ToHashSet().SetEquals(seriesOracle.Keys), "All series region IDs");
        foreach (var rect in new[] {(90, 60, 340, 170), (410, 75, 450, 135), (0, 0, 20, 229), (900, 50, 905, 220)})
        {
            var expected = seriesOracle.Where(v => v.Value % 920 >= rect.Item1 && v.Value % 920 <= rect.Item3 &&
                v.Value / 920 >= rect.Item2 && v.Value / 920 <= rect.Item4).Select(v => v.Key);
            Assert(seriesIndex.Hit(rect.Item1, rect.Item2, rect.Item3, rect.Item4).ToHashSet().SetEquals(expected), "Exact grouped region IDs");
        }
        foreach (int key in seriesIndex.Keys.Take(20))
            Assert(seriesIndex.Hit(key % 920, key / 920, key % 920, key / 920).ToHashSet().SetEquals(
                seriesOracle.Where(v => v.Value == key).Select(v => v.Key)), "Overlapping group pixels preserve every ID");
        Assert(emptyChart.GroupSeries.Count == 0 && emptyChart.GroupSeries.Hit(0,0,919,229).Length == 0 &&
            oneChart.GroupSeries.MaximumCount == 1 && oneChart.GroupSeries.Hit(0,0,919,229).SequenceEqual(new[] {rows[0].Id}), "Empty and singleton series");
        Console.WriteLine($"CORE123_R11_GROUP_SERIES_PASS rows={rows.Length} groups={groupOracle.Length} occupied={seriesIndex.Count}");''')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
for file,title,desc,anchors in [
('Demo.Web.Visualization/GroupSeriesIndex.cs','다중 시리즈 원시 계측 투영과 순번 범위 선택','Job/Group별 독립 순번을 공통 X축에 투영한다. 원래 그룹 ID 배열과 기존 CD 픽셀 Y 역색인을 공유하며 추가 ID 배열 없이 희소 X 평균과 점유 픽셀만 보유한다. X의 단조성을 이용한 이분 탐색으로 필요한 계측 범위만 읽으며 겹친 모든 ID를 보존한다. 색은 그룹 키에 고정된다.', ['internal sealed class GroupSeriesIndex','public IEnumerable<int> BuildSteps','private int LowerBound','private int[] CollectIds']),
('Demo.Web.Visualization/GroupComparisonIndex.cs','복합 그룹의 원시 CD 집계 및 선택 역색인','Job/Group별 연속 ID 배열과 슬롯·그룹 내부 순번을 같은 역색인으로 공유한다. 평균/범위 및 다중 시리즈 투영이 동일한 원시 ID를 사용한다.', ['public bool TryGetLocation','public IEnumerable<int> Complete(']),
('Demo.Web.Visualization/DistributionIndex.cs','원시 CD 분석 인덱스','한 번 원본을 열거하여 분포·히스토그램·그룹 통계·그룹 순번 시리즈의 인덱스를 취소 가능한 준비 단계에서 확정한다. 그룹 시리즈는 ID와 원래 Y 역색인을 공유하고 사분위수 계산 전에 원시값을 이용한다.', ['GroupSeries.BuildSteps']),
('Demo.Web.Visualization/DistributionPlot.cs','원시 CD 투영 및 선택 레이어','분포·히스토그램·그룹 비교·다중 시리즈가 하나의 Report 선택 권위를 공유한다. 그룹 선은 원시 X 구간 평균이며 점은 원시 계측 위치다. 각 투영의 선택 카운트와 점유 픽셀을 독립 유지하고, 그룹 통계는 점유가 바뀌지 않는 ID 변경도 반영한다.', ['private void RenderBase()','private bool ChangeSelection(','public IReadOnlyList<SeriesLegendEntry> SeriesLegend'])]:
    key='review-'+file
    if key in a:
        a[key]['desc']=desc;reviews[file]['description']=desc
        existing={r['anchor'] for r in a[key]['refs']}
        a[key]['refs'] += [{'file':file,'line':1,'anchor':anchor} for anchor in anchors if anchor not in existing]
    else:
        reviews[file]={'title':title,'description':desc,'inspect':key}
        a[key]={'title':title,'type':'코드 리뷰','desc':desc,'source':'web','refs':[{'file':file,'line':1,'anchor':anchor} for anchor in anchors]}
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines();hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
    for n in added:out.writestr(n,(root/n).read_bytes())
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2));z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R11_PRODUCT_FILES',changed,'ADDED',added)
