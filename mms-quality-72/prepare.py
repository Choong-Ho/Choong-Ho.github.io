from pathlib import Path
import sys, shutil, hashlib, json, xml.etree.ElementTree as ET
repo, root = map(Path, sys.argv[1:])
base = repo / 'mms/assets/code/web71'
paths = [
    'Demo.Web.Core/TabEntry.cs', 'Demo.Web.Core/TabWorkspace.cs',
    'Demo.Web.Controls/CachedTabControl.cs',
    'MmsWebLab/AnalysisWorkspaceViewModel.cs', 'MmsWebLab/LotVariablePreviewModel.cs',
    'MmsWebLab/PreviewWorkspaceView.xaml', 'MmsWebLab/PreviewWorkspaceView.xaml.cs',
    'Demo.Web.Imaging/ThumbnailListBox.cs', 'Demo.Web.Imaging/ThumbnailView.xaml',
    'Demo.Web.Imaging/ThumbnailImageStore.cs', 'Demo.Web.Search/StandardDataFinderView.xaml',
    'Demo.Web.Imaging/ThumbnailView.xaml.cs', 'MmsWebLab/LabTheme.xaml',
    'MmsWebLab/ReportSession.cs', 'MmsWebLab/ReportView.xaml',
    'MmsWebLab/OriginalImageWindow.xaml', 'MmsWebLab/OriginalImageWindow.xaml.cs',
    'Demo.Web.Controls/VirtualizingWrapPanel.cs'
]
evidence = {}
for name in paths:
    source = base / name
    target = root / ('shared' if name.startswith('Demo.Web.Core/') else 'overlay') / source.name
    assert source.is_file(), source
    if name != 'Demo.Web.Controls/VirtualizingWrapPanel.cs':
        assert target.is_file(), target
    if source.suffix == '.xaml':
        ET.parse(source)
    shutil.copy2(source, target)
    evidence[name] = hashlib.sha256(target.read_bytes()).hexdigest()
# Register the actual panel in the Controls project generated from r6.
split = root / 'split_projects.py'
original = split.read_text(encoding='utf-8')
old = "'Controls':'CachedTabControl CachedTabItem ImageListBox PathRepeatButton'.split()"
new = "'Controls':'CachedTabControl CachedTabItem ImageListBox PathRepeatButton VirtualizingWrapPanel'.split()"
assert original.count(old) == 1
split.write_text(original.replace(old, new), encoding='utf-8')
(root / 'diagnostics').mkdir(exist_ok=True)
(root / 'diagnostics/source-overlay.json').write_text(json.dumps(evidence, indent=2))
print('PATCHED_REAL_BUILD_INPUTS', len(evidence))
