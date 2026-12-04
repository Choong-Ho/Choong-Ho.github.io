from pathlib import Path
import sys, shutil, hashlib, json, zipfile
repo, root = map(Path, sys.argv[1:])
site = root / 'quality_site'
built = root / 'staged_site/mms'
assert (built / 'wasm/index.html').is_file()
site.mkdir()
shutil.copy2(repo / 'index.html', site / 'index.html')
shutil.copytree(repo / 'mms', site / 'mms')
target = site / 'mms'
shutil.rmtree(target / 'wasm')
shutil.copytree(built / 'wasm', target / 'wasm')
# Source inspector must match the build, not a stale public mirror.
compiled_source = built / 'assets/code/web71'
assert compiled_source.is_dir()
shutil.rmtree(target / 'assets/code/web71')
shutil.copytree(compiled_source, target / 'assets/code/web71')
shutil.copy2(built / 'assets/web-sources.json', target / 'assets/web-sources.json')
# Keep the actual generated source archive consistent with the inspector and the executed build.
archive_name = 'MMS_CSharp_XAML_WebLab_71.zip'
archive = target / 'downloads' / archive_name
shutil.copy2(built / 'downloads' / archive_name, archive)
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for file in (target / 'assets/code/web71').rglob('*'):
        if file.is_file():
            assert z.read('projects/' + file.relative_to(target / 'assets/code/web71').as_posix()) == file.read_bytes(), file
assert (target / 'assets/code/web71/Demo.Web.Controls/VirtualizingWrapPanel.cs').is_file()
(site / '.nojekyll').touch()
assert not list(target.rglob('MMS_WPF_Technical_Lab_62.zip'))
manifest = {p.relative_to(site).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in site.rglob('*') if p.is_file()}
(root / 'diagnostics/candidate-manifest.json').write_text(json.dumps(manifest, indent=2))
print('STAGED_COMPLETE_CANDIDATE', len(manifest))
