from pathlib import Path
import sys, zipfile, json, hashlib
base,root,site,overlay=map(Path,sys.argv[1:5])
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None
    z.extractall(root)
    files=[n for n in z.namelist() if not n.endswith('/')]
original={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in files}
def edit(name,old,new):
    f=root/name
    t=f.read_text()
    assert t.count(old)==1,(name,old,t.count(old))
    f.write_text(t.replace(old,new))
core='projects/Demo.Web.Core/'
visual='projects/Demo.Web.Visualization/'
edit(core+'SelectionDelta.cs','        public bool FilterChanged\n', '''        // Explicit whole-Report clear, never a scoped replacement or partial toggle.
        // Removed retains its exact independently owned ID collection.
        public bool ClearedAllSelection { get; internal set; }

        public bool FilterChanged
''')
edit(core+'AnalysisState.cs','        private void ClearSelection(SelectionDelta delta)\n        {\n','''        private void ClearSelection(SelectionDelta delta)
        {
            delta.ClearedAllSelection = _selected.Count != 0;
''')
edit(visual+'WaferMapViewModel.cs','''            bool render = _active;
            if (render && (_selectionRaster == null || _selectionSurface?.HasPixels != true))''','''            // Large explicit Report clears can discard derived counts in one operation.
            // Small changes keep the incremental raster path; 1024 is a cost heuristic.
            if (delta.ClearedAllSelection && delta.Added.Count == 0 && delta.Removed.Count >= 1024)
            {
                if (_sampleSelectionCounts.Count != 0)
                    RebuildSelectionIndex(null);
                return;
            }

            bool render = _active;
            if (render && (_selectionRaster == null || _selectionSurface?.HasPixels != true))''')
edit(visual+'DistributionPlot.cs','''            bool render = _active;
            bool rebuild = delta.Added.Count + delta.Removed.Count >= ChartSelectionRaster.DenseThreshold;''','''            // The state owns selection. Reset every derived representation together,
            // including hidden groups and the current spatial projection.
            if (delta.ClearedAllSelection && delta.Added.Count == 0 &&
                delta.Removed.Count >= ChartSelectionRaster.DenseThreshold)
            {
                if (Array.Exists(_groupSelectedCounts, count => count != 0))
                    RenderSelection(null);
                return;
            }

            bool render = _active;
            bool rebuild = delta.Added.Count + delta.Removed.Count >= ChartSelectionRaster.DenseThreshold;''')
test='verification/CoreTests/Program.cs'
edit(test,'''        Console.WriteLine("CORE94_DELTA_SNAPSHOT_PASS");''','''        Console.WriteLine("CORE94_DELTA_SNAPSHOT_PASS");
        // Full clear is an explicit optimization hint, not a replacement for the ID delta.
        var fullClearState = new AnalysisState(100000, 18);
        SelectionDelta lastClear = null;
        fullClearState.Changed += d => lastClear = d;
        fullClearState.SelectAll(true);
        Assert(!lastClear.ClearedAllSelection, "Select all must not signal clear");
        fullClearState.Filter(0, null);
        Assert(!lastClear.ClearedAllSelection, "Filter must not signal clear");
        fullClearState.Select(Array.Empty<int>(), false);
        Assert(!lastClear.ClearedAllSelection && fullClearState.SelectionCount > 0,
            "Scoped clear must not invalidate other selected IDs");
        var remaining = fullClearState.SelectedIds.ToArray();
        fullClearState.Clear();
        var explicitClear = lastClear;
        Assert(explicitClear.ClearedAllSelection && explicitClear.Added.Count == 0 &&
            explicitClear.Removed.ToHashSet().SetEquals(remaining) &&
            fullClearState.SelectionCount == 0, "Explicit clear preserves exact removed IDs across filters");
        fullClearState.Clear();
        Assert(!lastClear.ClearedAllSelection && !lastClear.HasSelectionChanges, "Empty clear is not a reset");
        fullClearState.SelectAll(true);
        fullClearState.ExcludeSelected();
        Assert(lastClear.ClearedAllSelection && lastClear.ExclusionsChanged &&
            lastClear.Removed.Count == 100000 && fullClearState.SelectionCount == 0 &&
            fullClearState.ExclusionCount == 100000, "Exclusion preserves both delta contracts");
        fullClearState.Restore();
        Assert(!lastClear.ClearedAllSelection && lastClear.ExclusionsChanged &&
            explicitClear.Removed.ToHashSet().SetEquals(remaining), "Published removed IDs remain independent");
        Console.WriteLine("CORE123_R18_FULL_CLEAR_CONTRACT_PASS");''')
changed=sorted(n for n in files if original[n]!=hashlib.sha256((root/n).read_bytes()).hexdigest())
assert changed==sorted([core+'SelectionDelta.cs',core+'AnalysisState.cs',visual+'WaferMapViewModel.cs',visual+'DistributionPlot.cs',test]),changed
# Inherit the verified portfolio overlay and update its actual source anchor positions.
assets=site/'mms/assets'
a=json.loads((assets/'architecture.json').read_text())
reviews=json.loads((assets/'code-reviews.json').read_text())
for k,v in a.items():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(root/'projects'/ref['file']).read_text().splitlines()
        hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l]
        assert hits,ref
        ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
for name,desc in [
    ('Demo.Web.Visualization/DistributionPlot.cs',' 대량의 명시적 전체 해제는 원시 ID별 역색인 대신 기존 투영 초기화 경로를 사용하며, 히스토그램·그룹·공간·집중의 파생 선택을 함께 초기화한다.'),
    ('Demo.Web.Visualization/WaferMapViewModel.cs',' 대량의 명시적 전체 해제에서는 샘플 및 영역 참조 개수를 초기화하고 기존 선택 래스터 게시 경로를 재사용한다.')]:
    if name in reviews:
        reviews[name]['description']+=desc
        a[reviews[name]['inspect']]['desc']=reviews[name]['description']
with zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in files:out.writestr(n,(root/n).read_bytes())
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2))
    z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print(json.dumps({'changed':changed,'source_files':len(files)},ensure_ascii=False))
