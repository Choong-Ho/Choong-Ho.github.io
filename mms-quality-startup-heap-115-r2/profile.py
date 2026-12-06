from pathlib import Path
import os,json,re,hashlib,subprocess,shutil
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms115-startup');D.mkdir(exist_ok=True)
mode='startup'
version=os.environ['VERSION']
result={'mode':mode,'version':version,'samples':[],'errors':[],'profiler_messages':[],'marker_matches':0,'complete':False}
def save():(D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
def decode(path):
 tool=shutil.which('mprof-report')
 assert tool,'mprof-report unavailable'
 r=subprocess.run([tool,'--reports=header,heapshot','--verbose','--traces',str(path)],capture_output=True,text=True,timeout=120)
 (D/(path.stem+'-report.txt')).write_text(r.stdout+r.stderr)
 pattern=r'Heap shot\s+(\d+)\s+at\s+([\d.]+)\s+secs:\s+size:\s+(\d+),\s*object count:\s+(\d+),\s*class count:\s+(\d+),\s*roots:\s+(\d+)'
 matches=list(re.finditer(pattern,r.stdout))
 record={'exit':r.returncode,'chars':len(r.stdout),'stderr':r.stderr[:1000],'shots':[{'index':int(m[1]),'seconds':float(m[2]),'bytes':int(m[3]),'objects':int(m[4]),'classes':int(m[5]),'roots':int(m[6])} for m in matches]}
 if matches:
  classes={}
  current=None
  for line in r.stdout[matches[-1].end():].splitlines():
   m=re.match(r'^\s*(\d+)\s+(\d+)\s+(\d+)\s+(.+?)(?: \(bytes: [+-]\d+, count: [+-]\d+\))?$',line)
   if m:
    current=m[4]
    classes[current]={'bytes':int(m[1]),'objects':int(m[2]),'incoming':{},'root_references':0}
    continue
   if current is None:continue
   ref=re.match(r'^\s*(\d+) references? from: (.+)$',line)
   if ref:classes[current]['incoming'][ref[2]]=int(ref[1])
   root=re.match(r'^\s*(\d+)d? root references?',line)
   if root:classes[current]['root_references']=int(root[1])
  record['last_classes']=classes
 return record
try:
 with sync_playwright() as p:
  browser=p.chromium.launch();page=browser.new_page(viewport={'width':1440,'height':1100},accept_downloads=True)
  page.on('pageerror',lambda e:result['errors'].append(str(e)))
  def console(m):
   if m.type=='error':result['errors'].append(m.text)
   if 'log-profiler | taking heapshot' in m.text:result['marker_matches']+=1
   if any(x in m.text.lower() for x in ('heapshot','log-profiler','log:')) and len(result['profiler_messages'])<80:result['profiler_messages'].append(m.text)
  page.on('console',console)
  try:
   page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
   page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=120000)
   f=page.frame_locator('#wasm-host iframe')
   def loc(t,regex=False):return f.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
   def diag(method,*args):return f.locator('body').evaluate("""async(e,params)=>{const x=await getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[params[0]](...params.slice(1))}""",[method,*args])
   result['config']=f.locator('body').evaluate("()=>({options:getDotnetRuntime(0).getConfig().runtimeOptions,profiler:getDotnetRuntime(0).getConfig().logProfilerOptions,fs:!!getDotnetRuntime(0).Module.FS})")
   assert result['config']['profiler']['configuration']=='log:nodefaults,heapshot,output=output.mlpd',result['config']
   loc('분석 Report').click();loc(r'열린 Report 0 / 생성된 세션 0',True).wait_for()
   cdp=page.context.new_cdp_session(page)
   def sample(label):
    cdp.send('HeapProfiler.collectGarbage')
    # In HOST_WASM no writer thread is started. Force the GC first,
    # then trigger distinct matching JIT callbacks to drain queued records.
    before=result['marker_matches']
    index=len(result['samples'])*3
    for marker in range(index,index+3):
     stats=diag('DetailedHeapStats')
     assert diag('HeapshotSignal115',marker)==marker
     page.wait_for_timeout(250)
    assert result['marker_matches']>before,('no new matching JIT callbacks',label,result['marker_matches'])
    page.wait_for_timeout(500)
    with page.expect_download(timeout=30000) as dl:
     metadata=f.locator('body').evaluate("""()=>{
       const fs=getDotnetRuntime(0).Module.FS;const data=fs.readFile('output.mlpd');
       const url=URL.createObjectURL(new Blob([data]));const a=document.createElement('a');
       a.href=url;a.download='output.mlpd';document.body.appendChild(a);a.click();a.remove();
       setTimeout(()=>URL.revokeObjectURL(url),1000);return {size:data.length,header:Array.from(data.slice(0,12))};
     }""")
    path=D/(label+'.mlpd');dl.value.save_as(path)
    raw=path.read_bytes()
    assert len(raw)==metadata['size'] and raw[:4]==bytes([1,90,80,77]),metadata
    record={'label':label,'stats':stats,'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    result['samples'].append(record);save()
    print('MAJOR_HEAP115_CAPTURE',mode,json.dumps(record),flush=True)
   sample('initial')
   loc('CDU 검색 및 미리보기').click()
   loc('Report 열기 / 재사용').click(timeout=90000)
   loc(r'전체 640 / 선택 0 / 제외 0',True).wait_for(timeout=90000)
   loc('분석 갱신 완료').wait_for(timeout=90000)
   loc('전체 닫기').click()
   loc(r'열린 Report 0 / 생성된 세션 0',True).wait_for(timeout=90000)
   current=loc('10000')
   current.scroll_into_view_if_needed()
   bounds=current.bounding_box()
   assert bounds
   page.mouse.click(bounds['x']+bounds['width']/2,bounds['y']+bounds['height']/2)
   f.locator('.opensilver-popup').filter(visible=True).get_by_text('100000',exact=True).filter(visible=True).last.click()
   sample('warm640')
   page.wait_for_timeout(17000)
   sample('idle17')
   assert not result['errors'],result['errors']
  finally:
   save()
   try:page.screenshot(path=str(D/'last.png'))
   except Exception:pass
   browser.close()
 for sample in result['samples']:
  sample['decoded']=decode(D/(sample['label']+'.mlpd'))
  save()
 a,b=result['samples'][:2]
 for prev,current in zip(result['samples'],result['samples'][1:]):
  assert prev['sha256']!=current['sha256'] and current['size']>prev['size'],'HEAP115_INVALID_UNCHANGED_RAW_LOG'
 for s in result['samples']:
  d=s['decoded'];assert d['exit']==0 and d['shots'] and d['last_classes'],'HEAP115_INVALID_DECODER_RESULT'
  assert d['shots'][-1]['objects']>0 and d['shots'][-1]['roots']>0,'HEAP115_NO_OBJECTS_OR_ROOTS'
 for prev,current in zip(result['samples'],result['samples'][1:]):
  assert len(current['decoded']['shots'])>len(prev['decoded']['shots']),'HEAP115_NO_NEW_HEAPSHOT'
 if mode=='sentinel':
  def count(sample):return sum(v['objects'] for k,v in sample['decoded']['last_classes'].items() if k.endswith('Heapshot115Sentinel'))
  counts=[count(s) for s in result['samples']]
  result['sentinel_counts']=counts
  assert counts==[0,64,0],('HEAP115_CONTROLLED_SURVIVOR_MISMATCH',counts)
 old,new=(s['decoded']['last_classes'] for s in (a,b))
 delta=[]
 for k in old.keys()|new.keys():
  x=old.get(k,{'bytes':0,'objects':0});y=new.get(k,{'bytes':0,'objects':0})
  delta.append({'class':k,'bytes_delta':y['bytes']-x['bytes'],'count_delta':y['objects']-x['objects']})
 result['growth']=sorted(delta,key=lambda x:x['bytes_delta'],reverse=True)[:40]
 result['complete']=True
 print('HEAP115_VALID_CAPTURE',mode,a['decoded']['shots'][-1],b['decoded']['shots'][-1],result['growth'][:10],flush=True)
finally:save()
