from pathlib import Path
import sys,zipfile,json,hashlib
root,integration=map(Path,sys.argv[1:3])
p=root/'projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
s=p.read_text();n='        [JSExport]\n        public static int RetainedRasterBytes()'
assert s.count(n)==1
p.write_text(s.replace(n,Path(__file__).with_name('probe.txt').read_text()+'\n'+n))
q=root/'verification/RuntimePatch/Program.cs'
q.write_text(q.read_text()+Path(__file__).with_name('runtime-patch.txt').read_text())
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
 if v.get('source')!='web':continue
 for ref in v['refs']:
  lines=(root/'projects'/ref['file']).read_text().splitlines()
  if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
  found=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  assert len(found)==1,ref
  ref['line']=found[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
if False:
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'112-r2-candidate',b'113-r1-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if False:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED112_PASS','INTEGRATED113_PASS'))

for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('BRUSH113_PATCH_PASS',flush=True)
