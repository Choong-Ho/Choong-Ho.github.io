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
    'Demo.Web.Imaging/ThumbnailView.xaml.cs', 'MmsWebLab/LabTheme.xaml',
    'MmsWebLab/ReportSession.cs', 'MmsWebLab/ReportView.xaml',
    'MmsWebLab/OriginalImageWindow.xaml', 'MmsWebLab/OriginalImageWindow.xaml.cs'
]
evidence = {}
for name in paths:
    source = base / name
    target = root / ('shared' if name.startswith('Demo.Web.Core/') else 'overlay') / source.name
    assert source.is_file() and target.is_file(), (source, target)
    if source.suffix == '.xaml':
        ET.parse(source)
    shutil.copy2(source, target)
    evidence[name] = hashlib.sha256(target.read_bytes()).hexdigest()
(root / 'diagnostics').mkdir(exist_ok=True)
(root / 'diagnostics/source-overlay.json').write_text(json.dumps(evidence, indent=2))
print('PATCHED_REAL_BUILD_INPUTS', len(evidence))
