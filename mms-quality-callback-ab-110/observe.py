from pathlib import Path
import json,os,re,time
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms110-callback-ab');D.mkdir(exist_ok=True)
mode=os.environ['MODE'];variant=os.environ['VARIANT']
result={'mode':mode,'variant':variant,'samples':[],'errors':[],'exceptions':[]}
def save():(D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
with sync_playwright() as p:
 browser=p.chromium.launch()
 page=browser.new_page(viewport={'width':1440,'height':1100})
 page.on('pageerror',lambda e:result['errors'].append(str(e)))
 page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
 # Instrument only the diagnostic browser, not the published product.
 # Capture the ManagedError.stack getter and callback inputs without changing
 # callback semantics. Diagnostic hook installed after ready.
 # Same site files. Change only the startup options / known void callback call sites.
 if variant in ('off','off-void'):
  original=Path('/tmp/site109/mms/wasm/index.html').read_text()
  needle='                document.body.appendChild(scriptWebAssembly);'
  assert original.count(needle)==1
  options=['--no-jiterpreter-traces-enabled','--no-jiterpreter-interp-entry-enabled','--no-jiterpreter-jit-call-enabled']
  modified=original.replace(needle,"""                scriptWebAssembly.setAttribute('autostart','false');
                scriptWebAssembly.addEventListener('load', () => {
                    Blazor.start({configureRuntime: builder => builder.withRuntimeOptions("""+json.dumps(options)+""")}).catch(console.error);
                });
"""+needle)
  page.route(re.compile(r'^http://127\.0\.0\.1:8766/mms/wasm/(?:index\.html)?(?:[?#].*)?$'),lambda route:route.fulfill(status=200,content_type='text/html; charset=utf-8',body=modified))
 else:options=[]
 if variant in ('void','off-void'):
  path=Path('/tmp/site109/mms/wasm/libs/cshtml5.js')
  original_js=path.read_text()
  modified_js=original_js
  for old,new in [
   ('loadCallback(id);','loadCallback.withoutReturnValue(id);'),
   ('errorCallback(id);','errorCallback.withoutReturnValue(id);'),
   ('onresizeCallback(id, entry.contentRect.width, entry.contentRect.height);','onresizeCallback.withoutReturnValue(id, entry.contentRect.width, entry.contentRect.height);')]:
   assert modified_js.count(old)==1,(old,modified_js.count(old))
   modified_js=modified_js.replace(old,new)
  import hashlib
  result['bridge']={'original':hashlib.sha256(original_js.encode()).hexdigest(),'modified':hashlib.sha256(modified_js.encode()).hexdigest()}
  page.route(re.compile(r'/mms/wasm/libs/cshtml5\.js(?:[?#].*)?$'),lambda route:route.fulfill(status=200,content_type='application/javascript; charset=utf-8',body=modified_js))
 page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
 page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
 frame=page.frame_locator('#wasm-host iframe')
 result['runtimeOptions']=frame.locator('body').evaluate("()=>globalThis.getDotnetRuntime(0).getConfig().runtimeOptions || []")
 assert all(x in result['runtimeOptions'] for x in options),result['runtimeOptions']
 frame.locator('body').evaluate("""()=>{
   const saved=document.eventCallback;
   window.__mmsCallbackFaults=[];window.__mmsCallbackStats={};
   document.eventCallback=function(id,args,sync,ret){
      const key=id+'|'+(ret===undefined?'default':ret)+'|'+args.length;const stats=window.__mmsCallbackStats[key]??={count:0,nonNull:0};stats.count++;
      try{const out=saved.call(this,id,args,sync,ret);if(out!=null)stats.nonNull++;return out;}
      catch(error){
       let stack;try{stack=error.stack;}catch(e){stack=String(e);}
       window.__mmsCallbackFaults.push({id,sync,ret:ret===undefined?'default':ret,args:args.map(x=>typeof x==='object'?String(x):x),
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
  result['samples'].append({'i':i,'managed':m,'faults':frame.locator('body').evaluate('()=>window.__mmsCallbackFaults'),'callbackStats':frame.locator('body').evaluate('()=>window.__mmsCallbackStats'),'js':{x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics'] if x['name'] in ['JSHeapUsedSize','Nodes','JSEventListeners']}});save()
 try:
  sample(0)
  for i in range(60):
   if mode=='idle':page.wait_for_timeout(600)
   else:
    diag('BeginLifetimeObservation')
    try:assert diag('ProbeReportPhase',4 if mode=='map' else 8,640)
    finally:diag('EndLifetimeObservation')
   page.wait_for_timeout(200)
   if i in (0,4,9,19,39,59):sample(i+1)
   if len(result['errors'])>30:sample('error-limit-'+str(i+1));break
  page.wait_for_timeout(3000);sample('idle')
  result['complete']=i==59
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
print('CALLBACK110_MEASURED',mode,len(result['errors']),flush=True)
