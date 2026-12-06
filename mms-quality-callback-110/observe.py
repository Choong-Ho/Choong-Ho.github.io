from pathlib import Path
import json,os,re,time
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms110-callback');D.mkdir(exist_ok=True)
mode=os.environ['MODE']
result={'mode':mode,'samples':[],'errors':[],'exceptions':[]}
def save():(D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
with sync_playwright() as p:
 browser=p.chromium.launch()
 page=browser.new_page(viewport={'width':1440,'height':1100})
 page.on('pageerror',lambda e:result['errors'].append(str(e)))
 page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
 # Instrument only the diagnostic browser, not the published product.
 # Capture the ManagedError.stack getter and callback inputs without changing
 # callback semantics. Diagnostic hook installed after ready.
 page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
 page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
 frame=page.frame_locator('#wasm-host iframe')
 frame.locator('body').evaluate("""()=>{
   const saved=document.eventCallback;
   window.__mmsCallbackFaults=[];
   document.eventCallback=function(id,args,sync,ret){
      try{return saved.call(this,id,args,sync,ret);}
      catch(error){
       let stack;try{stack=error.stack;}catch(e){stack=String(e);}
       window.__mmsCallbackFaults.push({id,args:args.map(x=>typeof x==='object'?String(x):x),
        message:String(error),stack:typeof stack==='string'?stack:String(stack),
        superStack:String(error.superStack),jsStack:new Error().stack});
       throw error;
      }
   };
 }""")
 def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
 def diag(method,*args):return frame.locator('body').evaluate("""async (e,params)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[params[0]](...params.slice(1))}""",[method,*args])
 cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
 loc('분석 Report').click();loc(r'열린 Report 0 / 생성된 세션 0',True).wait_for()
 def sample(i):
  cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(100)
  m=diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(100)
  result['samples'].append({'i':i,'managed':m,'faults':frame.locator('body').evaluate('()=>window.__mmsCallbackFaults'),'js':{x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics'] if x['name'] in ['JSHeapUsedSize','Nodes','JSEventListeners']}});save()
 try:
  sample(0)
  for i in range(80):
   if mode=='idle':page.wait_for_timeout(600)
   else:
    diag('BeginLifetimeObservation')
    try:assert diag('ProbeReportPhase',4 if mode=='map' else 8,640)
    finally:diag('EndLifetimeObservation')
   page.wait_for_timeout(200)
   if i in (0,4,9,19,39,59,79):sample(i+1)
   if result['errors']:sample('error-'+str(i+1));break
  page.wait_for_timeout(3000);sample('idle')
  result['complete']=True
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
print('CALLBACK110_MEASURED',mode,len(result['errors']),flush=True)
