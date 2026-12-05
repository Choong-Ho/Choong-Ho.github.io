from pathlib import Path
import sys,zipfile,json,hashlib,re
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def replace(s,old,new):
    assert s.count(old)==1,(old[:160],s.count(old))
    return s.replace(old,new)
def edit(rel,old,new):
    p=projects/rel
    p.write_text(replace(p.read_text(),old,new))

# Dense measurement IDs, sparse filtered ranges. A page stores typed values
# and presence bits; unlike a per-entry dictionary it never duplicates each key.
p=projects/'Demo.Web.Core/PagedIdIndex.cs'
assert not p.exists()
p.write_text('''using System;
using System.Collections;
using System.Collections.Generic;
using System.Numerics;

namespace IndependentDemo.Core
{
    public sealed class PagedIdIndex<T> : IEnumerable<KeyValuePair<int, T>>
    {
        #region Fields
        private const int PageShift = 8;
        private const int PageSize = 1 << PageShift;

        private sealed class Page
        {
            internal readonly T[] Values = new T[PageSize];
            internal readonly ulong[] Present = new ulong[PageSize / 64];
        }

        private readonly Dictionary<int, Page> _pages = new Dictionary<int, Page>();
        #endregion

        #region Properties
        public int Count
        {
            get;
            private set;
        }

        public int AllocatedSlots => checked(_pages.Count * PageSize);

        public T this[int id] => TryGetValue(id, out var value)
            ? value : throw new KeyNotFoundException();
        #endregion

        #region Methods
        public void Add(int id, T value)
        {
            if (id < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(id));
            }

            int pageIndex = id >> PageShift;
            int offset = id & (PageSize - 1);
            if (!_pages.TryGetValue(pageIndex, out var page))
            {
                page = new Page();
                _pages.Add(pageIndex, page);
            }
            int word = offset >> 6;
            ulong bit = 1UL << (offset & 63);
            if ((page.Present[word] & bit) != 0)
            {
                throw new ArgumentException("Duplicate ID.", nameof(id));
            }
            page.Values[offset] = value;
            page.Present[word] |= bit;
            Count++;
        }

        public bool TryGetValue(int id, out T value)
        {
            if (id >= 0 && _pages.TryGetValue(id >> PageShift, out var page))
            {
                int offset = id & (PageSize - 1);
                if ((page.Present[offset >> 6] & (1UL << (offset & 63))) != 0)
                {
                    value = page.Values[offset];
                    return true;
                }
            }

            value = default;
            return false;
        }

        public void Clear()
        {
            _pages.Clear();
            Count = 0;
        }

        public IEnumerator<KeyValuePair<int, T>> GetEnumerator()
        {
            foreach (var pair in _pages)
            {
                for (int word = 0; word < pair.Value.Present.Length; word++)
                {
                    ulong present = pair.Value.Present[word];
                    while (present != 0)
                    {
                        int bit = BitOperations.TrailingZeroCount(present);
                        int offset = word * 64 + bit;
                        yield return new KeyValuePair<int, T>((pair.Key << PageShift) + offset, pair.Value.Values[offset]);
                        present &= present - 1;
                    }
                }
            }
        }

        IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
        #endregion
    }
}
''')
edit('Demo.Web.Core/Demo.Web.Core.csproj','    <Compile Include="SparseWeakIndex.cs" />','    <Compile Include="SparseWeakIndex.cs" />\n    <Compile Include="PagedIdIndex.cs" />')
# Map reverse lookups retain the same exact sample object. No per-ID key/hash entry.
rel='Demo.Web.Visualization/MapSampleBuilder.cs'
edit(rel,'public Dictionary<int, MapSample> SampleById','public PagedIdIndex<MapSample> SampleById')
edit(rel,'} = new Dictionary<int, MapSample>();','} = new PagedIdIndex<MapSample>();')
rel='Demo.Web.Visualization/WaferMapViewModel.cs'
edit(rel,'private Dictionary<int, MapSample> _sampleById = new Dictionary<int, MapSample>();','private PagedIdIndex<MapSample> _sampleById = new PagedIdIndex<MapSample>();')
edit(rel,'_sampleById = new Dictionary<int, MapSample>();','_sampleById = new PagedIdIndex<MapSample>();')

# Packed chart buckets (CSR-like). Keys retain encounter order; each bin's
# IDs retain input order. Lookup uses paged indexes, not a List object per pixel.
p=projects/'Demo.Web.Visualization/DistributionIndex.cs'
s=p.read_text()
s=replace(s,'using System.Collections.Generic;','using System.Collections.Generic;\nusing System.Collections;')
a=s.index('        public Dictionary<int, List<int>> Bins');b=s.index('        public double Mean',a)
s=s[:a]+'''        public PackedBins Bins
        {
            get;
            private set;
        } = PackedBins.Empty;

        public PagedIdIndex<int> BinById
        {
            get;
        } = new PagedIdIndex<int>();

'''+s[b:]
a=s.index('        private IEnumerable<int> BuildSteps');b=s.index('        public int[] Hit',a)
s=s[:a]+'''        // 한 번의 원본 열거로 ID와 버킷 슬롯을 수집하고, 두 번째 배열 순회로
        // 각 픽셀의 ID를 연속 저장한다. 준비 도중에도 기존 게시 인덱스는 유지된다.
        private IEnumerable<int> BuildSteps(IEnumerable<Measurement> rows, int count)
        {
            if (count < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(count));
            }

            var slots = new PagedIdIndex<int>();
            var keys = new List<int>();
            var counts = new List<int>();
            var inputIds = new int[count];
            var inputSlots = new int[count];
            double sum = 0;
            int i = 0;
            foreach (var row in rows)
            {
                if (i >= count)
                {
                    throw new InvalidOperationException("Distribution scope count changed during preparation.");
                }

                int x = (int)Math.Round(36 + (double)i / Math.Max(1, count - 1) * (Width - 55));
                int y = Math.Clamp((int)Math.Round(25 + (36 - row.CD) * 22.5), 0, Height - 1);
                int key = y * Width + x;
                if (!slots.TryGetValue(key, out int slot))
                {
                    slot = keys.Count;
                    slots.Add(key, slot);
                    keys.Add(key);
                    counts.Add(0);
                }

                counts[slot]++;
                inputIds[i] = row.Id;
                inputSlots[i] = slot;
                BinById.Add(row.Id, key);
                sum += row.CD;
                if ((++i & 511) == 0)
                {
                    yield return i;
                }
            }

            if (i != count)
            {
                throw new InvalidOperationException("Distribution scope count changed during preparation.");
            }

            var starts = new int[keys.Count + 1];
            var cursor = new int[keys.Count];
            for (int slot = 0; slot < keys.Count; slot++)
            {
                cursor[slot] = starts[slot];
                starts[slot + 1] = starts[slot] + counts[slot];
                if ((slot & 511) == 511)
                {
                    yield return slot;
                }
            }

            var ids = new int[count];
            for (i = 0; i < count; i++)
            {
                ids[cursor[inputSlots[i]]++] = inputIds[i];
                if ((i & 511) == 511)
                {
                    yield return i;
                }
            }

            Bins = new PackedBins(keys.ToArray(), starts, ids, slots);
            Mean = count == 0 ? 0 : sum / count;
        }

        // 실제 저장 배열은 하나씩 소유하고 조회는 복사 없이 읽기 전용 구간으로 반환한다.
        internal sealed class PackedBins : IEnumerable<KeyValuePair<int, IReadOnlyList<int>>>
        {
            #region Fields
            private readonly int[] _keys;
            private readonly int[] _starts;
            private readonly int[] _ids;
            private readonly PagedIdIndex<int> _slots;
            #endregion

            #region Properties
            public static PackedBins Empty { get; } = new PackedBins(Array.Empty<int>(),
                new int[1], Array.Empty<int>(), new PagedIdIndex<int>());

            public int Count => _keys.Length;

            public IReadOnlyList<int> Keys => _keys;

            public int StoredIds => _ids.Length;

            public int ArrayBytes => checked((_keys.Length + _starts.Length + _ids.Length + _slots.AllocatedSlots) * sizeof(int));
            #endregion

            #region Constructors
            internal PackedBins(int[] keys, int[] starts, int[] ids, PagedIdIndex<int> slots)
            {
                _keys = keys;
                _starts = starts;
                _ids = ids;
                _slots = slots;
            }
            #endregion

            #region Methods
            public bool TryGetSlot(int key, out int slot) => _slots.TryGetValue(key, out slot);

            public bool TryGetValue(int key, out IReadOnlyList<int> ids)
            {
                if (TryGetSlot(key, out int slot))
                {
                    ids = GetIds(slot);
                    return true;
                }
                ids = null;
                return false;
            }

            public ArraySegment<int> GetIds(int slot) =>
                new ArraySegment<int>(_ids, _starts[slot], _starts[slot + 1] - _starts[slot]);

            public IEnumerator<KeyValuePair<int, IReadOnlyList<int>>> GetEnumerator()
            {
                for (int i = 0; i < _keys.Length; i++)
                {
                    yield return new KeyValuePair<int, IReadOnlyList<int>>(_keys[i], GetIds(i));
                }
            }

            IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
            #endregion
        }

'''+s[b:]
s=replace(s,'                List<int> match = null;','                IReadOnlyList<int> match = null;')
# Avoid LINQ allocation: only the matched bin is copied, not the stored data.
s=replace(s,'                return match?.ToArray() ?? Array.Empty<int>();','''                if (match == null)
                {
                    return Array.Empty<int>();
                }

                var hit = new int[match.Count];
                for (int i = 0; i < hit.Length; i++)
                {
                    hit[i] = match[i];
                }
                return hit;''')
p.write_text(s)
# Count selected points in the already-known bin slots instead of a second hash table.
rel='Demo.Web.Visualization/DistributionPlot.cs'
edit(rel,'private readonly Dictionary<int, int> _selectedCounts = new Dictionary<int, int>();','private int[] _selectedCounts = Array.Empty<int>();')
edit(rel,'            _index = index;\n            var bitmap','            _index = index;\n            _selectedCounts = new int[index.Bins.Count];\n            var bitmap')
edit(rel,'        public void RenderSelection(IReadOnlySet<int> selected)\n        {\n            _selectedCounts.Clear();','        public void RenderSelection(IReadOnlySet<int> selected)\n        {\n            Array.Clear(_selectedCounts, 0, _selectedCounts.Length);')
edit(rel,'''            if (!_index.BinById.TryGetValue(id, out int key))
            {
                return false;
            }

            _selectedCounts.TryGetValue(key, out int oldCount);''','''            if (!_index.BinById.TryGetValue(id, out int key) || !_index.Bins.TryGetSlot(key, out int slot))
            {
                return false;
            }

            int oldCount = _selectedCounts[slot];''')
edit(rel,'''            if (count == 0)
            {
                _selectedCounts.Remove(key);
            }
            else
            {
                _selectedCounts[key] = count;
            }''','''            _selectedCounts[slot] = count;''')
edit(rel,'''            _index.Bins.Clear();
            _index.BinById.Clear();
            _selectedCounts.Clear();''','''            _index = new DistributionIndex();
            _selectedCounts = Array.Empty<int>();''')

# Preview termination must finish even when an observer or a child fails.
rel='MmsWebLab/PreviewMapCache.cs'
edit(rel,'''            _capacity = capacity;''','''            if (capacity < 1)
            {
                throw new ArgumentOutOfRangeException(nameof(capacity));
            }
            _capacity = capacity;''')
edit(rel,'''                if (!_disposed && !cancelled)
                {
                    changed();
                }
                CompleteDrain();''','''                try
                {
                    if (!_disposed && !cancelled)
                    {
                        changed();
                    }
                }
                catch (Exception error)
                {
                    // 상태 통지의 실패가 계산 게이트의 해제를 막지 않도록 한다.
                    Console.Error.WriteLine(error);
                }
                finally
                {
                    CompleteDrain();
                }''')
edit(rel,'''            if (!_entries.TryGetValue(key, out var entry) || entry.Readers == 0)''','''            if (_disposed || !_entries.TryGetValue(key, out var entry) || entry.Readers == 0)''')
edit(rel,'''            entry.Pending?.Cancel();
            entry.Map.Dispose();''','''            ReleaseEntry(entry);''')
edit(rel,'''        private void Trim()
        {''','''        private static void ReleaseEntry(Entry entry)
        {
            try
            {
                entry.Pending?.Cancel();
            }
            finally
            {
                entry.Map.Dispose();
            }
        }

        private void Trim()
        {''')
edit(rel,'''            _disposed = true;
            foreach (var entry in _entries.Values)
            {
                entry.Pending?.Cancel();
                entry.Map.Dispose();
            }
            _entries.Clear();
            _recency.Clear();
            CompleteDrain();''','''            _disposed = true;
            var entries = _entries.Values.ToArray();
            _entries.Clear();
            _recency.Clear();
            List<Exception> failures = null;
            try
            {
                foreach (var entry in entries)
                {
                    try
                    {
                        ReleaseEntry(entry);
                    }
                    catch (Exception error)
                    {
                        (failures ??= new List<Exception>()).Add(error);
                    }
                }
            }
            finally
            {
                CompleteDrain();
            }

            if (failures != null)
            {
                throw new AggregateException("Failed to release preview entries.", failures);
            }''')
edit(rel,'''        public Task CloseAsync()
        {
            _drained ??= new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            Dispose();
            CompleteDrain();
            return _drained.Task;
        }''','''        public async Task CloseAsync()
        {
            _drained ??= new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            try
            {
                Dispose();
            }
            finally
            {
                CompleteDrain();
                await _drained.Task;
            }
        }''')
# Direct independent reference test: input ordering, complete bucket membership,
# sparse keys, duplicate/default value and invalid IDs; not self-comparison.
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
needle='        Console.WriteLine("CORE78_PASS: Job arrays, four map scopes, 200 chart hits, pre-cancelled preparations");'
s=replace(s,needle,needle+'''
        var paged = new PagedIdIndex<int>();
        paged.Add(0,0);
        paged.Add(255,1);
        paged.Add(256,2);
        paged.Add(99999,3);
        Assert(paged.Count==4 && paged.AllocatedSlots==768 && paged[0]==0 && paged[99999]==3 &&
            !paged.TryGetValue(254,out _) && !paged.TryGetValue(-1,out _), "Sparse pages and zero-valued presence");
        bool duplicateRejected=false;
        try { paged.Add(0,99); } catch (ArgumentException) { duplicateRejected=true; }
        Assert(duplicateRejected && paged[0]==0 && paged.Count==4, "Duplicate rejects without mutation");
        paged.Clear();
        Assert(paged.Count==0 && paged.AllocatedSlots==0 && !paged.Any(), "Page clear");
        foreach (var scopeRows in new[]{rows,rows.Where(r=>r.Lot==1 && r.Die==7).ToArray(),Array.Empty<Measurement>()})
        {
            var packed = await DistributionIndex.BuildAsync(scopeRows,CancellationToken.None);
            var oracle = scopeRows.Select((r,i)=>(Id:r.Id,Key:
                Math.Clamp((int)Math.Round(25+(36-r.CD)*22.5),0,DistributionIndex.Height-1)*DistributionIndex.Width+
                (int)Math.Round(36+(double)i/Math.Max(1,scopeRows.Length-1)*(DistributionIndex.Width-55))))
                .GroupBy(x=>x.Key).ToArray();
            Assert(packed.Bins.Keys.SequenceEqual(oracle.Select(g=>g.Key)) &&
                packed.Bins.StoredIds==scopeRows.Length && packed.BinById.Count==scopeRows.Length, "Packed bucket order and cardinality");
            foreach(var group in oracle)
            {
                Assert(packed.Bins.TryGetValue(group.Key,out var ids) && ids.SequenceEqual(group.Select(x=>x.Id)), "Packed bin exact IDs");
                foreach(var value in group)
                {
                    Assert(packed.BinById[value.Id]==group.Key,"Reverse bin exact key");
                }
            }
            Assert(packed.BinById.AllocatedSlots<=100096,"Reverse storage bounded by dense ID range");
            Console.WriteLine($"CORE98_PACKED_SCOPE rows={scopeRows.Length} bins={packed.Bins.Count} bytes={packed.Bins.ArrayBytes} reverseSlots={packed.BinById.AllocatedSlots}");
        }
        Console.WriteLine("CORE98_PACKED_INDEX_PASS");
''')
p.write_text(s)
# Exercise the actual preview cache algorithm in CoreTests, with a UI-free
# WaferMapViewModel disposal probe standing in for its UI-dependent resource.
p=root/'verification/CoreTests/CoreTests.csproj';s=p.read_text()
p.write_text(replace(s,'    <Compile Include="../../projects/Demo.Web.Foundation/DisposableCollection.cs" Link="DisposableCollection.cs" />','    <Compile Include="../../projects/Demo.Web.Foundation/DisposableCollection.cs" Link="DisposableCollection.cs" />\n    <Compile Include="../../projects/MmsWebLab/PreviewMapCache.cs" Link="PreviewMapCache.cs" />'))
p=root/'verification/CoreTests/PreviewMapProbe.cs'
p.write_text('''using System;
namespace MmsWebLab
{
    // Test double for the real UI-dependent map resource. The cache itself is actual production source.
    public sealed class WaferMapViewModel : IDisposable
    {
        private readonly bool _fail;
        public int Disposals { get; private set; }
        public WaferMapViewModel(bool fail = false) { _fail = fail; }
        public void Dispose()
        {
            Disposals++;
            if (_fail) throw new InvalidOperationException("Injected map dispose failure");
        }
    }
}
''')
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
needle='        Console.WriteLine("CORE98_PACKED_INDEX_PASS");'
s=replace(s,needle,needle+'''
        var preview = new PreviewMapCache(2);
        var firstMap = new WaferMapViewModel(true);
        var secondMap = new WaferMapViewModel();
        var started = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var drained = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        preview.Acquire("active",()=>firstMap,async (m,token)=>
        {
            started.TrySetResult(true);
            try { await Task.Delay(Timeout.Infinite,token); }
            finally { drained.TrySetResult(true); }
        },()=>{});
        await started.Task.WaitAsync(TimeSpan.FromSeconds(5));
        preview.Acquire("queued",()=>secondMap,(m,token)=>Task.Delay(Timeout.Infinite,token),()=>{});
        bool releaseFailed=false;
        try { await preview.CloseAsync().WaitAsync(TimeSpan.FromSeconds(5)); }
        catch(AggregateException error) { releaseFailed=error.InnerExceptions.Count==1; }
        Assert(releaseFailed && drained.Task.IsCompleted && firstMap.Disposals==1 &&
            secondMap.Disposals==1 && preview.Count==0,"Preview all children and running task drained despite injected dispose failure");
        await preview.CloseAsync().WaitAsync(TimeSpan.FromSeconds(5));
        var observerCache = new PreviewMapCache(1);
        var notified = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var observerMap = new WaferMapViewModel();
        observerCache.Acquire("notify",()=>observerMap,(m,token)=>Task.CompletedTask,()=>
        {
            notified.TrySetResult(true);
            throw new InvalidOperationException("Injected observer failure");
        });
        await notified.Task.WaitAsync(TimeSpan.FromSeconds(5));
        await observerCache.CloseAsync().WaitAsync(TimeSpan.FromSeconds(5));
        Assert(observerMap.Disposals==1 && observerCache.Count==0,"Preview observer exception cannot prevent cleanup");
        Console.WriteLine("CORE98_PREVIEW_DRAIN_PASS");
''')
p.write_text(s)
# Update source inspector anchors for actual code, without changing old references.
p=projects/'MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('97-candidate','98-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE97_BUILD_PASS','CANDIDATE98_BUILD_PASS'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(projects/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        ref['anchor']=ref['anchor'].replace('public Dictionary<int, List<int>> Bins','public PackedBins Bins').replace('public Dictionary<int, int> BinById','public PagedIdIndex<int> BinById').replace('public Dictionary<int, MapSample> SampleById','public PagedIdIndex<MapSample> SampleById').replace('private Dictionary<int, MapSample> _sampleById','private PagedIdIndex<MapSample> _sampleById')
        if ref['file']=='MmsWebLab/PreviewMapCache.cs' and ref['anchor']=='public Task CloseAsync()':
            ref['anchor']='public async Task CloseAsync()'
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
for key,file,anchor in [('web78-data','Demo.Web.Core/PagedIdIndex.cs','public sealed class PagedIdIndex<T>'),('web78-data','Demo.Web.Visualization/DistributionIndex.cs','internal sealed class PackedBins')]:
    lines=(projects/file).read_text().splitlines()
    a[key]['refs'].append({'file':file,'line':next(i+1 for i,line in enumerate(lines) if anchor in line),'anchor':anchor})
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'97-candidate',b'98-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration97','/tmp/integration98').replace('/tmp/site97','/tmp/site98').replace('/tmp/mms97.zip','/tmp/mms98.zip').replace('INTEGRATED97_PASS','INTEGRATED98_PASS').replace('HTTP97_INTEGRATED_PASS','HTTP98_INTEGRATED_PASS').replace('files.count()==144','files.count()==145').replace('144 exact sources','145 exact sources'))
for directory,out in [(root,Path('/tmp/mms98.zip')),(integration,Path('/tmp/integration98.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH98_PASS',flush=True)
