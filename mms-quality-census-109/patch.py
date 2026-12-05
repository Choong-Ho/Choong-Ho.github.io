from pathlib import Path
import sys,json,zipfile,hashlib
root,integ=map(Path,sys.argv[1:3])
p=root/'projects/MmsWebLab/MainPage.xaml.cs'
s=p.read_text()
needle='                await Task.Delay(250);'
assert s.count(needle)==1
s=s.replace(needle,needle+'\n                AttachedVisualCensus.Capture(view);')
assert s.rstrip().endswith('}')
s=s.rstrip()[:-1]+Path(__file__).with_name('census.txt').read_text()+'\n}\n'
p.write_text(s)
p=root/'projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
s=p.read_text()
needle='        [JSExport]\n        public static string ManagedHeapSnapshot()'
assert s.count(needle)==1
s=s.replace(needle,'''        [JSExport]
        public static void BeginAttachedCensus() => AttachedVisualCensus.Begin();

        [JSExport]
        public static string AttachedCensusSnapshot()
        {
            GC.GetTotalMemory(true);
            return AttachedVisualCensus.Snapshot();
        }

        [JSExport]
        public static void EndAttachedCensus() => AttachedVisualCensus.End();

'''+needle)
p.write_text(s)
overlay=integ/'overlay.zip'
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
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
with zipfile.ZipFile('/tmp/mms108-census.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(root.rglob('*')):
  if p.is_file():z.write(p,p.relative_to(root))
print('DIAGNOSTIC108_CENSUS_SOURCE',hashlib.sha256(Path('/tmp/mms108-census.zip').read_bytes()).hexdigest())
