from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def edit(file,old,new):
 p=root/file;s=p.read_text(encoding='utf-8-sig');assert s.count(old)==1,(file,old[:120],s.count(old));p.write_text(s.replace(old,new),encoding='utf-8')
# One command exception owner. The four legacy callbacks merely logged again.
for file,handler,count in [('MmsWebLab/AnalysisPanelViewModel.cs','OnSelectionFailed',1),('MmsWebLab/AnalysisItemViewModel.cs','OnSelectionFailed',1),('Demo.Web.Imaging/ThumbnailViewModel.cs','OnInputFailed',2)]:
 p=projects/file;s=p.read_text(encoding='utf-8-sig')
 needle=', onError: '+handler
 assert s.count(needle)==count
 s=s.replace(needle,'')
 needle='        private void '+handler+'(Exception error) => System.Diagnostics.Debug.WriteLine(error);\n\n'
 assert s.count(needle)==1
 s=s.replace(needle,'')
 p.write_text(s)
# Already-started Task batches must retain each fault, not just await's first exception.
edit('projects/Demo.Web.Core/ResourceCleanup.cs','''            try
            {
                await Task.WhenAll(tasks);''','''            await AwaitAllAsync(tasks);
        }

        public static async Task AwaitAllAsync(IEnumerable<Task> pending)
        {
            var tasks = System.Linq.Enumerable.ToArray(pending);
            try
            {
                await Task.WhenAll(tasks);''')
edit('projects/Demo.Web.Core/TabWorkspace.cs','await Task.WhenAll(pending.Concat(new[] { RemoveBatchAsync(_items.ToArray()) }));','await ResourceCleanup.AwaitAllAsync(pending.Concat(new[] { RemoveBatchAsync(_items.ToArray()) }));')
edit('projects/Demo.Web.Core/TabWorkspace.cs','await Task.WhenAll(jobs);','await ResourceCleanup.AwaitAllAsync(jobs);')
edit('projects/Demo.Web.Core/TabWorkspace.cs','using System.Threading;\n','')
# Release notification can fail after a successful computation. Observe it at
# the asynchronous owner boundary and leave a retryable dirty state.
edit('projects/MmsWebLab/ReportMapCoordinator.cs','''                if (!_disposed)
                {
                    _notify();
                    StartRefresh();
                }
            }
        }

        // 준비는''','''                if (!_disposed)
                {
                    try
                    {
                        _notify();
                        StartRefresh();
                    }
                    catch (Exception error)
                    {
                        _dirty = true;
                        _failed = true;
                        Console.Error.WriteLine(error);
                    }
                }
            }
        }

        // 준비는''')
# Remove unused XAML namespaces; meaningful names for symbolic native controls.
for name in ['ei','i']:
 p=projects/'Demo.Web.Visualization/MapView.xaml';s=p.read_text()
 lines=[x for x in s.splitlines(True) if 'xmlns:'+name+'=' in x]
 assert len(lines)==1 and '<'+name+':' not in s
 p.write_text(s.replace(lines[0],''))
edit('projects/Demo.Web.Visualization/MapView.xaml','Content="−" Click="ZoomOutClick"','Content="−" AutomationProperties.Name="맵 축소" Click="ZoomOutClick"')
edit('projects/Demo.Web.Visualization/MapView.xaml','Content="+"\n                Margin="4,0" Click="ZoomInClick"','Content="+" AutomationProperties.Name="맵 확대"\n                Margin="4,0" Click="ZoomInClick"')
edit('projects/Demo.Web.Imaging/ThumbnailCell.xaml','AutomationProperties.Name="{Binding ImageName, StringFormat=원본 {0}}"','AutomationProperties.Name="{Binding ImageName, Mode=OneWay, StringFormat=원본 {0}}"')
edit('verification/CoreTests/Program.cs','        Console.WriteLine("CORE102_OWNED_CLEANUP_PASS");','''        Console.WriteLine("CORE102_OWNED_CLEANUP_PASS");

        // Exercise the actual TabWorkspace with two independent close faults.
        var faultsWorkspace = new TabWorkspace<ProbeSession>(() => { });
        var faultA = new ProbeSession();
        var faultB = new ProbeSession();
        faultsWorkspace.Open("fault-a", () => faultA);
        faultsWorkspace.Open("fault-b", () => faultB);
        var allFaults = faultsWorkspace.CloseAllAsync();
        Assert(!allFaults.IsCompleted && faultsWorkspace.Items.Count == 0, "Batch removes views and drains both owners");
        faultA.Completion.SetException(new InvalidOperationException("fault-a"));
        faultB.Completion.SetException(new ArgumentException("fault-b"));
        bool batchFaultsPreserved = false;
        try { await allFaults.WaitAsync(TimeSpan.FromSeconds(5)); }
        catch (AggregateException e)
        {
            var causes = e.Flatten().InnerExceptions;
            batchFaultsPreserved = causes.Count == 2 &&
                causes.Any(x => x.Message == "fault-a") && causes.Any(x => x.Message == "fault-b");
        }
        Assert(batchFaultsPreserved, "CloseAll preserves both distinct close failures");
        var shutdownWorkspace = new TabWorkspace<ProbeSession>(() => { });
        var closingA = new ProbeSession();
        var closingB = new ProbeSession();
        shutdownWorkspace.Open("pending", () => closingA);
        shutdownWorkspace.Open("remaining", () => closingB);
        var pendingClose = shutdownWorkspace.CloseAsync("pending");
        var shutdownFaults = shutdownWorkspace.ShutdownAsync();
        closingA.Completion.SetException(new InvalidOperationException("pending"));
        closingB.Completion.SetException(new ArgumentException("remaining"));
        bool shutdownFaultsPreserved = false;
        try { await shutdownFaults.WaitAsync(TimeSpan.FromSeconds(5)); }
        catch (AggregateException e)
        {
            var causes = e.Flatten().InnerExceptions;
            shutdownFaultsPreserved = causes.Count == 2 &&
                causes.Any(x => x.Message == "pending") && causes.Any(x => x.Message == "remaining");
        }
        Assert(shutdownFaultsPreserved && pendingClose.IsFaulted && shutdownWorkspace.Items.Count == 0,
            "Shutdown retains pending and remaining owner failures");
        Console.WriteLine("CORE105_BATCH_FAILURES_PASS");''')
edit('verification/build_candidate.sh','CANDIDATE104_BUILD_PASS','CANDIDATE105_BUILD_PASS')
p=projects/'MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('104-r2-candidate','105-candidate'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
 if v.get('source')!='web':continue
 for ref in v['refs']:
  lines=(projects/ref['file']).read_text().splitlines()
  if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
  matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  assert len(matches)==1,ref
  ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'104-r2-candidate',b'105-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
 s=p.read_text().replace('/tmp/integration104','/tmp/integration105').replace('/tmp/site104','/tmp/site105').replace('/tmp/mms104.zip','/tmp/mms105.zip').replace('INTEGRATED104_PASS','INTEGRATED105_PASS').replace('HTTP103_INTEGRATED_PASS','HTTP105_INTEGRATED_PASS')
 s=s.replace('files.count()==148','files.count()==149').replace('148 exact sources','149 exact sources')
 p.write_text(s)
for p in projects.rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms105.zip')),(integration,Path('/tmp/integration105.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH105_PASS',flush=True)
