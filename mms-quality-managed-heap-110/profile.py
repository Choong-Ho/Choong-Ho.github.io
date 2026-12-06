from pathlib import Path
import os,json,re,hashlib,subprocess
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms110-profiler');D.mkdir(exist_ok=True)
mode=os.environ['MODE']
result={'mode':mode,'samples':[],'errors':[],'console':[]}
def save():(D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
with sync_playwright() as p:
 browser=p.chromium.launch();page=browser.new_page(viewport={'width':1440,'height':1100},accept_downloads=True)
 page.on('pageerror',lambda e:result['errors'].append(str(e)))
 def console(m):
  if m.type=='error':result['errors'].append(m.text)
  if any(x in m.text.lower() for x in ('profiler','heapshot','log:')):result['console'].append(m.text)
 page.on('console',console)
 try:
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=120000)
  f=page.frame_locator('#wasm-host iframe')
  def loc(t,regex=False):return f.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
  def diag(method,*args):return f.locator('body').evaluate("""async(e,params)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[params[0]](...params.slice(1))}""",[method,*args])
  result['config']=f.locator('body').evaluate("()=>({options:getDotnetRuntime(0).getConfig().runtimeOptions,profiler:getDotnetRuntime(0).getConfig().logProfilerOptions,fs:!!getDotnetRuntime(0).Module.FS})")
  assert result['config']['profiler']['takeHeapshot']=='MmsWebLab.Browser.RuntimeDiagnostics::TakeHeapshot',result['config']
  loc('분석 Report').click();loc(r'열린 Report 0 / 생성된 세션 0',True).wait_for()
  cdp=page.context.new_cdp_session(page)
  def sample(label):
   cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(150)
   stats=diag('DetailedHeapStats')
   diag('TakeHeapshot');page.wait_for_timeout(300)
   with page.expect_download(timeout=30000) as download:
    metadata=f.locator('body').evaluate("""()=>{
      const fs=getDotnetRuntime(0).Module.FS;const data=fs.readFile('output.mlpd');
      const blob=new Blob([data]);const url=URL.createObjectURL(blob);
      const a=document.createElement('a');a.href=url;a.download='output.mlpd';document.body.appendChild(a);a.click();a.remove();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
      return {size:data.length,header:Array.from(data.slice(0,12))};
    }""")
   path=D/(label+'.mlpd');download.value.save_as(path)
   assert path.stat().st_size==metadata['size'] and metadata['size']>10240,metadata
   record={'label':label,'stats':stats,'size':metadata['size'],'header':metadata['header'],'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
   result['samples'].append(record);save();print('HEAPSHOT110',mode,json.dumps(record),flush=True)
  sample('baseline')
  for i in range(20):
   if mode=='idle':page.wait_for_timeout(600)
   else:
    diag('BeginLifetimeObservation')
    try:assert diag('ProbeReportPhase',4 if mode=='map' else 8,640)
    finally:diag('EndLifetimeObservation')
   page.wait_for_timeout(250)
  page.wait_for_timeout(3000);sample('close20')
  assert not result['errors'],result['errors']
  result['complete']=True;save()
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
# Report analysis is independent of capture success. Preserve raw MLPD
# even if the runner's mprof-report cannot decode the runtime's log version.
import shutil
tool=shutil.which('mprof-report')
result['decoder']={'path':tool}
if tool:
 for label in ('baseline','close20'):
  r=subprocess.run([tool,'--reports=heapshot','--verbose',str(D/(label+'.mlpd'))],capture_output=True,text=True,timeout=120)
  (D/(label+'-heapshot.txt')).write_text(r.stdout+r.stderr)
  result['decoder'][label]={'exit':r.returncode,'chars':len(r.stdout),'stderr':r.stderr[:2000]}
save()
