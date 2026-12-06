from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
baseline='--baseline' in sys.argv
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:140],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
def install(file,name):
 (root/file).write_text(Path(__file__).with_name(name).read_text(),encoding='utf-8')
if not baseline:
 install('projects/Demo.Web.Foundation/DisposableCollection.cs','DisposableCollection.cs')
 install('projects/MmsWebLab/ReportMessageBus.cs','ReportMessageBus.cs')
 f='projects/MmsWebLab/ReportSelectionRouter.cs'
 edit(f,'        private readonly Func<bool> _analysisReady;','        private readonly Func<bool> _analysisReady;\n        private readonly Func<bool> _isClosed;')
 edit(f,'Func<bool> analysisReady, Func<int, Predicate<int>> thumbnailScope)','Func<bool> analysisReady, Func<int, Predicate<int>> thumbnailScope, Func<bool> isClosed = null)')
 edit(f,'            _analysisReady = analysisReady;','            _analysisReady = analysisReady;\n            _isClosed = isClosed;')
 edit(f,'if (message == null || message.ParentGUID != _parent)','if (_isClosed?.Invoke() == true || message == null || message.ParentGUID != _parent)')
 edit(f,'''        private void ApplyRequest(SelectionRequest message, string sender)
        {
            if (!_analysisReady()''','''        private void ApplyRequest(SelectionRequest message, string sender)
        {
            // Admission can precede a reentrant Report close. Revalidate
            // the owner when the deferred state transaction actually runs.
            if (_isClosed?.Invoke() == true)
            {
                return;
            }

            if (!_analysisReady()''')
 f='projects/MmsWebLab/ReportSession.cs'
 edit(f,'            _bus = new ReportMessageBus();','            _bus = new ReportMessageBus();\n            Subscriptions.Add(_bus);')
 edit(f,'                () => _maps.IsReady, ThumbnailModule.GetScope);','                () => _maps.IsReady, ThumbnailModule.GetScope, () => _closed || IsDisposed);')
 f='projects/MmsWebLab/ThumbnailGroupViewModel.cs'
 edit(f,'''                _all.Add(group.JobID, group);
                _ordered.Add(group);
                _visible.Add(group);
                VisibleCount += group.Count;
                Subscriptions.Add(Disposable.Create(() =>
                {
                    group.SelectionRequested -= OnGroupSelection;
                    group.ClearRequested -= OnClearRequested;
                    group.Dispose();
                }));''','''                // 등록을 완료하기 전에 컬렉션 통지에서 폐기될 수 있다.
                // 그룹 소유권을 먼저 확정하고, 폐기 이후에는 다음 그룹을 만들지 않는다.
                Subscriptions.Add(Disposable.Create(() =>
                {
                    group.SelectionRequested -= OnGroupSelection;
                    group.ClearRequested -= OnClearRequested;
                    group.Dispose();
                }));
                _all.Add(group.JobID, group);
                _ordered.Add(group);
                VisibleCount += group.Count;
                _visible.Add(group);
                if (IsDisposed)
                {
                    return;
                }''')
 edit(f,'''            if (_all.Count != 0)
            {
                throw new InvalidOperationException("Groups already initialized.");
            }''','''            if (IsDisposed)
            {
                throw new ObjectDisposedException(nameof(ThumbnailGroupViewModel));
            }

            if (_all.Count != 0)
            {
                throw new InvalidOperationException("Groups already initialized.");
            }''')
 edit('projects/MmsWebLab.Browser/wwwroot/index.html','116-r1-candidate','117-r1-candidate',3)
 edit('verification/build_candidate.sh','CANDIDATE116_BUILD_PASS','CANDIDATE117_BUILD_PASS')
 # Derived from the actual source inventory, not an obsolete 152-file constant.
 for name,count in [('browser.py',2),('gesture.py',1)]:
  q=integration/name;s=q.read_text()
  assert s.count('files.count()==152')==count
  s=s.replace('files.count()==152','files.count()==len(json.loads(Path("/tmp/site110/mms/assets/web-sources.json").read_text()))').replace('152 exact sources','Exact source inventory')
  q.write_text(s)
install('verification/CoreTests/Ownership117Tests.cs','Ownership117Tests.cs')
edit('verification/CoreTests/Program.cs','        Selection115Tests.Run();','        Selection115Tests.Run();\n        Ownership117Tests.Run();')
edit('verification/CoreTests/CoreTests.csproj','    <ProjectReference Include="../../projects/Demo.Web.Core/Demo.Web.Core.csproj" />','''    <ProjectReference Include="../../projects/Demo.Web.Core/Demo.Web.Core.csproj" />
    <PackageReference Include="ReactiveUI" Version="20.1.63" />
    <Compile Include="../../projects/MmsWebLab/ReportMessageBus.cs" Link="ReportMessageBus.cs" />''')
if not baseline:
 edit('verification/CoreTests/CoreTests.csproj','    <TargetFramework>net10.0</TargetFramework>','    <TargetFramework>net10.0</TargetFramework>\n    <DefineConstants>$(DefineConstants);MMS117_CANDIDATE</DefineConstants>')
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
if not baseline:
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'116-r1-candidate',b'117-r1-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED116_PASS','INTEGRATED117_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH117_PASS',flush=True)
