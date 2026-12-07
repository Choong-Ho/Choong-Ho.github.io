from pathlib import Path
import sys, zipfile, json, xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[];added=[]
def edit(f,pairs):
    path=root/f;s=path.read_text()
    for a,b in pairs:
        assert s.count(a)==1,(f,a,s.count(a));s=s.replace(a,b,1)
    path.write_text(s);changed.append(f)
    if path.suffix in ('.xaml','.csproj'):ET.fromstring(s)
def add(f,s):
    path=root/f;assert not path.exists();path.write_text(s);added.append(f)
edit('projects/Demo.Web.Visualization/GroupComparisonIndex.cs',[
('''                    int slot = remap[sourceSlots[i]];
                    int position = cursor[slot]++;''','''                    int slot = remap[sourceSlots[i]];
                    // 다음 준비 단계도 동일한 정렬 슬롯을 사용한다. 임시 입력 배열을 재사용한다.
                    sourceSlots[i] = slot;
                    int position = cursor[slot]++;''')])
edit('projects/Demo.Web.Visualization/DistributionIndex.cs',[
('GroupSeries.BuildSteps(Groups, BinById, inputIds, samples)','GroupSeries.BuildSteps(Groups, BinById, groupSlots, samples)'),
('''            public IReadOnlyList<int> Keys => _keys;''','''            public IReadOnlyList<int> Keys => _keys;
            internal ReadOnlySpan<int> PixelKeys => _keys;''')])
edit('projects/Demo.Web.Visualization/GroupSeriesIndex.cs',[
('''        public IReadOnlyList<int> Keys => _keys;
        public IReadOnlyList<Column> Columns(int slot) => _columns[slot];''','''        public IReadOnlyList<int> Keys => _keys;
        internal ReadOnlySpan<int> PixelKeys => _keys;
        public IReadOnlyList<Column> Columns(int slot) => _columns[slot];
        internal ReadOnlySpan<Column> ColumnSpan(int slot) => _columns[slot];'''),
('''            int[] ids, double[] samples)''','''            int[] groupSlots, double[] samples)'''),
('''            var keys = new List<int>();
            for (int i = 0; i < ids.Length; i++)
            {
                int id = ids[i];
                if (!groups.TryGetLocation(id, out var member))
                    throw new InvalidOperationException("Group member is missing.");
                var statistics = groups[member.Slot];
                double centered = member.Ordinal - (statistics.Count - 1) * .5;
                double residual = samples[i] - statistics.Mean;
                centeredXY[member.Slot] += centered * residual;
                if (statistics.Count > 2)
                    moments[member.Slot].Add(2 * centered / (statistics.Count - 1), residual);
                int x = PixelX(member.Ordinal);
                int key = sourceBins[id] / DistributionIndex.Width * DistributionIndex.Width + x;''','''            var keys = new List<int>();
            var ordinals = new int[groups.Count];
            for (int i = 0; i < samples.Length; i++)
            {
                int groupSlot = groupSlots[i];
                int ordinal = ordinals[groupSlot]++;
                var statistics = groups[groupSlot];
                double sample = samples[i];
                double centered = ordinal - (statistics.Count - 1) * .5;
                double residual = sample - statistics.Mean;
                centeredXY[groupSlot] += centered * residual;
                if (statistics.Count > 2)
                    moments[groupSlot].Add(2 * centered / (statistics.Count - 1), residual);
                int x = PixelX(ordinal);
                int key = DistributionIndex.PixelY(sample) * DistributionIndex.Width + x;'''),
('''                var series = columns[member.Slot];''','''                var series = columns[groupSlot];'''),
('''            key = source / DistributionIndex.Width * DistributionIndex.Width + PixelX(member.Ordinal);
            return _slots.TryGetValue(key, out slot);
        }''','''            return TryGetPixelSlotFromSource(source, member.Ordinal, out key, out slot);
        }

        // 선택 경로가 이미 확인한 그룹 순번과 원래 픽셀을 전달한다.
        // ID 역색인을 다시 조회하거나 새로운 ID별 매핑을 보유하지 않는다.
        public bool TryGetPixelSlotFromSource(int source, int ordinal, out int key, out int slot)
        {
            key = source / DistributionIndex.Width * DistributionIndex.Width + PixelX(ordinal);
            return _slots.TryGetValue(key, out slot);
        }

        internal bool TryGetOrdinalPixelSlot(int id, int ordinal, out int key, out int slot)
        {
            key = slot = 0;
            return _sourceBins.TryGetValue(id, out int source) &&
                TryGetPixelSlotFromSource(source, ordinal, out key, out slot);
        }'''),
('''            foreach (int id in _groups.Ids(focusSlot))
                if (TryGetPixelSlot(id, out int key, out _)) yield return key;''','''            var ids = _groups.Ids(focusSlot);
            for (int ordinal = 0; ordinal < ids.Count; ordinal++)
                yield return _sourceBins[ids[ordinal]] / DistributionIndex.Width * DistributionIndex.Width + PixelX(ordinal);'''),
('''if (!TryGetPixelSlot(ids[i], out int candidateKey, out int slot)) continue;''','''if (!TryGetOrdinalPixelSlot(ids[i], i, out int candidateKey, out int slot)) continue;''')])
add('projects/Demo.Web.Visualization/ChartSelectionRaster.cs','''using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 렌더링 참조 개수의 단위는 ID가 아니라 서로 다른 점유 중심 픽셀이다.
    internal static class ChartSelectionRaster
    {
        internal static readonly int Color = RasterColor.FromRgb(0x7c3aedu);
        // 25회 이하의 작은 영역 갱신과 세 번의 선형 버퍼 순회 사이의 분기점.
        // 결과를 바꾸지 않는 비용 기준이며 두 경로는 같은 coverage를 만든다.
        internal const int DenseThreshold = 16384;

        public static void Paint(int[] pixels, byte[] coverage, int width, int height, int key, int delta)
        {
            int cx = key % width, cy = key / width;
            int left = Math.Max(0, cx - 2), right = Math.Min(width - 1, cx + 2);
            int bottom = Math.Min(height - 1, cy + 2);
            for (int y = Math.Max(0, cy - 2); y <= bottom; y++)
            {
                int offset = y * width + left, end = y * width + right;
                for (; offset <= end; offset++)
                {
                    int count = coverage[offset] + delta;
                    if ((uint)count > 25) throw new InvalidOperationException("Chart selection coverage is out of sync.");
                    coverage[offset] = (byte)count;
                    pixels[offset] = count == 0 ? 0 : Color;
                }
            }
        }

        public static void Rebuild(int[] pixels, byte[] coverage, int width, int height,
            ReadOnlySpan<int> keys, ReadOnlySpan<int> counts)
        {
            Array.Clear(pixels, 0, pixels.Length);
            Array.Clear(coverage, 0, coverage.Length);
            int occupied = 0;
            for (int slot = 0; slot < counts.Length; slot++)
                if (counts[slot] > 0) occupied++;
            if (occupied < DenseThreshold)
            {
                for (int slot = 0; slot < counts.Length; slot++)
                    if (counts[slot] > 0) Paint(pixels, coverage, width, height, keys[slot], 1);
                return;
            }

            // 기존 출력 픽셀 버퍼를 임시 0/1 중심점으로 재사용한다. 별도 전체 크기 배열 없음.
            for (int slot = 0; slot < counts.Length; slot++)
                if (counts[slot] > 0) pixels[keys[slot]] = 1;
            for (int y = 0; y < height; y++)
            {
                int row = y * width, sum = 0;
                for (int x = 0; x < Math.Min(3, width); x++) sum += pixels[row + x];
                for (int x = 0; x < width; x++)
                {
                    coverage[row + x] = (byte)sum;
                    if (x >= 2) sum -= pixels[row + x - 2];
                    if (x + 3 < width) sum += pixels[row + x + 3];
                }
            }
            // 수직 sliding window. 각 열은 수평 결과를 읽기만 한다.
            for (int x = 0; x < width; x++)
            {
                int sum = 0;
                for (int y = 0; y < Math.Min(3, height); y++) sum += coverage[y * width + x];
                for (int y = 0, offset = x; y < height; y++, offset += width)
                {
                    pixels[offset] = sum;
                    if (y >= 2) sum -= coverage[offset - 2 * width];
                    if (y + 3 < height) sum += coverage[offset + 3 * width];
                }
            }
            for (int i = 0; i < pixels.Length; i++)
            {
                int count = pixels[i];
                coverage[i] = (byte)count;
                pixels[i] = count == 0 ? 0 : Color;
            }
        }
    }

    // 집중 그룹의 선택 픽셀만 보유한다. 큰 단일 그룹에서 Dictionary가 전체 배열보다
    // 커지는 경우에는 기존 밀집 표현으로 제한한다. 업무 선택의 권위는 Report에 있다.
    internal sealed class FocusedPixelCounts
    {
        private readonly Dictionary<int, int> _sparse;
        private readonly int[] _dense;

        public FocusedPixelCounts(int totalSlots, int memberCount)
        {
            if ((long)memberCount * 32 < (long)totalSlots * sizeof(int))
                _sparse = new Dictionary<int, int>();
            else _dense = new int[totalSlots];
        }

        internal bool IsSparse => _sparse != null;
        internal int StoredEntries => _sparse?.Count ?? _dense.Length;
        public void Clear()
        {
            if (_sparse != null) _sparse.Clear();
            else Array.Clear(_dense, 0, _dense.Length);
        }

        public void Change(int slot, int direction, out int oldCount, out int count)
        {
            if (_sparse != null) _sparse.TryGetValue(slot, out oldCount);
            else oldCount = _dense[slot];
            count = oldCount + direction;
            if (count < 0) throw new InvalidOperationException("Focused selection is out of sync.");
            if (_sparse != null)
            {
                if (count == 0) _sparse.Remove(slot);
                else _sparse[slot] = count;
            }
            else _dense[slot] = count;
        }

        public void Render(int[] pixels, byte[] coverage, int width, int height, ReadOnlySpan<int> keys)
        {
            if (_dense != null)
            {
                ChartSelectionRaster.Rebuild(pixels, coverage, width, height, keys, _dense);
                return;
            }
            Array.Clear(pixels, 0, pixels.Length);
            Array.Clear(coverage, 0, coverage.Length);
            foreach (var pair in _sparse)
                ChartSelectionRaster.Paint(pixels, coverage, width, height, keys[pair.Key], 1);
        }
    }
}
''')
edit('projects/Demo.Web.Visualization/Demo.Web.Visualization.csproj', [('    <Compile Include="DistributionPlot.cs" />','    <Compile Include="DistributionPlot.cs" />\n    <Compile Include="ChartSelectionRaster.cs" />')])
edit('verification/CoreTests/CoreTests.csproj',[('    <Compile Include="../../projects/Demo.Web.Visualization/GroupSeriesIndex.cs" Link="GroupSeriesIndex.cs" />','    <Compile Include="../../projects/Demo.Web.Visualization/GroupSeriesIndex.cs" Link="GroupSeriesIndex.cs" />\n    <Compile Include="../../projects/Demo.Web.Visualization/ChartSelectionRaster.cs" Link="ChartSelectionRaster.cs" />')])
edit('projects/Demo.Web.Visualization/DistributionPlot.cs',[
('private int[] _focusedSeriesCounts = Array.Empty<int>();','private FocusedPixelCounts _focusedSeriesCounts;'),
('''            if (_focusSlot < 0)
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
                    _focusedSeriesCounts[slot]++;''','''            _focusedSeriesCounts = null;
            if (_focusSlot < 0) return;
            var ids = _index.Groups.Ids(_focusSlot);
            _focusedSeriesCounts = new FocusedPixelCounts(_index.GroupSeries.Count, ids.Count);
            for (int i = 0; i < ids.Count; i++)
                if (_selectedMembers[_focusSlot][i] &&
                    _index.GroupSeries.TryGetOrdinalPixelSlot(ids[i], i, out _, out int slot))
                    _focusedSeriesCounts.Change(slot, 1, out _, out _);'''),
('''        private void NotifyAxes()''','''        private void NotifyAxes(bool indexChanged = false)'''),
('''            OnPropertyChanged(nameof(FocusChoices));
            OnPropertyChanged(nameof(FocusSeries));''','''            if (indexChanged)
            {
                OnPropertyChanged(nameof(FocusChoices));
                OnPropertyChanged(nameof(FocusSeries));
            }'''),
('''            OnPropertyChanged(nameof(TrendStatistics));
            NotifyAxes();''','''            OnPropertyChanged(nameof(TrendStatistics));
            NotifyAxes(indexChanged: true);'''),
('''            _selectedMembers = new BitArray[index.Groups.Count];
            _focusedSeriesCounts = Array.Empty<int>();''','''            _selectedMembers = new BitArray[index.Groups.Count];
            _focusedSeriesCounts = null;'''),
('''                foreach (int key in series.VisibleKeys(_focusSlot)) Draw(bitmap, key, 1, point);''','''                if (_focusSlot < 0)
                    foreach (int key in series.PixelKeys) Draw(bitmap, key, 1, point);
                else
                    foreach (int key in series.VisibleKeys(_focusSlot)) Draw(bitmap, key, 1, point);'''),
('''foreach (var column in series.Columns(slot))''','''foreach (var column in series.ColumnSpan(slot))'''),
('''foreach (var key in _index.Bins.Keys)''','''foreach (var key in _index.Bins.PixelKeys)'''),
('''            Array.Clear(_focusedSeriesCounts, 0, _focusedSeriesCounts.Length);''','''            _focusedSeriesCounts?.Clear();'''),
('''            bool render = _active;
            if (render && ((IsPointProjection && _coverage == null) || _selectionSurface?.HasPixels != true))''','''            bool render = _active;
            bool rebuild = delta.Added.Count + delta.Removed.Count >= ChartSelectionRaster.DenseThreshold;
            bool renderDelta = render && IsPointProjection && !rebuild;
            if (renderDelta && (_coverage == null || _selectionSurface?.HasPixels != true))'''),
('''changed |= ChangeSelection(id, -1, render);''','''changed |= ChangeSelection(id, -1, renderDelta);'''),
('''changed |= ChangeSelection(id, 1, render);''','''changed |= ChangeSelection(id, 1, renderDelta);'''),
('''                    if (!IsPointProjection) PopulateSelectionLayer();''','''                    if (!renderDelta) PopulateSelectionLayer();'''),
('''            _coverage ??= new byte[Width * Height];
            Array.Clear(_coverage, 0, _coverage.Length);
            var counts = IsGroupSeries ? (_focusSlot < 0 ? _seriesSelectedCounts : _focusedSeriesCounts) : _selectedCounts;
            var keys = IsGroupSeries ? _index.GroupSeries.Keys : _index.Bins.Keys;
            for (int slot = 0; slot < counts.Length; slot++)
            {
                if (counts[slot] > 0) PaintSelection(keys[slot], 1);
            }''','''            _coverage ??= new byte[Width * Height];
            var pixels = _selectionSurface.Pixels;
            if (IsGroupSeries && _focusSlot >= 0)
                _focusedSeriesCounts.Render(pixels, _coverage, Width, Height, _index.GroupSeries.PixelKeys);
            else
                ChartSelectionRaster.Rebuild(pixels, _coverage, Width, Height,
                    IsGroupSeries ? _index.GroupSeries.PixelKeys : _index.Bins.PixelKeys,
                    IsGroupSeries ? _seriesSelectedCounts : _selectedCounts);'''),
('''_index.GroupSeries.TryGetPixelSlot(id, out int seriesKey, out int seriesSlot)''','''_index.GroupSeries.TryGetPixelSlotFromSource(key, location.Ordinal, out int seriesKey, out int seriesSlot)'''),
('''                oldFocusedCount = _focusedSeriesCounts[seriesSlot];
                focusedCount = oldFocusedCount + direction;
                if (focusedCount < 0) throw new InvalidOperationException("Focused selection is out of sync.");
                _focusedSeriesCounts[seriesSlot] = focusedCount;''','''                _focusedSeriesCounts.Change(seriesSlot, direction, out oldFocusedCount, out focusedCount);'''),
('''            int cx = key % Width;
            int cy = key / Width;
            var pixels = _selectionSurface.Pixels;
            int color = RasterColor.FromRgb(0x7c3aedu);
            for (int y = Math.Max(0, cy - 2); y <= Math.Min(Height - 1, cy + 2); y++)
            {
                for (int x = Math.Max(0, cx - 2); x <= Math.Min(Width - 1, cx + 2); x++)
                {
                    int offset = y * Width + x;
                    _coverage[offset] = (byte)(_coverage[offset] + pixelDelta);
                    pixels[offset] = _coverage[offset] == 0 ? 0 : color;
                }
            }
''','''            ChartSelectionRaster.Paint(_selectionSurface.Pixels, _coverage, Width, Height, key, pixelDelta);
'''),
('''            int cx = key % Width, cy = key / Width;
            for (int y = Math.Max(0, cy - radius); y <= Math.Min(Height - 1, cy + radius); y++)
            {
                for (int x = Math.Max(0, cx - radius); x <= Math.Min(Width - 1, cx + radius); x++)
                {
                    bitmap.Pixels[y * Width + x] = color;
                }
            }''','''            int cx = key % Width, cy = key / Width;
            int left = Math.Max(0, cx - radius), right = Math.Min(Width - 1, cx + radius);
            int bottom = Math.Min(Height - 1, cy + radius);
            var pixels = bitmap.Pixels;
            for (int y = Math.Max(0, cy - radius); y <= bottom; y++)
            {
                int offset = y * Width + left, end = y * Width + right;
                for (; offset <= end; offset++) pixels[offset] = color;
            }'''),
('''            _selectedMembers = Array.Empty<BitArray>();
            _focusedSeriesCounts = Array.Empty<int>();''','''            _selectedMembers = Array.Empty<BitArray>();
            _focusedSeriesCounts = null;''')])
# Remove a redundant clear of the point surface; raster helper owns clearing for point projections.
edit('projects/Demo.Web.Visualization/DistributionPlot.cs',[
('''            _selectionSurface ??= NewBitmap();
            Array.Clear(_selectionSurface.Pixels, 0, _selectionSurface.Pixels.Length);
            if (IsGroupComparison)''','''            _selectionSurface ??= NewBitmap();
            if (!IsPointProjection) Array.Clear(_selectionSurface.Pixels, 0, _selectionSurface.Pixels.Length);
            if (IsGroupComparison)''')])
edit('verification/CoreTests/Program.cs',[
('''        Console.WriteLine("CORE123_R13_FOCUS_POLYNOMIAL_PASS");''','''        Console.WriteLine("CORE123_R13_FOCUS_POLYNOMIAL_PASS");
        foreach (var row in rows)
        {
            Assert(groupIndex.TryGetLocation(row.Id, out var member) &&
                seriesIndex.TryGetPixelSlotFromSource(chart.BinById[row.Id], member.Ordinal, out int projectedKey, out int projectedSlot) &&
                seriesOracle[row.Id] == projectedKey && seriesIndex.Keys[projectedSlot] == projectedKey,
                "Reused source/group lookup preserves every raw projection");
        }
        VerifyChartSelectionRaster();
        Console.WriteLine("CORE123_R14_RASTER_FOCUS_PASS");'''),
('''    public static async Task Main(string[] args)''','''    private static void VerifyChartSelectionRaster()
    {
        const int width = 920, height = 230, length = width * height;
        var random = new Random(1423);
        var keys = Enumerable.Range(0, length).ToArray();
        var counts = new int[length];
        var pixels = new int[length];
        var coverage = new byte[length];
        var oracle = new byte[length];
        void RefPaint(int key, int delta)
        {
            for (int y = 0; y < height; y++)
            {
                if (Math.Abs(y - key / width) > 2) continue;
                for (int x = Math.Max(0, key % width - 2); x <= Math.Min(width - 1, key % width + 2); x++)
                    oracle[y * width + x] = (byte)(oracle[y * width + x] + delta);
            }
        }
        void Check()
        {
            Assert(coverage.SequenceEqual(oracle), "Exact per-pixel reference counts");
            for (int i = 0; i < length; i++)
                Assert(pixels[i] == (oracle[i] == 0 ? 0 : ChartSelectionRaster.Color), "Exact published overlay pixels");
        }
        foreach (int occupancy in new[] { 0, 4, 1000, 16383, 16384, 50000, length })
        {
            Array.Clear(counts); Array.Clear(oracle);
            var chosen = keys.OrderBy(_ => random.Next()).Take(occupancy).ToArray();
            if (occupancy == 4) chosen = new[]{0,width-1,length-width,length-1};
            foreach (int key in chosen) { counts[key] = 1 + random.Next(5); RefPaint(key, 1); }
            ChartSelectionRaster.Rebuild(pixels, coverage, width, height, keys, counts); Check();
            foreach (int key in chosen.Take(100))
            {
                counts[key] = 0; RefPaint(key,-1);
                ChartSelectionRaster.Paint(pixels,coverage,width,height,key,-1);
            }
            Check();
            foreach (int key in chosen.Take(100))
            {
                counts[key] = 3; RefPaint(key,1);
                ChartSelectionRaster.Paint(pixels,coverage,width,height,key,1);
            }
            Check();
        }
        foreach (int memberCount in new[]{100, length})
        {
            var focus = new FocusedPixelCounts(length,memberCount);
            Assert(focus.IsSparse == (memberCount == 100), "Adaptive sparse/dense policy");
            Array.Clear(oracle);
            foreach (int key in new[]{0,1,width,width+1,length-1})
            {
                focus.Change(key,1,out int oldCount,out int count);
                Assert(oldCount==0 && count==1,"First focused reference");
                focus.Change(key,1,out oldCount,out count);
                Assert(oldCount==1 && count==2,"Overlapping IDs retain focused reference");
                RefPaint(key,1);
            }
            if (focus.IsSparse) Assert(focus.StoredEntries==5,"Only occupied focused slots stored");
            focus.Render(pixels,coverage,width,height,keys);Check();
            focus.Change(0,-1,out _,out int remaining);Assert(remaining==1,"One overlapping ID remains");
            focus.Render(pixels,coverage,width,height,keys);Check();
            focus.Change(0,-1,out _,out remaining);Assert(remaining==0,"Last ID removed");RefPaint(0,-1);
            focus.Render(pixels,coverage,width,height,keys);Check();
            if (focus.IsSparse) Assert(focus.StoredEntries==4,"Zero-count sparse slot removed");
            focus.Clear();Array.Clear(oracle);focus.Render(pixels,coverage,width,height,keys);Check();
        }
    }

    public static async Task Main(string[] args)''')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
for file,desc,anchors in [
('Demo.Web.Visualization/GroupSeriesIndex.cs','그룹 내 순번 및 공통 원시 ID 역색인, 원시값의 정규화 직교 기저 다항 추세. 준비 시 기존 정렬 슬롯 배열을 재사용하며 선택 시 이미 확인한 원래 픽셀과 순번으로 시리즈 슬롯을 조회한다. 집중 표시에서는 그룹 내부 순번과 원래 Y만으로 렌더링/입력 범위를 제한한다.', ['public bool TryGetPixelSlotFromSource','internal bool TryGetOrdinalPixelSlot','public IEnumerable<int> VisibleKeys']),
('Demo.Web.Visualization/DistributionPlot.cs','Report의 단일 선택 권위에서 전달되는 delta를 각 투영에 반영한다. 집중 그룹의 픽셀 참조 개수는 희소/밀집 적응형 저장을 사용하고, 대량 선택은 동일한 참조 개수의 분리형 5×5 sliding window로 복원한다. 선택과 표시 범위 분리, 숨은 그룹의 원래 선택 유지, 작은 delta의 직접 갱신 및 UI 소유권 계약을 보존한다.', ['private void RebuildFocusCounts','public void ApplySelection','private void PopulateSelectionLayer','private bool ChangeSelection'])]:
    key='review-'+file;assert key in a and file in reviews
    a[key]['desc']=desc;reviews[file]['description']=desc
    known={r['anchor'] for r in a[key]['refs']}
    a[key]['refs'] += [{'file':file,'line':1,'anchor':anchor} for anchor in anchors if anchor not in known]
# Point to actual new helper via existing chart review, not a fictitious source anchor.
key='review-Demo.Web.Visualization/DistributionPlot.cs'
a[key]['refs'] += [{'file':'Demo.Web.Visualization/ChartSelectionRaster.cs','line':1,'anchor':v} for v in ['internal static class ChartSelectionRaster','public static void Rebuild','internal sealed class FocusedPixelCounts']]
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
print('R14_PRODUCT_AND_TEST_FILES',sorted(set(changed)),added)
