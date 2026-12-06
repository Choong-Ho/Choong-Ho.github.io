from pathlib import Path
import sys,json,zipfile,hashlib
root,integ=map(Path,sys.argv[1:3])
p=root/'projects/MmsWebLab.Browser/RuntimeDiagnostics.cs';s=p.read_text()
needle='        [JSExport]\n        public static string ManagedHeapSnapshot()'
assert s.count(needle)==1
s=s.replace(needle,'''        // Diagnostic-only markers have distinct method identities. Mono's log
        // profiler drains its writer queue from a matching JIT callback.
        // Each marker is invoked exactly once after a major GC.
        [JSExport]
        public static int HeapshotSignal112(int slot) => slot switch
        {
            0 => HeapshotMarker0.TakeHeapshot112(),
            1 => HeapshotMarker1.TakeHeapshot112(),
            2 => HeapshotMarker2.TakeHeapshot112(),
            3 => HeapshotMarker3.TakeHeapshot112(),
            4 => HeapshotMarker4.TakeHeapshot112(),
            5 => HeapshotMarker5.TakeHeapshot112(),
            6 => HeapshotMarker6.TakeHeapshot112(),
            7 => HeapshotMarker7.TakeHeapshot112(),
            8 => HeapshotMarker8.TakeHeapshot112(),
            _ => throw new ArgumentOutOfRangeException(nameof(slot))
        };

        private static class HeapshotMarker0
        {
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
            internal static int TakeHeapshot112() => 0;
        }

        private static class HeapshotMarker1
        {
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
            internal static int TakeHeapshot112() => 1;
        }

        private static class HeapshotMarker2
        {
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
            internal static int TakeHeapshot112() => 2;
        }

        private static class HeapshotMarker3
        {
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
            internal static int TakeHeapshot112() => 3;
        }

        private static class HeapshotMarker4
        {
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
            internal static int TakeHeapshot112() => 4;
        }

        private static class HeapshotMarker5
        {
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
            internal static int TakeHeapshot112() => 5;
        }

        private static class HeapshotMarker6
        {
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
            internal static int TakeHeapshot112() => 6;
        }

        private static class HeapshotMarker7
        {
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
            internal static int TakeHeapshot112() => 7;
        }

        private static class HeapshotMarker8
        {
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
            internal static int TakeHeapshot112() => 8;
        }

        private sealed class Heapshot112Sentinel
        {
            internal readonly byte[] Payload = new byte[16384];
        }

        private static Heapshot112Sentinel[] _sentinels;

        [JSExport]
        public static int SetHeapshotSentinel112(int count)
        {
            _sentinels = count == 0 ? null : new Heapshot112Sentinel[count];
            for (int i = 0; i < count; i++)
            {
                _sentinels[i] = new Heapshot112Sentinel();
                _sentinels[i].Payload[0] = (byte)i;
            }
            return _sentinels?.Length ?? 0;
        }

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
# Configure the native log profiler via the supported runtime builder API.
p=root/'projects/MmsWebLab.Browser/wwwroot/index.html';s=p.read_text()
needle='                document.body.appendChild(scriptWebAssembly);'
assert s.count(needle)==1
p.write_text(s.replace(needle,'''                scriptWebAssembly.setAttribute('autostart','false');
                scriptWebAssembly.addEventListener('load', () => {
                    Blazor.start({configureRuntime: builder => builder
                        .withRuntimeOptions(['--no-jiterpreter-traces-enabled','--no-jiterpreter-interp-entry-enabled','--no-jiterpreter-jit-call-enabled'])
                        .withConfig({logProfilerOptions: {
                            takeHeapshot: "MmsWebLab.Browser.RuntimeDiagnostics::TakeHeapshot112",
                            configuration: "log:nodefaults,heapshot,output=output.mlpd"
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
print('PROFILER112_SOURCE',hashlib.sha256(Path('/tmp/mms109-profiler.zip').read_bytes()).hexdigest())
