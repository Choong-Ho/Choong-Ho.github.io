from pathlib import Path
import sys,zipfile,json,hashlib
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def replace(s,old,new):
    assert s.count(old)==1,(old[:120],s.count(old))
    return s.replace(old,new)
def edit(rel,old,new):
    p=projects/rel
    p.write_text(replace(p.read_text(),old,new))
# Use the actual XAML title and native accessibility metadata. An extra
# OpenSilver DOM bridge is not a business feature and cannot be relied on in
# Loaded/Unloaded during virtualized element removal.
rel='Demo.Web.Imaging/ThumbnailCell.xaml.cs'
edit(rel,'''            _loaded = false;
            Release();
            ClearBrowserIdentity();''','''            _loaded = false;
            Release();''')
edit(rel,'''                if (_loaded)
                {
                    ClearBrowserIdentity();
                }
                return;''','''                return;''')
edit(rel,'''            _attached = Item;
            UpdateBrowserIdentity();
            _attached.Realize();''','''            _attached = Item;
            _attached.Realize();''')
p=projects/rel;s=p.read_text()
a=s.index('        // 브라우저 접근성 및 자동화에서는')
b=s.index('        private void Reload()',a)
p.write_text(s[:a]+s[b:])
edit('Demo.Web.Imaging/ThumbnailCell.xaml','''    Height="156"
    x:Name="CellRoot">''','''    Height="156"
    AutomationProperties.Name="{Binding Item.ImageName, ElementName=CellRoot, Mode=OneWay}"
    x:Name="CellRoot">''')
edit('Demo.Web.Imaging/ThumbnailCell.xaml','''                Stretch="Uniform">''','''                Stretch="Uniform"
                AutomationProperties.Name="{Binding ImageName, Mode=OneWay}">''')
# Compact selection changes independently of the current mutable selection state.
# Small changes keep O(changes) enumeration; large changes store unique IDs in
# a bounded bitmap. Published deltas are never recycled or mutated by later changes.
p=projects/'Demo.Web.Core/SelectionDelta.cs'
s=p.read_text()
s=replace(s,'''        private List<int> _added;
        private List<int> _removed;''','''        private readonly int _capacity;
        private IdChanges _added;
        private IdChanges _removed;''')
s=replace(s,'''        public IReadOnlyList<int> Added => (IReadOnlyList<int>)_added ?? Array.Empty<int>();

        public IReadOnlyList<int> Removed => (IReadOnlyList<int>)_removed ?? Array.Empty<int>();''','''        public IReadOnlyCollection<int> Added => (IReadOnlyCollection<int>)_added ?? Array.Empty<int>();

        public IReadOnlyCollection<int> Removed => (IReadOnlyCollection<int>)_removed ?? Array.Empty<int>();

        public int StorageBytes => (_added?.StorageBytes ?? 0) + (_removed?.StorageBytes ?? 0);''')
s=replace(s,'''        #region Methods
        internal void Add(int id) => (_added ??= new List<int>()).Add(id);

        internal void Remove(int id) => (_removed ??= new List<int>()).Add(id);
        #endregion''','''        #region Constructors
        public SelectionDelta() : this(0)
        {
        }

        internal SelectionDelta(int capacity)
        {
            _capacity = capacity;
        }
        #endregion

        #region Methods
        internal void Add(int id) => (_added ??= new IdChanges(_capacity)).Add(id);

        internal void Remove(int id) => (_removed ??= new IdChanges(_capacity)).Add(id);
        #endregion

        // 변경분의 순서는 업무 계약이 아니다. 각 ID는 한 변경 트랜잭션에서 한 번만 기록된다.
        private sealed class IdChanges : IReadOnlyCollection<int>
        {
            private readonly int _capacity;
            private List<int> _small = new List<int>();
            private MeasurementIdSet _dense;

            public int Count => _dense?.Count ?? _small.Count;

            internal int StorageBytes => _dense?.StorageBytes ?? _small.Capacity * sizeof(int);

            internal IdChanges(int capacity)
            {
                _capacity = capacity;
            }

            internal void Add(int id)
            {
                if (_dense != null)
                {
                    _dense.Add(id);
                    return;
                }

                // 실제 배열 공간의 손익분기점에서 전환한다. 작은 입력의 전체 비트맵 할당은 피한다.
                if (_capacity > 0 && _small.Count >= Math.Max(64, (_capacity + 31) / 32))
                {
                    _dense = new MeasurementIdSet(_capacity);
                    foreach (int previous in _small)
                    {
                        _dense.Add(previous);
                    }
                    _small = null;
                    _dense.Add(id);
                    return;
                }

                _small.Add(id);
            }

            public IEnumerator<int> GetEnumerator()
            {
                if (_dense != null)
                {
                    return _dense.GetEnumerator();
                }
                return _small.GetEnumerator();
            }

            System.Collections.IEnumerator System.Collections.IEnumerable.GetEnumerator() => GetEnumerator();
        }''')
p.write_text(s)
rel='Demo.Web.Core/MeasurementIdSet.cs'
edit(rel,'''        public IEnumerator<int> GetEnumerator()''','''        internal MeasurementIdSet Snapshot()
        {
            var snapshot = new MeasurementIdSet(_capacity);
            if (_words != null)
            {
                snapshot._words = (ulong[])_words.Clone();
                snapshot.Count = Count;
            }
            return snapshot;
        }

        public IEnumerator<int> GetEnumerator()''')
rel='Demo.Web.Core/AnalysisState.cs'
p=projects/rel;s=p.read_text()
s=replace(s,'        private bool[] _exclusionSnapshot;','        private MeasurementIdSet _exclusionSnapshot;')
s=replace(s,'''                bool[] excluded = null;
                if (_excluded.Count != 0)
                {
                    excluded = new bool[Count];
                    foreach (int id in _excluded)
                    {
                        excluded[id] = true;
                    }
                }

                _exclusionSnapshot = excluded;''','''                // 이전 분석 요청이 참조하는 제외 상태는 이후 복원/제외와 독립적이다.
                _exclusionSnapshot = _excluded.Count == 0 ? null : _excluded.Snapshot();''')
assert s.count('new SelectionDelta()')==4
assert s.count('new SelectionDelta {')==3
s=s.replace('new SelectionDelta()','new SelectionDelta(Count)').replace('new SelectionDelta {','new SelectionDelta(Count) {')
s=replace(s,'''                var incoming = new HashSet<int>();
                foreach (int id in ids)
                {
                    if (CanSelect(id, scope))
                    {
                        incoming.Add(id);
                    }
                }''','''                // 작은 불규칙 입력은 HashSet, 큰 입력은 카탈로그의 고정 ID 범위로 중복을 제거한다.
                var dense = ids.Count >= Math.Max(64, Count / 128) ? new MeasurementIdSet(Count) : null;
                var sparse = dense == null ? new HashSet<int>() : null;
                foreach (int id in ids)
                {
                    if (CanSelect(id, scope))
                    {
                        if (dense != null)
                        {
                            dense.Add(id);
                        }
                        else
                        {
                            sparse.Add(id);
                        }
                    }
                }
                IReadOnlySet<int> incoming = dense != null ? dense : sparse;''')
p.write_text(s)
rel='Demo.Web.Core/AnalysisScopeSnapshot.cs'
edit(rel,'        private readonly bool[] _excluded;','        private readonly MeasurementIdSet _excluded;')
edit(rel,'internal AnalysisScopeSnapshot(MeasurementCatalog catalog, bool[] excluded,','internal AnalysisScopeSnapshot(MeasurementCatalog catalog, MeasurementIdSet excluded,')
edit(rel,'        public IEnumerable<Measurement> ChartRows => Enumerate(Lot, Die);','        public IEnumerable<Measurement> ChartRows => Enumerate(Lot, Die);\n\n        public int ExclusionStorageBytes => _excluded?.StorageBytes ?? 0;')
edit(rel,'if (_excluded == null || !_excluded[row.Id])','if (_excluded == null || !_excluded.Contains(row.Id))')
# Complete code-role formatting for compact set, coordinate and tab lifecycle (no fake no-op regions).
rel='Demo.Web.Core/MapCamera.cs'
edit(rel,'        public static double ClampOffset','        #region Methods\n        public static double ClampOffset')
edit(rel,'        public static double ClampPoint(double size, double value) => Math.Max(0, Math.Min(size, value));','        public static double ClampPoint(double size, double value) => Math.Max(0, Math.Min(size, value));\n        #endregion')
rel='MmsWebLab/OriginalImageWindow.xaml.cs'
edit(rel,'        public OriginalImageWindow()','        #region Constructors\n        public OriginalImageWindow()')
edit(rel,'''            ReportLifetimeDiagnostics.Track("OriginalWindow", this);
        }

        #region Methods''','''            ReportLifetimeDiagnostics.Track("OriginalWindow", this);
        }
        #endregion

        #region Methods''')
rel='Demo.Web.Core/TabLifetime.cs'
edit(rel,'            _verifyAccess = verifyAccess;','            _verifyAccess = verifyAccess ?? throw new ArgumentNullException(nameof(verifyAccess));')
for sig in ['public Task Run(Func<CancellationToken, Task> operation)','public Task<TResult> Run<TResult>(Func<CancellationToken, Task<TResult>> operation)']:
    edit(rel,'        '+sig+'\n        {\n            _verifyAccess();','        '+sig+'\n        {\n            ArgumentNullException.ThrowIfNull(operation);\n            _verifyAccess();')
# Existing cross-reference oracle + direct retained-delta and immutable exclusion tests.
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
needle='        Console.WriteLine("CORE93_BITMAP_PASS");'
s=replace(s,needle,needle+'''
        var compact = new AnalysisState(100000, 94);
        SelectionDelta change = null;
        compact.Changed += d => change = d;
        compact.SelectAll(true);
        var allDelta = change;
        Assert(allDelta.Added.Count == 100000 && allDelta.Removed.Count == 0 &&
            allDelta.StorageBytes == 12504 && allDelta.Added.SequenceEqual(Enumerable.Range(0,100000)), "Compact full selection delta");
        compact.Clear();
        Assert(change.Removed.Count == 100000 && change.StorageBytes == 12504 && allDelta.Added.Count == 100000,
            "Independent published full removal and selection delta");
        compact.Select(new[]{1},false);
        Assert(change.Added.Count == 1 && change.StorageBytes <= 16, "Small delta stays sparse");
        compact.Select(Enumerable.Range(0,100000).Concat(new[]{1,1,-1,100000}).ToArray(),false,_=>true);
        Assert(compact.SelectionCount == 100000 && change.Added.Count == 99999 &&
            change.Added.Distinct().Count() == 99999 && change.StorageBytes == 12504, "Large incoming selection deduplication");
        compact.ExcludeSelected();
        var excludedScope = compact.CaptureScope();
        Assert(excludedScope.ExclusionStorageBytes == 12504 && !excludedScope.ChartRows.Any(), "Compact exclusion snapshot");
        compact.Restore();
        Assert(!excludedScope.ChartRows.Any() && compact.CaptureScope().ChartRows.Count() == 100000 &&
            compact.CaptureScope().ExclusionStorageBytes == 0, "Immutable exclusion snapshot retained by prior request");
        Console.WriteLine("CORE94_DELTA_SNAPSHOT_PASS");
''')
p.write_text(s)
p=projects/'MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('93-candidate','94r1-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE93_BUILD_PASS','CANDIDATE94_BUILD_PASS'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(projects/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        # Update only references to intentionally changed implementation.
        ref['anchor']=ref['anchor'].replace('private bool[] _exclusionSnapshot','private MeasurementIdSet _exclusionSnapshot').replace('private readonly bool[] _excluded','private readonly MeasurementIdSet _excluded').replace('new SelectionDelta()','new SelectionDelta(Count)').replace('var incoming = new HashSet<int>();','var dense = ids.Count >= Math.Max(64, Count / 128)')
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
for key,file,anchor in [('web78-data','Demo.Web.Core/SelectionDelta.cs','private sealed class IdChanges'),('web78-data','Demo.Web.Core/MeasurementIdSet.cs','internal MeasurementIdSet Snapshot()')]:
    lines=(projects/file).read_text().splitlines()
    a[key]['refs'].append({'file':file,'line':next(i+1 for i,line in enumerate(lines) if anchor in line),'anchor':anchor})
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'93-candidate',b'94r1-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
# Preserve the verified 93r1 split: complete prior contract and independent physical gesture.
p=integration/'browser.py';s=p.read_text()
a=s.index("        maproot=frame.get_by_text('LOT A / Wafer'")
b=s.index("\n",s.index("        mark('actual off-center region zoom",a))+1
gesture=s[:b]+"\n        assert not errors,errors\n"+s[s.rindex("    finally:"):]
gesture=replace(gesture,"frame.get_by_text('LOT A / Wafer',exact=True).filter(visible=True).first.locator('xpath=../../..')","frame.locator('span.opensilver-inline').filter(has_text=re.compile(r'^LOT A / Wafer$')).filter(visible=True).first.locator('xpath=../..')")
gesture=replace(gesture,"maproot.locator('div[style*=\"clip-path:\"]').filter(visible=True).first","maproot.locator('img').filter(visible=True).first.locator('xpath=../../..')")
gesture=replace(gesture,"            maproot.get_by_text(current,exact=True).click()","            target=maproot.locator('span.opensilver-inline').filter(has_text=re.compile('^'+re.escape(current)+'$')).filter(visible=True).first\n            target.scroll_into_view_if_needed();box=target.bounding_box();assert box\n            page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)")
gesture=replace(gesture,"click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)\n        mark('actual off-center","mark('actual off-center")
(integration/'gesture.py').write_text(gesture.replace('/tmp/integration93/evidence','/tmp/integration94/gesture-evidence'))
p.write_text((s[:a]+s[b:]).replace('INTEGRATED93_PASS','INTEGRATED94_PASS'))
# Real visible card identity: the same name is also present in the details
# table, so require its actual thumbnail border containing the Original button.
for name in ['browser.py','http_browser.py']:
    p=integration/name
    s=p.read_text()
    old='frame.locator(\'[data-measurement-id="2"]\').filter(visible=True).first'
    new="""frame.locator('span.opensilver-inline').filter(has_text=re.compile(r'^M-2$')).filter(visible=True).locator('xpath=../..').filter(has=frame.get_by_text('원본',exact=True)).first"""
    assert s.count(old)==1,(name,s.count(old))
    p.write_text(s.replace(old,new))
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration93','/tmp/integration94').replace('/tmp/site93','/tmp/site94').replace('/tmp/mms93.zip','/tmp/mms94.zip').replace('HTTP93_INTEGRATED_PASS','HTTP94_INTEGRATED_PASS'))
for directory,out in [(root,Path('/tmp/mms94.zip')),(integration,Path('/tmp/integration94.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH94_PASS',flush=True)
