from pathlib import Path
import sys, zipfile, hashlib, json, re
root, integration = map(Path, sys.argv[1:3])
projects=root/'projects'
def change(rel,old,new):
    p=projects/rel
    s=p.read_text()
    assert s.count(old)==1,(rel,old[:100],s.count(old))
    p.write_text(s.replace(old,new))
# Sparse pages preserve ID identity and allocate only in accessed regions.
p=projects/'Demo.Web.Core/SparseWeakIndex.cs'
assert not p.exists()
p.write_text('''using System;

namespace IndependentDemo.Core
{
    // 전체 데이터 크기가 아니라 실제 접근한 페이지에만 약한 참조 슬롯을 할당한다.
    public sealed class SparseWeakIndex<T> where T : class
    {
        #region Fields
        private const int PageSize = 256;
        private readonly int _count;
        private readonly WeakReference<T>[][] _pages;
        #endregion

        #region Properties
        public int AllocatedSlots
        {
            get;
            private set;
        }
        #endregion

        #region Constructors
        public SparseWeakIndex(int count)
        {
            if (count < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(count));
            }
            _count = count;
            _pages = new WeakReference<T>[count / PageSize + (count % PageSize == 0 ? 0 : 1)][];
        }
        #endregion

        #region Methods
        public bool TryGet(int id, out T item)
        {
            item = null;
            if ((uint)id >= (uint)_count)
            {
                return false;
            }
            return _pages[id / PageSize]?[id % PageSize]?.TryGetTarget(out item) == true;
        }

        public void Set(int id, T item)
        {
            if ((uint)id >= (uint)_count)
            {
                throw new ArgumentOutOfRangeException(nameof(id));
            }
            if (item == null)
            {
                throw new ArgumentNullException(nameof(item));
            }

            int pageIndex = id / PageSize;
            var page = _pages[pageIndex];
            if (page == null)
            {
                page = new WeakReference<T>[Math.Min(PageSize, _count - pageIndex * PageSize)];
                _pages[pageIndex] = page;
                AllocatedSlots += page.Length;
            }
            int offset = id % PageSize;
            var reference = page[offset];
            if (reference == null)
            {
                page[offset] = new WeakReference<T>(item);
            }
            else
            {
                reference.SetTarget(item);
            }
        }

        public void VisitLive(Action<T> action)
        {
            foreach (var page in _pages)
            {
                if (page == null)
                {
                    continue;
                }
                foreach (var reference in page)
                {
                    if (reference?.TryGetTarget(out var item) == true)
                    {
                        action(item);
                    }
                }
            }
        }
        #endregion
    }
}
''')
change('Demo.Web.Core/Demo.Web.Core.csproj','    <Compile Include="ViewCache.cs" />','    <Compile Include="ViewCache.cs" />\n    <Compile Include="SparseWeakIndex.cs" />')
rel='Demo.Web.Imaging/MeasureDataProvider.cs'
change(rel,'        private HashSet<int> _excludedRealized;\n        private WeakReference<MeasureDataInfo>[] _realized;','        private SparseWeakIndex<MeasureDataInfo> _realized;')
change(rel,'            _realized = new WeakReference<MeasureDataInfo>[state.Count];','            _realized = new SparseWeakIndex<MeasureDataInfo>(state.Count);')
change(rel,'            return _realized != null && _realized[id]?.TryGetTarget(out item) == true;','            return _realized != null && _realized.TryGet(id, out item);')
change(rel,'''            if (item.IsDataExcluded)
            {
                (_excludedRealized ??= new HashSet<int>()).Add(row.Id);
            }

            var reference = _realized[row.Id];
            if (reference == null)
            {
                _realized[row.Id] = new WeakReference<MeasureDataInfo>(item);
            }
            else
            {
                reference.SetTarget(item);
            }''','''            _realized.Set(row.Id, item);''')
change(rel,'''        public void ApplySelection(SelectionDelta delta)
        {
            foreach (int id in delta.Removed)
            {
                if (TryGet(id, out var item))
                {
                    item.IsDataSelected = false;
                    if (delta.ExclusionsChanged && _state.IsExcluded(id))
                    {
                        item.IsDataExcluded = true;
                        (_excludedRealized ??= new HashSet<int>()).Add(id);
                    }
                }
            }

            if (delta.ExclusionsChanged && _state.ExclusionCount == 0 && _excludedRealized != null)
            {
                foreach (int id in _excludedRealized)
                {
                    if (TryGet(id, out var item))
                    {
                        item.IsDataExcluded = false;
                    }
                }

                _excludedRealized.Clear();
            }

            foreach (int id in delta.Added)
            {
                if (TryGet(id, out var item))
                {
                    item.IsDataSelected = true;
                }
            }
        }''','''        public void ApplySelection(SelectionDelta delta)
        {
            if (_realized == null)
            {
                return;
            }

            // 전체 선택/제외/복원은 실체화된 항목만 갱신하고 작은 변경은 ID로 바로 조회한다.
            if (delta.ExclusionsChanged || delta.Added.Count + delta.Removed.Count > _realized.AllocatedSlots)
            {
                _realized.VisitLive(SynchronizeItem);
                return;
            }

            foreach (int id in delta.Removed)
            {
                if (TryGet(id, out var item))
                {
                    item.IsDataSelected = false;
                }
            }
            foreach (int id in delta.Added)
            {
                if (TryGet(id, out var item))
                {
                    item.IsDataSelected = true;
                }
            }
        }

        private void SynchronizeItem(MeasureDataInfo item)
        {
            item.IsDataSelected = _state.IsSelected(item.Data.Id);
            item.IsDataExcluded = _state.IsExcluded(item.Data.Id);
        }''')
change(rel,'''            foreach (var reference in realized)
            {
                if (reference != null && reference.TryGetTarget(out var item))
                {
                    item.Detach();
                }
            }''','''            realized.VisitLive(item => item.Detach());''')
change(rel,'            _excludedRealized?.Clear();\n            _excludedRealized = null;\n','')
change(rel,'        public void RegisterGroup(ThumbnailViewModel group) => _groups.Add(group.JobID, group);','''        public int AllocatedSlots => _realized?.AllocatedSlots ?? 0;

        public void RegisterGroup(ThumbnailViewModel group) => _groups.Add(group.JobID, group);''')
# Replacing async void with observed Task and cancellation guard prevents post-close search.
rel='Demo.Web.Search/StandardDataFinderViewModel.cs'
change(rel,'                Search(value);','                _ = SearchAsync(value);')
change(rel,'        private async void Search(string keyword)\n        {','''        private async Task SearchAsync(string keyword)
        {
            if (IsDisposed)
            {
                return;
            }
''')
change(rel,'''            catch (OperationCanceledException)
            {
            // 새 검색 또는 화면 종료에 의해 정상적으로 취소된 경우이다.
            }''','''            catch (OperationCanceledException) when (current.IsCancellationRequested)
            {
                // 새 검색 또는 화면 종료에 의해 정상적으로 취소된 경우이다.
            }
            catch (Exception error)
            {
                Console.Error.WriteLine(error);
            }''')
# Original 66 mode and Shift drag contract. Freeze gesture mode once at pointer-down.
rel='Demo.Web.Visualization/MapView.xaml.cs'
change(rel,'        private bool _dragging;','''        private bool _dragging;
        private bool _dragPan;
        private bool _dragZoom;
        private bool _dragToggle;''')
change(rel,'                _dragging = false;\n                Viewport.ReleaseMouseCapture();','''                _dragging = false;
                DragBox.Visibility = Visibility.Collapsed;
                Viewport.ReleaseMouseCapture();''')
change(rel,'''            _start = _last = e.GetPosition(Viewport);
            if (!IsDie && !IsPanning && ZoomRegion.IsChecked != true && Model?.Options.Mode == "Image" && Keyboard.Modifiers == ModifierKeys.Control && OriginalImageCommand != null)''','''            _start = _last = e.GetPosition(Viewport);
            _dragZoom = ZoomRegion.IsChecked == true;
            _dragPan = !_dragZoom && (IsPanning || Keyboard.Modifiers.HasFlag(ModifierKeys.Shift));
            _dragToggle = Keyboard.Modifiers.HasFlag(ModifierKeys.Control);
            if (!IsDie && !_dragPan && !_dragZoom && Model?.Options.Mode == "Image" && Keyboard.Modifiers == ModifierKeys.Control && OriginalImageCommand != null)''')
change(rel,'            if (e.ClickCount == 2 && !IsDie && !IsPanning && ZoomRegion.IsChecked != true)','            if (e.ClickCount == 2 && !IsDie && !_dragPan && !_dragZoom)')
change(rel,'''            if (IsPanning)
            {
                Translation.X''','''            if (_dragPan)
            {
                Translation.X''')
change(rel,'''            if (IsPanning)
            {
                QueueLabels();''','''            if (_dragPan)
            {
                QueueLabels();''')
change(rel,'            if (ZoomRegion.IsChecked == true)\n            {','            if (_dragZoom)\n            {')
change(rel,'            bool toggle = Keyboard.Modifiers.HasFlag(ModifierKeys.Control);','            bool toggle = _dragToggle;')
# Trace retained components independent of the report root. No strong references; off by default.
rel='MmsWebLab/ReportSession.cs'
change(rel,'            ThumbnailModule.InitializeGroups(_state.JobRows, _items);','''            ThumbnailModule.InitializeGroups(_state.JobRows, _items);
            ReportLifetimeDiagnostics.Track("ImageStore", _store);
            ReportLifetimeDiagnostics.Track("ItemProvider", _items);
            ReportLifetimeDiagnostics.Track("MapCoordinator", _maps);
            ReportLifetimeDiagnostics.Track("DetailModule", _detailModule);
            ReportLifetimeDiagnostics.Track("ThumbnailModule", ThumbnailModule);
            ReportLifetimeDiagnostics.Track("ChartModule", _chartModule);
            foreach (var map in Maps)
            {
                ReportLifetimeDiagnostics.Track("Map", map);
            }''')
change(rel,'            _projectionDirty = false; // 초기 Job 배열은 전체 범위와 일치하므로 재투영하지 않는다.','''            _projectionDirty = false; // 초기 Job 배열은 전체 범위와 일치하므로 재투영하지 않는다.
            ReportLifetimeDiagnostics.TrackProvider(_items);''')
# Opt-in provider slot metrics report currently live providers, separate from lifetime counts.
rel='MmsWebLab/ReportLifetimeDiagnostics.cs'
change(rel,'        private static bool _enabled;','''        private static bool _enabled;
        private static readonly List<WeakReference<IndependentDemo.Imaging.MeasureDataProvider>> _providers =
            new List<WeakReference<IndependentDemo.Imaging.MeasureDataProvider>>();''')
change(rel,'            _observations.Clear();\n            _enabled = true;','            _observations.Clear();\n            _providers.Clear();\n            _enabled = true;')
change(rel,'            _enabled = false;\n            _observations.Clear();','            _enabled = false;\n            _observations.Clear();\n            _providers.Clear();')
change(rel,'        public static string Snapshot()','''        internal static void TrackProvider(IndependentDemo.Imaging.MeasureDataProvider provider)
        {
            if (_enabled)
            {
                _providers.Add(new WeakReference<IndependentDemo.Imaging.MeasureDataProvider>(provider));
            }
        }

        public static int AllocatedWrapperSlots()
        {
            int slots = 0;
            for (int i = _providers.Count - 1; i >= 0; i--)
            {
                if (_providers[i].TryGetTarget(out var provider))
                {
                    slots += provider.AllocatedSlots;
                }
                else
                {
                    _providers.RemoveAt(i);
                }
            }
            return slots;
        }

        public static string Snapshot()''')
change('MmsWebLab.Browser/RuntimeDiagnostics.cs','        [JSExport]\n        public static void EndLifetimeObservation()','''        [JSExport]
        public static int AllocatedWrapperSlots() => ReportLifetimeDiagnostics.AllocatedWrapperSlots();

        [JSExport]
        public static void EndLifetimeObservation()''')
# Pointer intent is authoritative until real keyboard focus navigation. One document router
# instead of separate listeners competing to claim the same key/focus event.
rel='MmsWebLab/BrowserWindowInput.cs'
p=projects/rel
s=p.read_text()
a=s.index('                        // 문서 전체에서')
b=s.index('                    })();',a)
s=s[:a]+'''                        // 문서 입력을 한 곳에서 중재한다. 실제 pointer 대상과 지연된 native focus를 구분한다.
                        let router = document.__mmsWindowRouter;
                        if (!router) {
                            const entries = new Map();
                            let pointerOwner = false;
                            let owner = null;
                            const find = target => {
                                const found = target?.closest?.('[data-mms-original-window]');
                                return entries.has(found) ? found : null;
                            };
                            const setOwner = (next, pointer) => {
                                owner = next;
                                pointerOwner = pointer && next !== null;
                                if (next) document.__mmsActiveOriginalWindow = next;
                                else delete document.__mmsActiveOriginalWindow;
                            };
                            const focus = target => {
                                if (owner === target && target?.isConnected && !target.contains(document.activeElement)) {
                                    target.focus({preventScroll:true});
                                }
                            };
                            const down = e => setOwner(find(e.target), true);
                            const click = e => {
                                const target = find(e.target);
                                if (target) {
                                    setOwner(target, true);
                                    queueMicrotask(() => focus(target));
                                }
                            };
                            const up = () => {
                                const target = owner;
                                if (target) queueMicrotask(() => focus(target));
                            };
                            const focusIn = e => {
                                const target = find(e.target);
                                // 다른 원본 창의 늦은 focus는 실제 클릭한 창을 바꾸지 않는다.
                                // 일반 UI로의 포커스 전환과 Tab 키는 기존 입력 소유권을 해제한다.
                                if (!target || !pointerOwner || target === owner) setOwner(target, pointerOwner);
                            };
                            const blur = () => setOwner(null, false);
                            const key = e => {
                                if (e.key === 'Tab') {
                                    pointerOwner = false;
                                    return;
                                }
                                if (!owner?.isConnected || e.isComposing || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
                                if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight' && e.key !== 'Escape') return;
                                const target = find(e.target);
                                if (target !== owner && e.target !== document.body && e.target !== document.documentElement) {
                                    if (!pointerOwner || !target) return;
                                    focus(owner);
                                }
                                const handler = entries.get(owner);
                                if (!handler) return;
                                e.preventDefault();
                                e.stopImmediatePropagation();
                                handler.withoutReturnValue(e.key);
                            };
                            document.addEventListener('pointerdown', down, true);
                            document.addEventListener('pointerup', up, true);
                            document.addEventListener('click', click, true);
                            document.addEventListener('focusin', focusIn, true);
                            document.addEventListener('keydown', key, true);
                            window.addEventListener('blur', blur);
                            router = document.__mmsWindowRouter = {
                                add(target, handler) {
                                    entries.set(target, handler);
                                    setOwner(target, true);
                                    focus(target);
                                },
                                remove(target) {
                                    entries.delete(target);
                                    if (owner === target) setOwner(null, false);
                                    if (entries.size) return;
                                    document.removeEventListener('pointerdown', down, true);
                                    document.removeEventListener('pointerup', up, true);
                                    document.removeEventListener('click', click, true);
                                    document.removeEventListener('focusin', focusIn, true);
                                    document.removeEventListener('keydown', key, true);
                                    window.removeEventListener('blur', blur);
                                    delete document.__mmsWindowRouter;
                                }
                            };
                        }
                        root.__mmsReleaseInput = () => {
                            router.remove(root);
                            root.removeAttribute('data-mms-original-window');
                            if (previousTabIndex === null) root.removeAttribute('tabindex');
                            else root.setAttribute('tabindex', previousTabIndex);
                            delete root.__mmsReleaseInput;
                        };
                        router.add(root, callback);
'''+s[b:]
p.write_text(s)
# Preserve the existing source code explorer contract and update its real anchors.
p=projects/'MmsWebLab.Browser/wwwroot/index.html'
p.write_text(p.read_text().replace('90-candidate','91-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(p.read_text().replace('CANDIDATE90_BUILD_PASS','CANDIDATE91_BUILD_PASS'))
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
needle='        var workspace = new TabWorkspace<ProbeSession>(() => { });'
assert s.count(needle)==1
s=s.replace(needle,'''        var sparse = new SparseWeakIndex<object>(100000);
        var keep = new Dictionary<int, object>();
        foreach (int id in new[] { 0, 1, 255, 256, 50000, 99999 })
        {
            var value = new object();
            keep.Add(id, value);
            sparse.Set(id, value);
        }
        Assert(sparse.AllocatedSlots == 928, "Only four touched pages including partial last page");
        foreach (var pair in keep)
        {
            Assert(sparse.TryGet(pair.Key, out var value) && ReferenceEquals(pair.Value, value), "Sparse identity preserved");
        }
        Assert(!sparse.TryGet(777, out _) && !sparse.TryGet(-1, out _) && !sparse.TryGet(100000, out _), "Unvisited and invalid IDs");
        var visited = new HashSet<object>();
        sparse.VisitLive(value => visited.Add(value));
        Assert(visited.SetEquals(keep.Values), "Visit only live registered wrappers");
        var replacement = new object();
        sparse.Set(1, replacement);
        Assert(sparse.TryGet(1, out var replaced) && ReferenceEquals(replaced, replacement), "Replace weak slot without allocation");
        GC.KeepAlive(keep);
        Console.WriteLine("CORE91_SPARSE_INDEX_PASS");
'''+needle)
p.write_text(s)
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(projects/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        if ref['file']=='Demo.Web.Imaging/MeasureDataProvider.cs' and 'WeakReference<MeasureDataInfo>' in ref['anchor']:
            ref['anchor']='private SparseWeakIndex<MeasureDataInfo> _realized;'
        if ref['file']=='MmsWebLab/BrowserWindowInput.cs' and 'const isActive' in ref['anchor']:
            ref['anchor']='let router = document.__mmsWindowRouter;'
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'90-candidate',b'91-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
p=integration/'browser.py';s=p.read_text()
needle='        page.locator(\\'[data-inspect="file-201"]\\').click()'
# use original test's actual locator text without artificial forced visibility
needle="        page.locator('[data-inspect=\"file-201\"]').click()"
assert s.count(needle)==1
s=s.replace(needle,"        page.locator('[data-inspect=\"file-201\"]').locator('xpath=ancestor::details[1]/summary').click()\n"+needle)
s=s.replace('files.count()==140','files.count()==141').replace('140 exact sources','141 exact sources')
s=s.replace("        mark('actual 100k select and clear')","""        mark('actual 100k select and clear')
        slots=observation('AllocatedWrapperSlots')
        print('WRAPPER_SLOTS',slots,flush=True)
        (D/'wrapper-slots.json').write_text(json.dumps({'allocatedSlots':slots}))
        assert 0<slots<100000,slots
        mark('100k report actual sparse wrapper storage below full-row allocation')""")
s=s.replace('INTEGRATED90_PASS','INTEGRATED91_PASS')
p.write_text(s)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration90','/tmp/integration91').replace('/tmp/site90','/tmp/site91').replace('/tmp/mms90.zip','/tmp/mms91.zip').replace('HTTP90_INTEGRATED_PASS','HTTP91_INTEGRATED_PASS'))
for directory,out in [(root,Path('/tmp/mms91.zip')),(integration,Path('/tmp/integration91.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH91_PASS',flush=True)
