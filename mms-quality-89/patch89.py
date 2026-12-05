from pathlib import Path
import json, zipfile, hashlib, re, sys
root=Path(sys.argv[1]); integration=Path(sys.argv[2])
changed=set()
def edit(rel,old,new):
    p=root/'projects'/rel
    s=p.read_text(encoding='utf-8-sig')
    assert s.count(old)==1,(rel,old[:150],s.count(old))
    p.write_text(s.replace(old,new),encoding='utf-8')
    changed.add(rel)
def ins(rel,old,after):
    edit(rel,old,old+after)
# Keep the actual ReactiveUI MessageBus and GUID routing, but scope the message source to the report.
# The global default bus can retain last payloads and make closed catalog lifetimes unnecessarily global.
for rel in ('AnalysisItemViewModel.cs','AnalysisPanelViewModel.cs'):
    path='MmsWebLab/'+rel
    ins(path,'using System;\n','using ReactiveUI;\n')
    if rel.startswith('AnalysisItem'):
        edit(path,'protected AnalysisItemViewModel(string parent) : base(parent)','protected AnalysisItemViewModel(string parent, IMessageBus bus) : base(parent)')
        ins(path,'        public void Select(int[] ids, bool toggle) => _link.Select(ids, toggle);\n','\n        protected void RequestOriginal(int id, int jobId) => _link.RequestOriginal(id, jobId);\n')
    else:
        edit(path,'protected AnalysisPanelViewModel(string parent, Type view, string header) : base(parent, view, header, false)','protected AnalysisPanelViewModel(string parent, Type view, string header, IMessageBus bus) : base(parent, view, header, false)')
    edit(path,'new ScopedSelectionLink(ParentGUID, CurrentGUID)','new ScopedSelectionLink(ParentGUID, CurrentGUID, bus)')
path='MmsWebLab/ScopedSelectionLink.cs'
edit(path,'        private readonly IDisposable _subscription;','        private IDisposable _subscription;\n        private IMessageBus _bus;')
edit(path,'public ScopedSelectionLink(string parent, string current)','public ScopedSelectionLink(string parent, string current, IMessageBus bus)')
edit(path,'            _subscription = MessageBus.Current.Listen<AnalysisChanged>()','            _bus = bus ?? throw new ArgumentNullException(nameof(bus));\n            _subscription = _bus.Listen<AnalysisChanged>()')
p=root/'projects'/path
p.write_text(p.read_text().replace('MessageBus.Current.SendMessage','_bus.SendMessage'))
ins(path,'        public void Dispose()\n','')
edit(path,'        public void Dispose()\n        {','''        public void RequestOriginal(int id, int jobId)
        {
            if (!_disposed)
            {
                _bus.SendMessage(new OriginalImageRequest(_parent, id, jobId));
            }
        }

        public void Dispose()
        {''')
edit(path,'            _subscription.Dispose();','            _subscription.Dispose();\n            _subscription = null;\n            _bus = null;')
path='MmsWebLab/MeasureWaferMapViewModel.cs'
edit(path,'public MeasureWaferMapViewModel(string parent) : base(parent)','public MeasureWaferMapViewModel(string parent, IMessageBus bus) : base(parent, bus)')
edit(path,'MessageBus.Current.SendMessage(new OriginalImageRequest(ParentGUID, row.Id, row.JobID));','RequestOriginal(row.Id, row.JobID);')
for file,old,new in [
 ('MeasureDieMapViewModel.cs','public MeasureDieMapViewModel(string parent) : base(parent, typeof(MapView), "DieMap")','public MeasureDieMapViewModel(string parent, IMessageBus bus) : base(parent, typeof(MapView), "DieMap", bus)'),
 ('GroupingLineChartViewModel.cs','public GroupingLineChartViewModel(string parent) : base(parent, typeof(ChartPanelView), "Chart")','public GroupingLineChartViewModel(string parent, IMessageBus bus) : base(parent, typeof(ChartPanelView), "Chart", bus)'),
 ('DetailedMeasureViewModel.cs','public DetailedMeasureViewModel(string parent, AnalysisState state, MeasureDataList items) : base(parent, typeof(DetailPanelView), "Details")','public DetailedMeasureViewModel(string parent, AnalysisState state, MeasureDataList items, IMessageBus bus) : base(parent, typeof(DetailPanelView), "Details", bus)'),
 ('ThumbnailGroupViewModel.cs','public ThumbnailGroupViewModel(string parent, IOriginalImageService originalImages) : base(parent, typeof(ThumbnailPanelView), "Thumbnail")','public ThumbnailGroupViewModel(string parent, IOriginalImageService originalImages, IMessageBus bus) : base(parent, typeof(ThumbnailPanelView), "Thumbnail", bus)')]:
    path='MmsWebLab/'+file
    if 'using ReactiveUI;' not in (root/'projects'/path).read_text():
        p=root/'projects'/path;p.write_text('using ReactiveUI;\n'+p.read_text())
    edit(path,old,new)
edit('MmsWebLab/ThumbnailGroupViewModel.cs','Subscriptions.Add(MessageBus.Current.Listen<OriginalImageRequest>()','Subscriptions.Add(bus.Listen<OriginalImageRequest>()')
path='MmsWebLab/ReportSession.cs'
ins(path,'        private readonly AnalysisState _state;\n','        private IMessageBus _bus;\n')
ins(path,'            _state = state ?? throw new ArgumentNullException(nameof(state));\n','''            _bus = new MessageBus();
            ReportLifetimeDiagnostics.Track("Report", this);
            ReportLifetimeDiagnostics.Track("State", _state);
            ReportLifetimeDiagnostics.Track("Rows", _state.DetailRows);
            ReportLifetimeDiagnostics.Track("MessageBus", _bus);
''')
for a,b in [
 ('new MeasureWaferMapViewModel(CurrentGUID)','new MeasureWaferMapViewModel(CurrentGUID, _bus)'),
 ('new MeasureDieMapViewModel(CurrentGUID)','new MeasureDieMapViewModel(CurrentGUID, _bus)'),
 ('new GroupingLineChartViewModel(CurrentGUID)','new GroupingLineChartViewModel(CurrentGUID, _bus)'),
 ('new DetailedMeasureViewModel(CurrentGUID, _state, new MeasureDataList(_state.DetailRows, _items, new MeasurementOrder(_state.DetailRows)))','new DetailedMeasureViewModel(CurrentGUID, _state, new MeasureDataList(_state.DetailRows, _items, new MeasurementOrder(_state.DetailRows)), _bus)'),
 ('new ThumbnailGroupViewModel(CurrentGUID, createOriginalImages(_store))','new ThumbnailGroupViewModel(CurrentGUID, createOriginalImages(_store), _bus)'),
 ('MessageBus.Current.Listen<SelectionRequest>()','_bus.Listen<SelectionRequest>()'),
 ('MessageBus.Current.SendMessage(new AnalysisChanged','_bus.SendMessage(new AnalysisChanged')]:
    edit(path,a,b)
ins(path,'            _items.Release();\n','            _bus = null;\n')
# Release the detail list and anchor after its view is detached, with safe late binding reads.
path='MmsWebLab/DetailedMeasureViewModel.cs'
edit(path,'private readonly AnalysisState _state;','private AnalysisState _state;')
edit(path,'public Measurement[] Rows => _state.DetailRows;','public Measurement[] Rows => _state?.DetailRows ?? Array.Empty<Measurement>();')
edit(path,'public string SortOrderText => $"정렬:','public string SortOrderText => Items == null ? string.Empty : $"정렬:')
edit(path,'public string SummaryText => $"전체','public string SummaryText => _state == null ? string.Empty : $"전체')
edit(path,'if (Enum.TryParse(column, out MeasurementSortColumn sort))','if (Items != null && Enum.TryParse(column, out MeasurementSortColumn sort))')
edit(path,'if (item == null)','if (item == null || Items == null)')
ins(path,'        private void HandleKeyInput(KeyEventArgs e)\n        {\n','            if (IsDisposed) return;\n\n')
edit(path,'        private void SelectAll()\n        {\n            SelectEntireReport();\n        }','''        private void SelectAll()
        {
            SelectEntireReport();
        }

        protected override void DisposeManagedObjects()
        {
            _anchor = null;
            Items = null;
            _state = null;
        }''')
# Do not retain a completed refresh task or the report's notification delegate after close.
path='MmsWebLab/ReportMapCoordinator.cs'
edit(path,'private readonly Action _notify;','private Action _notify;')
ins(path,'                _request = null;\n','                _refresh = null;\n')
ins(path,'            _disposed = true;\n            _active = false;\n','            _notify = null;\n')
# Diagnostic tracking is disabled by default; only weak references, bounded by live objects and type count.
path='MmsWebLab/ReportLifetimeDiagnostics.cs'
p=root/'projects'/path
assert not p.exists()
p.write_text('''using System;
using System.Collections.Generic;
using System.Text;

namespace MmsWebLab
{
    // 외부 진단이 요청한 경우에만 객체 수명을 관찰한다. 관리 객체를 강하게 참조하지 않는다.
    public static class ReportLifetimeDiagnostics
    {
        private sealed class Observation
        {
            public int Created;
            public readonly List<WeakReference<object>> References = new List<WeakReference<object>>();
        }

        private static readonly Dictionary<string, Observation> _observations = new Dictionary<string, Observation>();
        private static bool _enabled;

        public static void Begin()
        {
            _observations.Clear();
            _enabled = true;
        }

        public static void End()
        {
            _enabled = false;
            _observations.Clear();
        }

        internal static void Track(string kind, object value)
        {
            if (!_enabled)
            {
                return;
            }

            if (!_observations.TryGetValue(kind, out var observation))
            {
                observation = new Observation();
                _observations.Add(kind, observation);
            }

            observation.Created++;
            if ((observation.Created & 31) == 0)
            {
                observation.References.RemoveAll(reference => !reference.TryGetTarget(out _));
            }
            observation.References.Add(new WeakReference<object>(value));
        }

        public static string Snapshot()
        {
            var text = new StringBuilder();
            foreach (var pair in _observations)
            {
                var observation = pair.Value;
                observation.References.RemoveAll(reference => !reference.TryGetTarget(out _));
                if (text.Length != 0)
                {
                    text.Append(';');
                }
                text.Append(pair.Key).Append(':').Append(observation.Created).Append(':').Append(observation.References.Count);
            }

            return text.ToString();
        }
    }
}
''')
changed.add(path)
ins('MmsWebLab/MmsWebLab.csproj','    <Compile Include="ReportMapCoordinator.cs" />\n','    <Compile Include="ReportLifetimeDiagnostics.cs" />\n')
for file,anchor,kind in [
 ('DeferredReportSession.cs','            _count = count;\n','Deferred'),
 ('DeferredReportView.xaml.cs','            InitializeComponent();\n','DeferredView'),
 ('ReportView.xaml.cs','            InitializeComponent();\n','ReportView'),
 ('OriginalImageWindow.xaml.cs','            InitializeComponent();\n','OriginalWindow'),
 ('OriginalImageViewModel.cs','            _rows = rows;\n','OriginalModel')]:
    ins('MmsWebLab/'+file,anchor,'            ReportLifetimeDiagnostics.Track("'+kind+'", this);\n')
path='MmsWebLab.Browser/RuntimeDiagnostics.cs'
edit(path,'        [JSExport]\n        public static string ManagedHeapSnapshot()','''        [JSExport]
        public static void BeginLifetimeObservation() => ReportLifetimeDiagnostics.Begin();

        [JSExport]
        public static string LifetimeSnapshot()
        {
            GC.GetTotalMemory(true);
            return ReportLifetimeDiagnostics.Snapshot();
        }

        [JSExport]
        public static void EndLifetimeObservation() => ReportLifetimeDiagnostics.End();

        [JSExport]
        public static string ManagedHeapSnapshot()''')
# Cache weight is a conservative decoded RGBA estimate from actual validated JPEG/PNG dimensions.
# Existing generic cache API remains; explicit weight overload avoids per-image wrapper allocation.
path='Demo.Web.Core/ViewCache.cs'
edit(path,'        public bool TryGet(TKey key, out TView view)\n        {','''        public bool TryGet(TKey key, out TView view) => TryGet(key, out view, out _);

        public bool TryGet(TKey key, out TView view, out long weight)
        {''')
ins(path,'                view = hit.View;\n','                weight = hit.Weight;\n')
ins(path,'            view = null;\n','            weight = 0;\n')
edit(path,'        private TView Add(TKey key, TView view)\n        {','''        public TView GetOrAdd(TKey key, TView view, long weight)
        {
            if (weight < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(weight));
            }

            return TryGet(key, out var cached) ? cached : Add(key, view, weight);
        }

        private TView Add(TKey key, TView view)
        {
            if (view == null)
            {
                throw new ArgumentNullException(nameof(view));
            }
            return Add(key, view, Math.Max(0, _weight?.Invoke(key, view) ?? 0));
        }

        private TView Add(TKey key, TView view, long weight)
        {''')
edit(path,'            long weight = Math.Max(0, _weight?.Invoke(key, view) ?? 0);\n','')
path='Demo.Web.Imaging/ImagePayload.cs'
edit(path,'if (!HasImageEnvelope(result.GetBuffer(), (int)result.Length))','if (EstimateDecodedBytes(result) == 0)')
edit(path,'        private static bool HasImageEnvelope(byte[] bytes, int count)\n        {','''        // Header bounds are not a full decoder. This estimate represents one RGBA surface, not all browser allocations.
        public static long EstimateDecodedBytes(MemoryStream stream)
        {
            if (stream == null || stream.Length > MaximumBytes || !stream.TryGetBuffer(out var segment))
            {
                return 0;
            }

            return EstimateDecodedBytes(segment.Array, segment.Offset, segment.Count);
        }

        private static long EstimateDecodedBytes(byte[] bytes, int start, int length)
        {
            int count = start + length;''')
edit(path,'''            if (count >= 4 && bytes[0] == 0xff && bytes[1] == 0xd8 && bytes[count - 2] == 0xff && bytes[count - 1] == 0xd9)
            {
                return HasJpegFrame(bytes, count);
            }

            return count >= 57 && bytes[0] == 137 && bytes[1] == 80 && bytes[2] == 78 && bytes[3] == 71 &&
                bytes[4] == 13 && bytes[5] == 10 && bytes[6] == 26 && bytes[7] == 10 &&
                ReadUInt32(bytes, 8) == 13 && bytes[12] == 73 && bytes[13] == 72 && bytes[14] == 68 && bytes[15] == 82 &&
                HasBoundedDimensions(ReadUInt32(bytes, 16), ReadUInt32(bytes, 20)) &&
                ReadUInt32(bytes, count - 12) == 0 &&
                bytes[count - 8] == 73 && bytes[count - 7] == 69 && bytes[count - 6] == 78 && bytes[count - 5] == 68;''','''            if (length >= 4 && bytes[start] == 0xff && bytes[start + 1] == 0xd8 && bytes[count - 2] == 0xff && bytes[count - 1] == 0xd9)
            {
                return EstimateJpegBytes(bytes, start, count);
            }

            if (length < 57 || bytes[start] != 137 || bytes[start + 1] != 80 || bytes[start + 2] != 78 || bytes[start + 3] != 71 ||
                bytes[start + 4] != 13 || bytes[start + 5] != 10 || bytes[start + 6] != 26 || bytes[start + 7] != 10 ||
                ReadUInt32(bytes, start + 8) != 13 || bytes[start + 12] != 73 || bytes[start + 13] != 72 || bytes[start + 14] != 68 || bytes[start + 15] != 82 ||
                ReadUInt32(bytes, count - 12) != 0 ||
                bytes[count - 8] != 73 || bytes[count - 7] != 69 || bytes[count - 6] != 78 || bytes[count - 5] != 68)
            {
                return 0;
            }

            return EstimateBytes(ReadUInt32(bytes, start + 16), ReadUInt32(bytes, start + 20));''')
edit(path,'''        private static bool HasBoundedDimensions(uint width, uint height) =>
            width > 0 && height > 0 && width <= MaximumDimension && height <= MaximumDimension &&
            (long)width * height <= MaximumPixels;''','''        private static long EstimateBytes(uint width, uint height) =>
            width > 0 && height > 0 && width <= MaximumDimension && height <= MaximumDimension &&
            (long)width * height <= MaximumPixels ? (long)width * height * 4 : 0;''')
edit(path,'private static bool HasJpegFrame(byte[] bytes, int count)','private static long EstimateJpegBytes(byte[] bytes, int start, int count)')
edit(path,'int offset = 2;','int offset = start + 2;')
p=root/'projects'/path
s=p.read_text()
s=s.replace('return false;','return 0;').replace('''return length >= 11 && bytes[offset + 7] > 0 &&
                        length == 8 + 3 * bytes[offset + 7] &&
                        HasBoundedDimensions((uint)ReadUInt16(bytes, offset + 5), (uint)ReadUInt16(bytes, offset + 3));''','''return length >= 11 && bytes[offset + 7] > 0 &&
                        length == 8 + 3 * bytes[offset + 7]
                        ? EstimateBytes((uint)ReadUInt16(bytes, offset + 5), (uint)ReadUInt16(bytes, offset + 3)) : 0;''')
assert 'HasBoundedDimensions' not in s and 'return false;' not in s
p.write_text(s)
path='Demo.Web.Imaging/ImageFetchResult.cs'
ins(path,'        public ImageFetchStatus Status\n        {\n            get;\n        }\n','\n        public long EstimatedDecodedBytes\n        {\n            get;\n        }\n')
edit(path,'public ImageFetchResult(BitmapSource image, ImageFetchStatus status)','public ImageFetchResult(BitmapSource image, ImageFetchStatus status, long estimatedDecodedBytes = 0)')
ins(path,'            Status = status;\n','            EstimatedDecodedBytes = estimatedDecodedBytes;\n')
path='Demo.Web.Imaging/ThumbnailImageStore.cs'
edit(path,'(48, 12L * 1024 * 1024, (key, image) => (long)key.Item2 * key.Item2 * 4);','(48, 12L * 1024 * 1024);')
edit(path,'_cache.TryGet(cacheKey, out image)','_cache.TryGet(cacheKey, out image, out long weight)')
edit(path,'new ImageFetchResult(image, ImageFetchStatus.Loaded)','new ImageFetchResult(image, ImageFetchStatus.Loaded, weight)')
edit(path,'_cache.GetOrAdd((key.Id, key.Size, key.Http), result.Image);','_cache.GetOrAdd((key.Id, key.Size, key.Http), result.Image, result.EstimatedDecodedBytes);')
edit(path,'new ImageFetchResult(await SyntheticImage.CreateAsync(row, size, token), ImageFetchStatus.Loaded)','new ImageFetchResult(await SyntheticImage.CreateAsync(row, size, token), ImageFetchStatus.Loaded, (long)size * size * 4)')
edit(path,'return new ImageFetchResult(bitmap, ImageFetchStatus.Loaded);','return new ImageFetchResult(bitmap, ImageFetchStatus.Loaded, ImagePayload.EstimateDecodedBytes(stream));')
# The stream must be measured before SetSource, which may advance or close it depending on runtime.
edit(path,'''                        var bitmap = new BitmapImage();
                        bitmap.SetSource(stream);
                        return new ImageFetchResult(bitmap, ImageFetchStatus.Loaded, ImagePayload.EstimateDecodedBytes(stream));''','''                        long decodedBytes = ImagePayload.EstimateDecodedBytes(stream);
                        var bitmap = new BitmapImage();
                        bitmap.SetSource(stream);
                        return new ImageFetchResult(bitmap, ImageFetchStatus.Loaded, decodedBytes);''')
path='MmsWebLab/OriginalImageViewModel.cs'
edit(path,'(8, 12L * 1024 * 1024, (key, image) => 600L * 600 * 4);','(8, 12L * 1024 * 1024);')
edit(path,'''                    ImageFetchStatus status = ImageFetchStatus.Loaded;
                    if (!_cache.TryGet(key, out image))
                    {
                        var result = await _store.GetOriginalAsync(row, token);
                        image = result.Image;
                        status = result.Status;
                    }''','''                    ImageFetchStatus status = ImageFetchStatus.Loaded;
                    long weight;
                    if (!_cache.TryGet(key, out image, out weight))
                    {
                        var result = await _store.GetOriginalAsync(row, token);
                        image = result.Image;
                        status = result.Status;
                        weight = result.EstimatedDecodedBytes;
                    }''')
edit(path,'_cache.GetOrAdd(key, image);','_cache.GetOrAdd(key, image, weight);')
# Actual cache and envelope core tests, including explicit weights and an over-budget valid image.
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
a='        Console.WriteLine("CORE88_IMAGE_BOUNDS_PASS");'
assert s.count(a)==1
s=s.replace(a,'''        using (var jpeg = new MemoryStream(new byte[] { 255, 216, 255, 192, 0, 11, 8, 8, 0, 8, 0, 1, 1, 17, 0, 255, 217 }))
        using (var accepted = await ImagePayload.ReadAsync(jpeg, CancellationToken.None))
        {
            Assert(accepted != null && ImagePayload.EstimateDecodedBytes(accepted) == 16777216, "Actual 2048x2048 JPEG estimate");
        }
        using (var png = PngRasterEncoder.Encode(probePixels, 3, 2))
        using (var accepted = await ImagePayload.ReadAsync(png, CancellationToken.None))
        {
            Assert(accepted != null && ImagePayload.EstimateDecodedBytes(accepted) == 24, "Actual PNG estimate");
        }
        var actualCache = new ViewCache<int, object>(4, 12 * 1024 * 1024);
        actualCache.GetOrAdd(1, new object(), 8 * 1024 * 1024);
        actualCache.GetOrAdd(2, new object(), 6 * 1024 * 1024);
        Assert(actualCache.TryGet(2, out _, out long actualWeight), "Retained second image");
        Assert(!actualCache.TryGet(1, out _) && actualWeight == 6 * 1024 * 1024, "Actual weighted eviction");
        actualCache.GetOrAdd(3, new object(), 16777216);
        Assert(!actualCache.TryGet(3, out _) && actualCache.Count == 1 && actualCache.Weight == actualWeight, "Large valid image is not retained in a small cache");
        Console.WriteLine("CORE89_IMAGE_WEIGHT_PASS");
'''+a)
p.write_text(s)
# The candidate's build parameter, source inspector, host and runtime are all aligned.
path='MmsWebLab.Browser/wwwroot/index.html'
p=root/'projects'/path;p.write_text(p.read_text().replace('88r1-candidate','89-candidate'));changed.add(path)
p=root/'verification/build_candidate.sh';p.write_text(p.read_text().replace('CANDIDATE88R1_BUILD_PASS','CANDIDATE89_BUILD_PASS'))
# Repair the ambiguous duplicate combo/header locator. Stable known tab numbers follow 12 lazy headers.
p=integration/'browser.py';s=p.read_text()
old='''            names=frame.get_by_text(re.compile(r'^Report-[0-9]+$')).filter(visible=True)
            names.first.click();wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
            click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            names.last.click();wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
            names.first.click();wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)'''
new='''            first=frame.get_by_text('Report-'+str(18+cycle*2),exact=True).filter(visible=True).last
            second=frame.get_by_text('Report-'+str(19+cycle*2),exact=True).filter(visible=True).last
            first.click();wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
            click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            second.click();wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
            first.click();wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)'''
assert s.count(old)==1
s=s.replace(old,new)
a="        mark('actual same-origin runtime ready and CDU field')"
s=s.replace(a,a+'''
        def observation(method):
            return frame.locator('body').evaluate("""async name=>{const runtime=globalThis.getDotnetRuntime(0);const exports=await runtime.getAssemblyExports('MmsWebLab.Browser.dll');return exports.MmsWebLab.Browser.RuntimeDiagnostics[name]()}""",method)
        observation('BeginLifetimeObservation')
        def lifetime():
            raw=observation('LifetimeSnapshot')
            return {kind:{'created':int(created),'alive':int(alive)} for kind,created,alive in (part.split(':') for part in raw.split(';') if part)}
''')
a="            result=managed();result.update(counters());return result"
assert s.count(a)==1
s=s.replace(a,"            result=managed();result.update(counters());result['Lifetime']=lifetime();return result")
a="        (D/'multi-report-lifecycle.json').write_text(json.dumps(multi,indent=2))"
assert s.count(a)==1
s=s.replace(a,a+'''
        print('MULTI_REPORT_LIFETIME',json.dumps(multi),flush=True)
        final_lifetime=lifetime()
        (D/'lifetime-final.json').write_text(json.dumps(final_lifetime,indent=2))
        print('FINAL_LIFETIME',json.dumps(final_lifetime),flush=True)
        observation('EndLifetimeObservation')
''')
s=s.replace("files.count()==139","files.count()==140").replace("139 exact sources","140 exact sources").replace("INTEGRATED88_PASS","INTEGRATED89_PASS")
p.write_text(s)
# Real HTTP: requested 600px, actual 2048px JPEG fits transport limit but exceeds the 12 MiB cache budget.
p=integration/'http_fixture.py';s=p.read_text()
old="with Image.new('RGB',(size,size),color) as im, BytesIO() as buffer:"
assert s.count(old)==1
p.write_text(s.replace(old,"with Image.new('RGB',(2048,2048) if kind=='large-valid' else (size,size),color) as im, BytesIO() as buffer:"))
p=integration/'http_browser.py';s=p.read_text()
a="        fault(10,'ok');original.get_by_text('재조회',exact=True).click();until(lambda:matches(img,10,600),'recover after invalid or oversized');mark('404 missing, invalid body and oversized response stay distinct')"
assert s.count(a)==1
s=s.replace(a,a+'''
        # A valid large response is displayed, but a later revisit must fetch it again instead of retaining 16 MiB in a 12 MiB cache.
        fault(10,'large-valid');before=count(10);original.get_by_text('재조회',exact=True).click()
        until(lambda:count(10)>before and matches(img,10,2048),'valid 2048px image displayed')
        label.click();page.keyboard.press('ArrowLeft');until(lambda:matches(img,6,600),'adjacent cached ID6')
        before=count(10);label.click();page.keyboard.press('ArrowRight')
        until(lambda:count(10)>before and matches(img,10,2048),'large image re-fetched instead of cached')
        fault(10,'ok');original.get_by_text('재조회',exact=True).click()
        until(lambda:matches(img,10,600),'normal original restored')
        mark('actual decoded dimension estimate prevents oversized cache retention')
''')
s=s.replace('HTTP87_INTEGRATED_PASS','HTTP89_INTEGRATED_PASS')
p.write_text(s)
# Remap live source anchors. Existing architecture is preserved rather than reconstructed.
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z: data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        if ref['file']=='Demo.Web.Core/ViewCache.cs' and ref['anchor']=='private TView Add':
            ref['anchor']='private TView Add(TKey key, TView view, long weight)'
        lines=(root/'projects'/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        # Old static-bus anchor is a changed dependency, not an unchanged historical claim.
        if not matches and 'MessageBus.Current' in ref['anchor']:
            ref['anchor']=ref['anchor'].replace('MessageBus.Current','_bus')
            matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'88r1-candidate',b'89-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration88','/tmp/integration89').replace('/tmp/site88','/tmp/site89'))
for directory,out in [(root,Path('/tmp/mms89.zip')),(integration,Path('/tmp/integration89.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PROJECT_CHANGED',json.dumps(sorted(changed)),flush=True)
