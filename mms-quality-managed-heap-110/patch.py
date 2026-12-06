from pathlib import Path
import sys,json,zipfile,hashlib
root,integ=map(Path,sys.argv[1:3])
p=root/'projects/MmsWebLab.Browser/RuntimeDiagnostics.cs';s=p.read_text()
needle='        [JSExport]\n        public static string ManagedHeapSnapshot()'
assert s.count(needle)==1
s=s.replace(needle,'''        [JSExport]
        [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
        public static void TakeHeapshot() { }

        [JSExport]
        public static string DetailedHeapStats()
        {
            long live = GC.GetTotalMemory(true);
            var info = GC.GetGCMemoryInfo();
            return $"{live}|{info.HeapSizeBytes}|{info.FragmentedBytes}|{info.TotalCommittedBytes}|{GC.GetTotalAllocatedBytes()}";
        }

'''+needle)
p.write_text(s)
p=root/'projects/MmsWebLab.Browser/MmsWebLab.Browser.csproj';s=p.read_text()
needle='    <WasmEnableSIMD>false</WasmEnableSIMD>'
assert s.count(needle)==1
p.write_text(s.replace(needle,needle+'\n    <WasmProfilers>log</WasmProfilers>\n    <EnableDiagnostics>false</EnableDiagnostics>'))
# The tested 109 callback return correction, not a separate managed heap fix.
p=root/'patch_input_bridge.py';s=p.read_text()
needle='    for before,after in changes:'
assert s.count(needle)==1
p.write_text(s.replace(needle,'''    changes += [
        ('loadCallback(id);','loadCallback.withoutReturnValue(id);'),
        ('errorCallback(id);','errorCallback.withoutReturnValue(id);'),
        ('onresizeCallback(id, entry.contentRect.width, entry.contentRect.height);',
         'onresizeCallback.withoutReturnValue(id, entry.contentRect.width, entry.contentRect.height);')]
'''+needle))
# Configure the native log profiler via the supported runtime builder API.
p=root/'projects/MmsWebLab.Browser/wwwroot/index.html';s=p.read_text()
needle='                document.body.appendChild(scriptWebAssembly);'
assert s.count(needle)==1
p.write_text(s.replace(needle,'''                scriptWebAssembly.setAttribute('autostart','false');
                scriptWebAssembly.addEventListener('load', () => {
                    Blazor.start({configureRuntime: builder => builder
                        .withRuntimeOptions(['--no-jiterpreter-traces-enabled','--no-jiterpreter-interp-entry-enabled','--no-jiterpreter-jit-call-enabled'])
                        .withConfig({logProfilerOptions: {
                            takeHeapshot: "MmsWebLab.Browser.RuntimeDiagnostics::TakeHeapshot",
                            configuration: "log:nodefaults,heapshot=ondemand,output=output.mlpd"
                        }})}).catch(console.error);
                });
'''+needle))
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
with zipfile.ZipFile('/tmp/mms109-profiler.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(root.rglob('*')):
  if p.is_file():z.write(p,p.relative_to(root))
print('PROFILER110_SOURCE',hashlib.sha256(Path('/tmp/mms109-profiler.zip').read_bytes()).hexdigest())
