from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
from map_lifetime import patch_map
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def edit(file,old,new):
 p=root/file;s=p.read_text(encoding='utf-8-sig');assert s.count(old)==1,(file,old[:120],s.count(old));p.write_text(s.replace(old,new),encoding='utf-8')
# Actual XAML declaration remains a bound attached DP, mirrored to native peer and browser.
p=projects/'Demo.Web.Foundation/BrowserAccessibility.cs'
p.write_bytes((Path(__file__).parent/'BrowserAccessibility.cs').read_bytes())
edit('projects/Demo.Web.Foundation/Demo.Web.Foundation.csproj','    <Compile Include="ICurrent.cs" />','    <Compile Include="ICurrent.cs" />\n    <Compile Include="BrowserAccessibility.cs" />')
changed=[]
for p in sorted(projects.rglob('*.xaml')):
 s=p.read_text(encoding='utf-8-sig')
 if 'AutomationProperties.Name=' not in s:continue
 assert 'xmlns:a11y=' not in s
 s=s.replace('xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"','xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"\n    xmlns:a11y="clr-namespace:MmsWebLab;assembly=Demo.Web.Foundation"',1)
 count=s.count('AutomationProperties.Name=')
 s=s.replace('AutomationProperties.Name=','a11y:BrowserAccessibility.Name=')
 if p.name=='ThumbnailView.xaml':
  s=s.replace('Name="{Binding JobID, StringFormat=Job {0} 이미지 목록}"','Name="{Binding JobID, Mode=OneWay, StringFormat=Job {0} 이미지 목록}"')
 p.write_text(s,encoding='utf-8');changed.append((p.name,count))
assert len(changed)==8,changed
print('A11Y106_MIGRATED',changed)
# The root self-ElementName name failed on actual OpenSilver runtime.
# ImageName is immutable for each MeasureDataInfo. Item DP change is the
# existing lifecycle boundary for all recycled cell presentation updates.
edit('projects/Demo.Web.Imaging/ThumbnailCell.xaml','    a11y:BrowserAccessibility.Name="{Binding Item.ImageName, ElementName=CellRoot, Mode=OneWay}"\n','')
edit('projects/Demo.Web.Imaging/ThumbnailCell.xaml.cs','        private static void ItemChanged(DependencyObject source, DependencyPropertyChangedEventArgs args) => ((ThumbnailCell)source).Refresh();','''        private static void ItemChanged(DependencyObject source, DependencyPropertyChangedEventArgs args)
        {
            var cell = (ThumbnailCell)source;
            BrowserAccessibility.SetName(cell, cell.Item?.ImageName ?? string.Empty);
            cell.Refresh();
        }''')
patch_map(root)
p=projects/'MmsWebLab.Browser/wwwroot/index.html'
s=p.read_text()
assert s.count('105-candidate')>=3
s=s.replace('105-candidate','106-r3-candidate')
s=s.replace('initial-scale=1.0, maximum-scale=1.0, user-scalable=no','initial-scale=1.0')
s=s.replace('overflow:hidden}</style>','overflow:hidden}\n    [data-mms-a11y="control"]:focus-visible{outline:2px solid #126B80!important;outline-offset:-2px}</style>')
p.write_text(s)
edit('verification/build_candidate.sh','CANDIDATE105_BUILD_PASS','CANDIDATE106_BUILD_PASS')
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
 if v.get('source')!='web':continue
 for ref in v['refs']:
  lines=(projects/ref['file']).read_text().splitlines()
  if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
  matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  if not matches and 'AutomationProperties.Name' in ref['anchor']:
   ref['anchor']=ref['anchor'].replace('AutomationProperties.Name','a11y:BrowserAccessibility.Name')
   matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  assert len(matches)==1,ref
  ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'105-candidate',b'106-r3-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
 s=p.read_text().replace('/tmp/integration105','/tmp/integration106').replace('/tmp/site105','/tmp/site106').replace('/tmp/mms105.zip','/tmp/mms106.zip').replace('INTEGRATED105_PASS','INTEGRATED106_PASS').replace('HTTP105_INTEGRATED_PASS','HTTP106_INTEGRATED_PASS')
 s=s.replace('files.count()==149','files.count()==150').replace('149 exact sources','150 exact sources')
 p.write_text(s)
for p in projects.rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms106.zip')),(integration,Path('/tmp/integration106.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH106_PASS',flush=True)
