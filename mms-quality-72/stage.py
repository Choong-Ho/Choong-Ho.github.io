from pathlib import Path
import sys, shutil, hashlib, json, zipfile, gzip, brotli, subprocess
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
# The generated OpenSilver host has timestamp query strings; preserve the verified
# source bootstrap and regenerate matching compressed variants.
bootstrap = target / 'wasm/index.html'
bootstrap.write_bytes((repo / 'mms/wasm/index.html').read_bytes())
assert b'new Date()' not in bootstrap.read_bytes()
bootstrap.with_suffix('.html.gz').write_bytes(gzip.compress(bootstrap.read_bytes(), mtime=0))
bootstrap.with_suffix('.html.br').write_bytes(brotli.compress(bootstrap.read_bytes()))
# Source inspector must match the build, not a stale public mirror.
compiled_source = built / 'assets/code/web71'
assert compiled_source.is_dir()
shutil.rmtree(target / 'assets/code/web71')
shutil.copytree(compiled_source, target / 'assets/code/web71')
shutil.copy2(built / 'assets/web-sources.json', target / 'assets/web-sources.json')
# Keep the actual generated source archive consistent with the inspector and the executed build.
archive_name = 'MMS_CSharp_XAML_WebLab_71.zip'
archive = target / 'downloads' / 'MMS_CSharp_XAML_WebLab.zip'
shutil.copy2(built / 'downloads' / archive_name, archive)
(target / 'downloads' / archive_name).unlink(missing_ok=True)
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for file in (target / 'assets/code/web71').rglob('*'):
        if file.is_file():
            assert z.read('projects/' + file.relative_to(target / 'assets/code/web71').as_posix()) == file.read_bytes(), file
assert (target / 'assets/code/web71/Demo.Web.Controls/VirtualizingWrapPanel.cs').is_file()
# Check every changed C#/XAML file against the actual build source, not merely
# against the generated download archive.
changes = subprocess.check_output(['git','diff','--name-only','74f4dd51b35e6b9f1039c3efba1215acacf7741e','HEAD','--','mms/assets/code/web71/'], cwd=repo, text=True).splitlines()
for name in changes:
    source = repo / name
    if source.suffix in ('.cs','.xaml') and source.is_file():
        rel = source.relative_to(repo / 'mms/assets/code/web71').as_posix()
        preformat = json.loads((root / 'diagnostics/source-overlay.json').read_text())
        assert preformat[rel] == hashlib.sha256(source.read_bytes()).hexdigest(), f'Changed source omitted from overlay: {name}'
        # build.py uses Roslyn CodeQuality to normalize braces and whitespace.
        # Its post-format input must exactly match the compiled project mirror.
        formatted = root / ('shared' if rel.startswith('Demo.Web.Core/') else 'overlay') / source.name
        assert formatted.read_bytes() == (site / name).read_bytes(), f'Compiled input/mirror differs: {name}'
assert b'private int _delay;' in (target / 'assets/code/web71/Demo.Web.Imaging/ThumbnailImageStore.cs').read_bytes()
print('ALL_CHANGED_CSHARP_XAML_VERIFIED', len(changes))
(site / '.nojekyll').touch()
assert not list(target.rglob('MMS_WPF_Technical_Lab_62.zip'))
manifest = {p.relative_to(site).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in site.rglob('*') if p.is_file()}
(root / 'diagnostics/candidate-manifest.json').write_text(json.dumps(manifest, indent=2))
print('STAGED_COMPLETE_CANDIDATE', len(manifest))
