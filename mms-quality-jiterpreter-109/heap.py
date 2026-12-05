from pathlib import Path
from collections import defaultdict,Counter,deque
import os,json,re,gzip,time
from playwright.sync_api import sync_playwright
mode=os.environ['MODE']
D=Path('/tmp/mms109-jit');D.mkdir(exist_ok=True)
result={'mode':mode,'samples':[],'errors':[],'iterations':[]}
def save():(D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
with sync_playwright() as p:
 browser=p.chromium.launch()
 page=browser.new_page(viewport={'width':1440,'height':1100})
 page.on('pageerror',lambda e:result['errors'].append(str(e)))
 page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
 try:
  options={'default':[],'off':['--no-jiterpreter-traces-enabled','--no-jiterpreter-interp-entry-enabled','--no-jiterpreter-jit-call-enabled'],'limit':['--jiterpreter-wasm-bytes-limit=1048576']}[mode]
  original=Path('/tmp/site108/mms/wasm/index.html').read_text()
  needle='                document.body.appendChild(scriptWebAssembly);'
  assert original.count(needle)==1
  modified=original.replace(needle,"""                scriptWebAssembly.setAttribute('autostart','false');
                scriptWebAssembly.addEventListener('load', () => {
                    Blazor.start({configureRuntime: builder => builder.withRuntimeOptions("""+json.dumps(options)+""")}).catch(console.error);
                });
"""+needle)
  import hashlib
  result['startup']={'originalSha256':hashlib.sha256(original.encode()).hexdigest(),'modifiedSha256':hashlib.sha256(modified.encode()).hexdigest(),'requested':options}
  page.route(re.compile(r'^http://127\.0\.0\.1:8766/mms/wasm/(?:index\.html)?(?:[?#].*)?
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
  frame=page.frame_locator('#wasm-host iframe')
  def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
  def wait(t,regex=False):loc(t,regex).wait_for(timeout=30000)
  def click(t):loc(t).click()
  def diag(method):return frame.locator('body').evaluate("""async (e,m)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[m]()}""",method)
  config=frame.locator('body').evaluate("()=>globalThis.getDotnetRuntime(0).getConfig().runtimeOptions || []")
  result['startup']['effective']=config
  assert all(x in config for x in options),(mode,options,config)
  cdp=page.context.new_cdp_session(page)
  cdp.send('Performance.enable');cdp.send('HeapProfiler.enable')
  click('분석 Report')
  loc('10000').scroll_into_view_if_needed();box=loc('10000').bounding_box();assert box
  page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
  frame.locator('.opensilver-popup').filter(visible=True).get_by_text('1000',exact=True).filter(visible=True).last.click()
  wait(r'열린 Report 0 / 생성된 세션 0',True)
  current=[None]
  def chunk(event):current[0].write(event['chunk'])
  cdp.on('HeapProfiler.addHeapSnapshotChunk',chunk)
  def sample(label,heap=False):
   diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(120)
   managed=diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(120)
   metrics={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
   record={'label':label,'managed':managed,'js':metrics['JSHeapUsedSize'],'nodes':metrics['Nodes'],'listeners':metrics['JSEventListeners']}
   if heap:
    path=D/(label+'.heapsnapshot.json.gz')
    with gzip.open(path,'wt',encoding='utf-8',compresslevel=3) as f:
     current[0]=f
     cdp.send('HeapProfiler.takeHeapSnapshot',{'reportProgress':False})
     current[0]=None
    record['snapshot']=path.name;record['bytes']=path.stat().st_size
   result['samples'].append(record);save();print('JS109_SAMPLE',mode,json.dumps(record),flush=True)
  sample('baseline',True)
  for i in range(40):
   start=time.monotonic()
   if mode in ('default','off','limit'):
    click('Report 추가');wait(r'열린 Report 1 / 생성된 세션 0',True)
    frame.get_by_text(re.compile(r'^Report-\d+$')).filter(visible=True).first.click()
    wait(r'전체 1,?000 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
    click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
   else:page.wait_for_timeout(1700)
   result['iterations'].append(round(time.monotonic()-start,6))
   page.wait_for_timeout(250)
   if i in (0,4,9,19,39):sample('close-'+str(i+1),i==39)
  page.wait_for_timeout(10000);sample('idle-10000ms',True)
  assert not result['errors'],result['errors']
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
# Offline snapshot analysis: strong incoming edges only (exclude weak).
class Heap:
 def __init__(self,path):
  with gzip.open(path,'rt',encoding='utf-8') as f:self.data=json.load(f)
  self.meta=self.data['snapshot']['meta'];self.n=self.data['nodes'];self.e=self.data['edges'];self.s=self.data['strings']
  self.nf=self.meta['node_fields'];self.ef=self.meta['edge_fields'];self.nn=len(self.nf);self.ne=len(self.ef)
  self.nidx={k:i for i,k in enumerate(self.nf)};self.eidx={k:i for i,k in enumerate(self.ef)}
  self.nt=self.meta['node_types'][self.nidx['type']];self.et=self.meta['edge_types'][self.eidx['type']]
  self.count=len(self.n)//self.nn
 def node(self,i,k):return self.n[i*self.nn+self.nidx[k]]
 def typ(self,i):return self.nt[self.node(i,'type')]
 def name(self,i):return self.s[self.node(i,'name')]
 def key(self,i):
  t=self.typ(i);name=self.name(i)
  if t in ('string','concatenated string','sliced string'):name='<all '+t+'>'
  return t+'|'+name[:160]
 def info(self,i):return {'type':self.typ(i),'name':self.name(i)[:120],'id':self.node(i,'id'),'bytes':self.node(i,'self_size')}
 def summary(self):
  g=defaultdict(lambda:[0,0])
  for i in range(self.count):
   v=g[self.key(i)];v[0]+=1;v[1]+=self.node(i,'self_size')
  return g
 def ids(self):return {self.node(i,'id') for i in range(self.count)}
 def incoming(self):
  incoming=defaultdict(list);at=0
  for i in range(self.count):
   for _ in range(self.node(i,'edge_count')):
    typ=self.et[self.e[at+self.eidx['type']]];to=self.e[at+self.eidx['to_node']]//self.nn
    v=self.e[at+self.eidx['name_or_index']];name=str(v) if typ in ('element','hidden') else self.s[v][:120]
    if typ!='weak':incoming[to].append((i,typ,name))
    at+=self.ne
  assert at==len(self.e)
  return incoming
 def path(self,i,inc):
  q=deque([i]);seen={i:None};depth={i:0}
  while q:
   v=q.popleft()
   if v==0:
    path=[]
    while seen[v] is not None:
     child,t,n=seen[v];path.append({'from':self.info(v),'edge':t+':'+n,'to':self.info(child)});v=child
    return path
   if depth[v]>=18:continue
   for parent,t,n in inc[v]:
    if parent not in seen:
     seen[parent]=(v,t,n);depth[parent]=depth[v]+1;q.append(parent)
  return []
base=Heap(D/'baseline.heapsnapshot.json.gz');after=Heap(D/'idle-10000ms.heapsnapshot.json.gz')
a,b=base.summary(),after.summary();deltas=[]
for k in set(a)|set(b):
 x,y=a.get(k,[0,0]),b.get(k,[0,0])
 if y!=x:deltas.append({'kind':k,'beforeCount':x[0],'afterCount':y[0],'countDelta':y[0]-x[0],'beforeBytes':x[1],'afterBytes':y[1],'bytesDelta':y[1]-x[1]})
deltas.sort(key=lambda x:x['bytesDelta'],reverse=True)
old=base.ids();new=defaultdict(list)
for i in range(after.count):
 if after.node(i,'id') not in old:new[after.key(i)].append(i)
incoming=after.incoming();roots=[]
for group in deltas[:15]:
 if group['bytesDelta']<=0:continue
 indices=sorted(new.get(group['kind'],[]),key=lambda i:after.node(i,'self_size'),reverse=True)[:2]
 samples=[]
 for i in indices:
  parents=[{'node':after.info(parent),'edge':typ+':'+name} for parent,typ,name in incoming[i][:12]]
  samples.append({'node':after.info(i),'directParents':parents,'strongPathFromRoot':after.path(i,incoming)})
 roots.append({'kind':group['kind'],'samples':samples})
result['heapAnalysis']={'beforeNodes':base.count,'afterNodes':after.count,'beforeSelfBytes':sum(v[1] for v in a.values()),'afterSelfBytes':sum(v[1] for v in b.values()),'topGrowth':deltas[:30],'topDecline':deltas[-15:],'rootSamples':roots}
result['complete']=True;save()
print('JS109_MEASURED',mode,json.dumps(result['heapAnalysis']['topGrowth'][:10]),flush=True)
),lambda route:route.fulfill(status=200,content_type='text/html; charset=utf-8',body=modified))
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
  frame=page.frame_locator('#wasm-host iframe')
  def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
  def wait(t,regex=False):loc(t,regex).wait_for(timeout=30000)
  def click(t):loc(t).click()
  def diag(method):return frame.locator('body').evaluate("""async (e,m)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[m]()}""",method)
  cdp=page.context.new_cdp_session(page)
  cdp.send('Performance.enable');cdp.send('HeapProfiler.enable')
  click('분석 Report')
  loc('10000').scroll_into_view_if_needed();box=loc('10000').bounding_box();assert box
  page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
  frame.locator('.opensilver-popup').filter(visible=True).get_by_text('1000',exact=True).filter(visible=True).last.click()
  wait(r'열린 Report 0 / 생성된 세션 0',True)
  current=[None]
  def chunk(event):current[0].write(event['chunk'])
  cdp.on('HeapProfiler.addHeapSnapshotChunk',chunk)
  def sample(label,heap=False):
   diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(120)
   managed=diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(120)
   metrics={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
   record={'label':label,'managed':managed,'js':metrics['JSHeapUsedSize'],'nodes':metrics['Nodes'],'listeners':metrics['JSEventListeners']}
   if heap:
    path=D/(label+'.heapsnapshot.json.gz')
    with gzip.open(path,'wt',encoding='utf-8',compresslevel=3) as f:
     current[0]=f
     cdp.send('HeapProfiler.takeHeapSnapshot',{'reportProgress':False})
     current[0]=None
    record['snapshot']=path.name;record['bytes']=path.stat().st_size
   result['samples'].append(record);save();print('JS109_SAMPLE',mode,json.dumps(record),flush=True)
  sample('baseline',True)
  for i in range(20):
   if mode=='actual':
    click('Report 추가');wait(r'열린 Report 1 / 생성된 세션 0',True)
    frame.get_by_text(re.compile(r'^Report-\d+$')).filter(visible=True).first.click()
    wait(r'전체 1,?000 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
    click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
   else:page.wait_for_timeout(1700)
   page.wait_for_timeout(250)
   if i in (0,4,9,19):sample('close-'+str(i+1),i==19)
  page.wait_for_timeout(10000);sample('idle-10000ms',True)
  assert not result['errors'],result['errors']
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
# Offline snapshot analysis: strong incoming edges only (exclude weak).
class Heap:
 def __init__(self,path):
  with gzip.open(path,'rt',encoding='utf-8') as f:self.data=json.load(f)
  self.meta=self.data['snapshot']['meta'];self.n=self.data['nodes'];self.e=self.data['edges'];self.s=self.data['strings']
  self.nf=self.meta['node_fields'];self.ef=self.meta['edge_fields'];self.nn=len(self.nf);self.ne=len(self.ef)
  self.nidx={k:i for i,k in enumerate(self.nf)};self.eidx={k:i for i,k in enumerate(self.ef)}
  self.nt=self.meta['node_types'][self.nidx['type']];self.et=self.meta['edge_types'][self.eidx['type']]
  self.count=len(self.n)//self.nn
 def node(self,i,k):return self.n[i*self.nn+self.nidx[k]]
 def typ(self,i):return self.nt[self.node(i,'type')]
 def name(self,i):return self.s[self.node(i,'name')]
 def key(self,i):
  t=self.typ(i);name=self.name(i)
  if t in ('string','concatenated string','sliced string'):name='<all '+t+'>'
  return t+'|'+name[:160]
 def info(self,i):return {'type':self.typ(i),'name':self.name(i)[:120],'id':self.node(i,'id'),'bytes':self.node(i,'self_size')}
 def summary(self):
  g=defaultdict(lambda:[0,0])
  for i in range(self.count):
   v=g[self.key(i)];v[0]+=1;v[1]+=self.node(i,'self_size')
  return g
 def ids(self):return {self.node(i,'id') for i in range(self.count)}
 def incoming(self):
  incoming=defaultdict(list);at=0
  for i in range(self.count):
   for _ in range(self.node(i,'edge_count')):
    typ=self.et[self.e[at+self.eidx['type']]];to=self.e[at+self.eidx['to_node']]//self.nn
    v=self.e[at+self.eidx['name_or_index']];name=str(v) if typ in ('element','hidden') else self.s[v][:120]
    if typ!='weak':incoming[to].append((i,typ,name))
    at+=self.ne
  assert at==len(self.e)
  return incoming
 def path(self,i,inc):
  q=deque([i]);seen={i:None};depth={i:0}
  while q:
   v=q.popleft()
   if v==0:
    path=[]
    while seen[v] is not None:
     child,t,n=seen[v];path.append({'from':self.info(v),'edge':t+':'+n,'to':self.info(child)});v=child
    return path
   if depth[v]>=18:continue
   for parent,t,n in inc[v]:
    if parent not in seen:
     seen[parent]=(v,t,n);depth[parent]=depth[v]+1;q.append(parent)
  return []
base=Heap(D/'baseline.heapsnapshot.json.gz');after=Heap(D/'idle-10000ms.heapsnapshot.json.gz')
a,b=base.summary(),after.summary();deltas=[]
for k in set(a)|set(b):
 x,y=a.get(k,[0,0]),b.get(k,[0,0])
 if y!=x:deltas.append({'kind':k,'beforeCount':x[0],'afterCount':y[0],'countDelta':y[0]-x[0],'beforeBytes':x[1],'afterBytes':y[1],'bytesDelta':y[1]-x[1]})
deltas.sort(key=lambda x:x['bytesDelta'],reverse=True)
old=base.ids();new=defaultdict(list)
for i in range(after.count):
 if after.node(i,'id') not in old:new[after.key(i)].append(i)
incoming=after.incoming();roots=[]
for group in deltas[:15]:
 if group['bytesDelta']<=0:continue
 indices=sorted(new.get(group['kind'],[]),key=lambda i:after.node(i,'self_size'),reverse=True)[:2]
 samples=[]
 for i in indices:
  parents=[{'node':after.info(parent),'edge':typ+':'+name} for parent,typ,name in incoming[i][:12]]
  samples.append({'node':after.info(i),'directParents':parents,'strongPathFromRoot':after.path(i,incoming)})
 roots.append({'kind':group['kind'],'samples':samples})
result['heapAnalysis']={'beforeNodes':base.count,'afterNodes':after.count,'beforeSelfBytes':sum(v[1] for v in a.values()),'afterSelfBytes':sum(v[1] for v in b.values()),'topGrowth':deltas[:30],'topDecline':deltas[-15:],'rootSamples':roots}
result['complete']=True;save()
print('JS109_MEASURED',mode,json.dumps(result['heapAnalysis']['topGrowth'][:10]),flush=True)
