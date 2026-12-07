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
add('projects/Demo.Web.Visualization/GroupComparisonIndex.cs','''using System;
using System.Collections.Generic;
using IndependentDemo.Core;
using MathNet.Numerics.Statistics;

namespace MmsWebLab
{
    // Job과 데이터 처리 그룹의 복합 키를 보존한다. 분석 범위에 포함된 ID만
    // 연속 배열에 한 번 저장하고, 선택 변경은 역색인을 통해 해당 그룹에 반영한다.
    internal sealed class GroupComparisonIndex
    {
        internal readonly record struct Key(int Job, int Group) : IComparable<Key>
        {
            public int CompareTo(Key other)
            {
                int job = Job.CompareTo(other.Job);
                return job != 0 ? job : Group.CompareTo(other.Group);
            }
        }

        internal readonly record struct Statistics(Key Key, int Count, double Mean,
            double Minimum, double Maximum, double ThreeSigma);

        private Statistics[] _groups = Array.Empty<Statistics>();
        private int[] _starts = new int[1];
        private int[] _ids = Array.Empty<int>();
        private readonly PagedIdIndex<int> _slotById = new PagedIdIndex<int>();
        public int Count => _groups.Length;
        public int StoredIds => _ids.Length;
        public Statistics this[int slot] => _groups[slot];
        public bool TryGetSlot(int id, out int slot) => _slotById.TryGetValue(id, out slot);
        public ArraySegment<int> Ids(int slot) => new ArraySegment<int>(_ids, _starts[slot], _groups[slot].Count);

        // Builder는 준비 단계의 임시 객체다. 정렬·역색인 확정 후에는 원본 행이나
        // 그룹별 임시 목록을 보유하지 않는다. 기존 ID 수집 배열과 함께 순회한다.
        internal sealed class Builder
        {
            private readonly Dictionary<Key, int> _slots = new Dictionary<Key, int>();
            private readonly List<Key> _keys = new List<Key>();
            private readonly List<RunningStatistics> _statistics = new List<RunningStatistics>();
            public int Add(Measurement row)
            {
                var key = new Key(row.JobID, row.GroupNumber);
                if (!_slots.TryGetValue(key, out int slot))
                {
                    slot = _keys.Count;
                    _slots.Add(key, slot);
                    _keys.Add(key);
                    _statistics.Add(new RunningStatistics());
                }
                _statistics[slot].Push(row.CD);
                return slot;
            }

            public IEnumerable<int> Complete(GroupComparisonIndex target, int[] ids, int[] sourceSlots)
            {
                var order = new int[_keys.Count];
                for (int i = 0; i < order.Length; i++) order[i] = i;
                Array.Sort(order, (a, b) => _keys[a].CompareTo(_keys[b]));
                var groups = new Statistics[order.Length];
                var starts = new int[order.Length + 1];
                var cursor = new int[order.Length];
                var remap = new int[order.Length];
                for (int slot = 0; slot < order.Length; slot++)
                {
                    int source = order[slot];
                    var stat = _statistics[source];
                    int count = checked((int)stat.Count);
                    groups[slot] = new Statistics(_keys[source], count, stat.Mean,
                        stat.Minimum, stat.Maximum, count > 1 ? 3 * stat.PopulationStandardDeviation : 0);
                    starts[slot + 1] = starts[slot] + count;
                    cursor[slot] = starts[slot];
                    remap[source] = slot;
                }
                var packed = new int[ids.Length];
                for (int i = 0; i < ids.Length; i++)
                {
                    int slot = remap[sourceSlots[i]];
                    packed[cursor[slot]++] = ids[i];
                    target._slotById.Add(ids[i], slot);
                    if ((i & 511) == 511) yield return i;
                }
                target._groups = groups;
                target._starts = starts;
                target._ids = packed;
            }
        }
    }

    // 카테고리의 좌표를 축 라벨, 렌더링, 입력 모두 같은 경계로 해석한다.
    internal readonly struct GroupComparisonLayout
    {
        public const int Left = 36, Right = 905, Top = 25, Bottom = 225;
        private readonly GroupComparisonIndex _index;
        public GroupComparisonLayout(GroupComparisonIndex index) => _index = index;
        public static int Boundary(int index, int count) => Left + (Right - Left) * index / count;
        public int SlotLeft(int slot) => Boundary(slot, _index.Count);
        public int SlotRight(int slot) => Boundary(slot + 1, _index.Count);
        public int Center(int slot) => (SlotLeft(slot) + SlotRight(slot)) / 2;
        public int[] Hit(double x, double y, double endX, double endY)
        {
            double left = Math.Min(x, endX), right = Math.Max(x, endX);
            if (Math.Max(y, endY) < Top || Math.Min(y, endY) >= Bottom) return Array.Empty<int>();
            var ids = new List<int>();
            for (int slot = 0; slot < _index.Count; slot++)
            {
                if (right < SlotLeft(slot) || left >= SlotRight(slot)) continue;
                ids.AddRange(_index.Ids(slot));
            }
            return ids.ToArray();
        }
    }
}
''')
edit('projects/Demo.Web.Visualization/DistributionIndex.cs',[
('        public HistogramIndex Histogram { get; } = new HistogramIndex();','        public HistogramIndex Histogram { get; } = new HistogramIndex();\n        public GroupComparisonIndex Groups { get; } = new GroupComparisonIndex();'),
('            var inputSlots = new int[count];','            var inputSlots = new int[count];\n            var groupSlots = new int[count];\n            var groupBuilder = new GroupComparisonIndex.Builder();'),
('                inputIds[i] = row.Id;','                inputIds[i] = row.Id;\n                groupSlots[i] = groupBuilder.Add(row);'),
('            _columnMeans = columnSums;','            foreach (var step in groupBuilder.Complete(Groups, inputIds, groupSlots))\n                yield return step;\n            _columnMeans = columnSums;')])
edit('projects/Demo.Web.Visualization/DistributionPlot.cs',[
('using System.Windows.Media.Imaging;','using System.Windows.Media.Imaging;\nusing System.Windows;\nusing System.Text;'),
('        private int[] _histogramSelectedCounts = Array.Empty<int>();','        private int[] _histogramSelectedCounts = Array.Empty<int>();\n        private int[] _groupSelectedCounts = Array.Empty<int>();'),
('        public bool HasTrend => !IsHistogram && _index.Summary.Count > 1;','''        private bool IsGroupComparison => _displayMode == "GroupMean";
        private bool IsPointProjection => !IsHistogram && !IsGroupComparison;
        public bool HasTrend => IsPointProjection && _index.Summary.Count > 1;
        public Visibility GroupVisibility => IsGroupComparison ? Visibility.Visible : Visibility.Collapsed;
        public Visibility OrdinaryAxisVisibility => IsGroupComparison ? Visibility.Collapsed : Visibility.Visible;
        private string[] _groupLabels = Array.Empty<string>();
        public IReadOnlyList<string> GroupLabels => IsGroupComparison ? _groupLabels : Array.Empty<string>();
        public string GroupStatistics { get; private set; } = string.Empty;

        private void PublishGroupStatistics()
        {
            if (!IsGroupComparison) return;
            var text = new StringBuilder();
            for (int slot = 0; slot < _index.Groups.Count; slot++)
            {
                var group = _index.Groups[slot];
                if (slot != 0) text.AppendLine();
                text.Append($"{slot + 1:D2}  Job {group.Key.Job} / G {group.Key.Group}  ·  n={group.Count:N0}  ·  μ {group.Mean:F3}  ·  3σ {group.ThreeSigma:F3}  ·  {group.Minimum:F3} ~ {group.Maximum:F3}  ·  선택 {_groupSelectedCounts[slot]:N0}");
            }
            GroupStatistics = text.Length == 0 ? "계측값 없음" : text.ToString();
            OnPropertyChanged(nameof(GroupStatistics));
        }'''),
('        public string ModeHint => IsHistogram ?', '        public string ModeHint => IsGroupComparison ? "Job / Group별 원시 CD 평균(점)과 최소~최대(수직선). 하단 보라색: 선택 비율. 그룹 열 클릭·영역·Ctrl 선택." : IsHistogram ?'),
('            OnPropertyChanged(nameof(HasTrend));','''            OnPropertyChanged(nameof(HasTrend));
            OnPropertyChanged(nameof(GroupVisibility));
            OnPropertyChanged(nameof(OrdinaryAxisVisibility));
            OnPropertyChanged(nameof(GroupLabels));
            PublishGroupStatistics();'''),
('new[] { "Point", "Line", "DigitalLine", "Impuls", "Histogram" }','new[] { "Point", "Line", "DigitalLine", "Impuls", "Histogram", "GroupMean" }'),
('value != "DigitalLine" && value != "Impuls" && value != "Histogram")) return;','value != "DigitalLine" && value != "Impuls" && value != "Histogram" && value != "GroupMean")) return;'),
('                bool changeProjection = IsHistogram != (value == "Histogram");','                bool changeProjection = IsHistogram != (value == "Histogram") || IsGroupComparison != (value == "GroupMean");'),
('            _histogramSelectedCounts = new int[index.Histogram.BinCount];','''            _histogramSelectedCounts = new int[index.Histogram.BinCount];
            _groupSelectedCounts = new int[index.Groups.Count];
            var labels = new string[index.Groups.Count];
            for (int slot = 0; slot < labels.Length; slot++) labels[slot] = (slot + 1).ToString("D2");
            _groupLabels = labels;'''),
('''            if (IsHistogram)
            {
                var histogram = _index.Histogram;''','''            if (IsGroupComparison)
            {
                var groups = _index.Groups;
                var layout = new GroupComparisonLayout(groups);
                int ink = RasterColor.FromRgb(0x285d89u);
                for (int slot = 0; slot < groups.Count; slot++)
                {
                    var group = groups[slot];
                    int x = layout.Center(slot);
                    int top = DistributionIndex.PixelY(group.Maximum), bottom = DistributionIndex.PixelY(group.Minimum);
                    int cap = Math.Min(4, Math.Max(1, (layout.SlotRight(slot) - layout.SlotLeft(slot) - 2) / 2));
                    DrawLine(bitmap, x, top, x, bottom, ink);
                    DrawLine(bitmap, x - cap, top, x + cap, top, ink);
                    DrawLine(bitmap, x - cap, bottom, x + cap, bottom, ink);
                    Draw(bitmap, DistributionIndex.PixelY(group.Mean) * Width + x, 2, point);
                    DrawLine(bitmap, layout.SlotLeft(slot) + 1, 218, layout.SlotRight(slot) - 2, 218, grid);
                }
            }
            else if (IsHistogram)
            {
                var histogram = _index.Histogram;'''),
('            Array.Clear(_histogramSelectedCounts, 0, _histogramSelectedCounts.Length);','            Array.Clear(_histogramSelectedCounts, 0, _histogramSelectedCounts.Length);\n            Array.Clear(_groupSelectedCounts, 0, _groupSelectedCounts.Length);'),
('''            if (_active)
            {
                PopulateSelectionLayer();
                PublishSelection();
            }
            else
            {
                _selectionNeedsPublish = true;
            }
        }

        public void ApplySelection''','''            PublishGroupStatistics();
            if (_active)
            {
                PopulateSelectionLayer();
                PublishSelection();
            }
            else
            {
                _selectionNeedsPublish = true;
            }
        }

        public void ApplySelection'''),
('if (render && ((!IsHistogram && _coverage == null) || _selectionSurface?.HasPixels != true))','if (render && ((IsPointProjection && _coverage == null) || _selectionSurface?.HasPixels != true))'),
('''            if (changed)
            {
                if (render)
                {
                    if (IsHistogram) PopulateSelectionLayer();''','''            if (changed)
            {
                PublishGroupStatistics();
                if (render)
                {
                    if (!IsPointProjection) PopulateSelectionLayer();'''),
('''            if (IsHistogram)
            {
                _coverage = null;''','''            if (IsGroupComparison)
            {
                _coverage = null;
                var layout = new GroupComparisonLayout(_index.Groups);
                int ink = RasterColor.FromRgb(0x7c3aedu);
                for (int slot = 0; slot < _groupSelectedCounts.Length; slot++)
                {
                    int selected = _groupSelectedCounts[slot];
                    if (selected == 0) continue;
                    int left = layout.SlotLeft(slot) + 1, right = layout.SlotRight(slot) - 1;
                    int length = Math.Max(1, (int)Math.Ceiling((right - left) * (double)selected / _index.Groups[slot].Count));
                    for (int y = 216; y <= 220; y++)
                        Array.Fill(_selectionSurface.Pixels, ink, y * Width + left, length);
                }
                return;
            }
            if (IsHistogram)
            {
                _coverage = null;'''),
('            _histogramSelectedCounts[histogramSlot] = histogramCount;','''            _histogramSelectedCounts[histogramSlot] = histogramCount;
            if (!_index.Groups.TryGetSlot(id, out int groupSlot))
                throw new InvalidOperationException("Group index is out of sync.");
            int groupCount = _groupSelectedCounts[groupSlot] + direction;
            if (groupCount < 0 || groupCount > _index.Groups[groupSlot].Count)
                throw new InvalidOperationException("Group selection is out of sync.");
            _groupSelectedCounts[groupSlot] = groupCount;'''),
('            if (IsHistogram) return true;','            if (!IsPointProjection) return true;'),
('''        public int[] Hit(double x, double y, double endX, double endY) => IsHistogram
            ? new HistogramLayout(_index.Histogram).Hit(x, y, endX, endY)
            : _index.Hit(x, y, endX, endY);''','''        public int[] Hit(double x, double y, double endX, double endY) => IsGroupComparison
            ? new GroupComparisonLayout(_index.Groups).Hit(x, y, endX, endY)
            : IsHistogram ? new HistogramLayout(_index.Histogram).Hit(x, y, endX, endY)
            : _index.Hit(x, y, endX, endY);'''),
('            _histogramSelectedCounts = Array.Empty<int>();\n            _coverage = null;','            _histogramSelectedCounts = Array.Empty<int>();\n            _groupSelectedCounts = Array.Empty<int>();\n            _groupLabels = Array.Empty<string>();\n            GroupStatistics = string.Empty;\n            _coverage = null;')])
# Panel is View-only; the raster and input share the same integer slot bounds.
add('projects/Demo.Web.Visualization/GroupAxisPanel.cs','''using System;
using System.Windows;
using System.Windows.Controls;

namespace MmsWebLab
{
    public sealed class GroupAxisPanel : Panel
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
            int count = Children.Count;
            double scale = finalSize.Width / DistributionIndex.Width;
            for (int slot = 0; slot < count; slot++)
            {
                int left = GroupComparisonLayout.Boundary(slot, count);
                int right = GroupComparisonLayout.Boundary(slot + 1, count);
                Children[slot].Arrange(new Rect(left * scale, 0, (right - left) * scale, finalSize.Height));
            }
            return finalSize;
        }
    }
}
''')
edit('projects/MmsWebLab/ChartPanelView.xaml',[
('    xmlns:i="clr-namespace:System.Windows.Interactivity;assembly=OpenSilver.Interactivity"','    xmlns:i="clr-namespace:System.Windows.Interactivity;assembly=OpenSilver.Interactivity"\n    xmlns:viz="clr-namespace:MmsWebLab;assembly=Demo.Web.Visualization"'),
('CD 분석 · Distribution / Histogram','CD 분석 · Distribution / Histogram / Group'),
('''            <TextBlock Grid.Row="1" Grid.Column="1" Text="{Binding Plot.XAxisTitle, Mode=OneWay}" a11y:BrowserAccessibility.Name="차트 X축" HorizontalAlignment="Center" FontSize="11" Margin="0,4"/>''','''            <TextBlock Grid.Row="1" Grid.Column="1" Text="{Binding Plot.XAxisTitle, Mode=OneWay}" a11y:BrowserAccessibility.Name="차트 X축" Visibility="{Binding Plot.OrdinaryAxisVisibility, Mode=OneWay}" HorizontalAlignment="Center" FontSize="11" Margin="0,4"/>
            <ItemsControl Grid.Row="1" Grid.Column="1" ItemsSource="{Binding Plot.GroupLabels, Mode=OneWay}"
                          Visibility="{Binding Plot.GroupVisibility, Mode=OneWay}" a11y:BrowserAccessibility.Name="그룹 축 번호">
                <ItemsControl.ItemsPanel>
                    <ItemsPanelTemplate><viz:GroupAxisPanel/></ItemsPanelTemplate>
                </ItemsControl.ItemsPanel>
                <ItemsControl.ItemTemplate>
                    <DataTemplate><TextBlock Text="{Binding Mode=OneTime}" FontSize="10" HorizontalAlignment="Center" TextAlignment="Center"/></DataTemplate>
                </ItemsControl.ItemTemplate>
            </ItemsControl>'''),
('''        <TextBlock Text="밀집된 점과 히스토그램 구간 모두 실제 계측 ID를 보존합니다. 보라색: 선택"''','''        <Border Visibility="{Binding Plot.GroupVisibility, Mode=OneWay}" BorderBrush="{StaticResource LabBorder}" BorderThickness="1" Margin="0,6,0,4" Padding="6">
            <StackPanel>
                <TextBlock Text="그룹별 원시 CD 통계 · 축 번호 순서" FontWeight="SemiBold" FontSize="12"/>
                <ScrollViewer Height="132" VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Auto">
                    <TextBlock Text="{Binding Plot.GroupStatistics, Mode=OneWay}" FontSize="12" a11y:BrowserAccessibility.Name="그룹 계측 통계"/>
                </ScrollViewer>
            </StackPanel>
        </Border>
        <TextBlock Text="밀집된 점·히스토그램·그룹 비교 모두 실제 계측 ID를 보존합니다. 보라색: 선택"''')])
# Use existing brush key, not a newly invented resource.
assert 'x:Key="LabBorder"' in (p/'MmsWebLab/LabTheme.xaml').read_text()
edit('projects/Demo.Web.Visualization/Demo.Web.Visualization.csproj',[
('    <Compile Include="HistogramIndex.cs" />','    <Compile Include="HistogramIndex.cs" />\n    <Compile Include="GroupComparisonIndex.cs" />\n    <Compile Include="GroupAxisPanel.cs" />')])
edit('verification/CoreTests/CoreTests.csproj',[
('    <Compile Include="../../projects/Demo.Web.Visualization/HistogramIndex.cs" Link="HistogramIndex.cs" />','    <Compile Include="../../projects/Demo.Web.Visualization/HistogramIndex.cs" Link="HistogramIndex.cs" />\n    <Compile Include="../../projects/Demo.Web.Visualization/GroupComparisonIndex.cs" Link="GroupComparisonIndex.cs" />')])
edit('verification/CoreTests/Program.cs',[
('        Console.WriteLine("CORE123_R7_HISTOGRAM_PASS");','''        Console.WriteLine("CORE123_R7_HISTOGRAM_PASS");
        var groupOracle = rows.GroupBy(row => (row.JobID, row.GroupNumber)).OrderBy(g => g.Key.JobID).ThenBy(g => g.Key.GroupNumber).ToArray();
        var groupIndex = chart.Groups;
        Assert(groupIndex.Count == groupOracle.Length && groupIndex.StoredIds == rows.Length, "Group membership and count");
        var groupLayout = new GroupComparisonLayout(groupIndex);
        for (int groupSlot = 0; groupSlot < groupOracle.Length; groupSlot++)
        {
            var group = groupOracle[groupSlot];
            var result = groupIndex[groupSlot];
            var expectedIds = group.Select(row => row.Id).ToArray();
            double expectedMean = group.Average(row => row.CD);
            double expectedSigma = 3 * Math.Sqrt(group.Average(row => Math.Pow(row.CD - expectedMean, 2)));
            Assert(result.Key.Job == group.Key.JobID && result.Key.Group == group.Key.GroupNumber && result.Count == expectedIds.Length, "Composite group key and count");
            Assert(Math.Abs(result.Mean - expectedMean) < 1e-9 && Math.Abs(result.ThreeSigma - expectedSigma) < 1e-9 && result.Minimum == group.Min(row => row.CD) && result.Maximum == group.Max(row => row.CD), "Group raw-value statistics");
            Assert(groupIndex.Ids(groupSlot).SequenceEqual(expectedIds), "Group exact ID membership");
            foreach (int memberId in expectedIds)
                Assert(groupIndex.TryGetSlot(memberId, out int memberSlot) && memberSlot == groupSlot, "Group reverse index");
            Assert(groupLayout.Hit(groupLayout.Center(groupSlot), 100, groupLayout.Center(groupSlot), 100).SequenceEqual(expectedIds), "Group category hit");
        }
        Assert(groupLayout.Hit(0, 0, 919, 229).Length == rows.Length, "Group region ID conservation");
        Assert(groupLayout.Hit(10, 100, 10, 100).Length == 0 && groupLayout.Hit(100, 5, 100, 5).Length == 0, "Group margins exclude hits");
        Assert(emptyChart.Groups.Count == 0 && oneChart.Groups.Count == 1 && oneChart.Groups[0].ThreeSigma == 0, "Group empty and singleton");
        Console.WriteLine("CORE123_R10_GROUP_ANALYSIS_PASS");''')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
for file,title,desc,anchors in [
('Demo.Web.Visualization/GroupComparisonIndex.cs','복합 그룹의 원시 CD 집계 및 선택 역색인','JobID와 GroupNumber의 복합 키를 순서화하고 Math.NET 누적 통계로 원시 CD 집계. 단일 연속 ID 배열과 역색인으로 그룹 클릭 및 Report 선택 변경을 연결한다. 임시 그룹 Builder는 준비 단계에서만 사용하며, 취소 가능한 기존 분석 준비 과정 안에서 게시한다.', ['internal sealed class GroupComparisonIndex','public IEnumerable<int> Complete(','internal readonly struct GroupComparisonLayout']),
('Demo.Web.Visualization/GroupAxisPanel.cs','그룹 축 라벨과 범주 슬롯 정렬','View 전용 패널은 실제 래스터의 범주 경계에 맞추어 축 번호를 배치한다. 업무 데이터와 선택 상태를 소유하지 않는다.',['public sealed class GroupAxisPanel','protected override Size ArrangeOverride']),
('Demo.Web.Visualization/DistributionPlot.cs','원시 CD 투영 및 선택 레이어','분포·히스토그램·복합 그룹 비교가 한 분석 범위의 원시 ID를 보존한다. 그룹 평균·최소~최대와 선택 비율을 분리하고, 선택 delta의 역색인으로 세 투영의 선택을 동시에 유지한다.', ['private void RenderBase()','private bool ChangeSelection(','private void PublishGroupStatistics()'])]:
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
print('R10_PRODUCT_FILES',changed,'ADDED',added)
