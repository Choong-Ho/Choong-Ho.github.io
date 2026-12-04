from pathlib import Path
import sys, shutil, re, hashlib, json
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
main = site / 'index.html'
s = main.read_text(encoding='utf-8')
s, n = re.subn(r'<a class="resource-action" data-analytics-id="(mms-client-portfolio|design-mms-client-portfolio)"', r'<a class="design-jump resource-action" data-analytics-id="\1"', s)
assert n == 2, n
main.write_text(s, encoding='utf-8')
(site / '.nojekyll').touch()
assert not list(target.rglob('MMS_WPF_Technical_Lab_62.zip'))
manifest = {p.relative_to(site).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in site.rglob('*') if p.is_file()}
(root / 'diagnostics/candidate-manifest.json').write_text(json.dumps(manifest, indent=2))
print('STAGED_COMPLETE_CANDIDATE', len(manifest))
