from pathlib import Path
import json,zipfile,hashlib
root=Path('/tmp/site110')
with zipfile.ZipFile('/tmp/mms110.zip') as z:
 expected=sorted(n.removeprefix('projects/') for n in z.namelist() if n.startswith('projects/') and (Path(n).suffix in ('.cs','.xaml','.csproj') or n=='projects/MmsWebLab.Browser/wwwroot/index.html'))
 actual=json.loads((root/'mms/assets/web-sources.json').read_text())
 assert actual==sorted(expected,key=Path) and len(expected)==153, (len(actual),len(expected),set(actual)^set(expected))
 for p in expected:
  assert (root/'mms/assets/code/web71'/p).read_bytes()==z.read('projects/'+p),p
assert (root/'mms/downloads/MMS_CSharp_XAML_WebLab.zip').read_bytes()==Path('/tmp/mms110.zip').read_bytes()
for name,count in [('browser.py',2),('gesture.py',1)]:
 p=Path('/tmp/integration110')/name
 s=p.read_text()
 assert s.count('files.count()==152')==count
 s=s.replace('files.count()==152','files.count()==153').replace('152 exact sources','153 exact sources')
 p.write_text(s)
print('EXACT116_153_SOURCE_MIRROR_AND_TEST_EXPECTATION_PASS',flush=True)
