from pathlib import Path
import os,json,re,time
from playwright.sync_api import sync_playwright
variant=os.environ['VARIANT'];mode='4'
D=Path('/tmp/mms109-census-replay');D.mkdir(exist_ok=True)
result={'mode':mode,'variant':variant,'count':640,'samples':[],'errors':[],'consoleErrors':[],'exceptions':[]}
def save():(D/'result.json').write_text(json.dumps(result,indent=2))
with sync_playwright() as p:
 browser=p.chromium.launch()
 page=browser.new_page(viewport={'width':1440,'height':1100})
 def pageerror(error):
  result['errors'].append(str(error));result['exceptions'].append({'message':str(error),'stack':getattr(error,'stack',None)});save()
 def console(message):
  if message.type=='error':
   result['errors'].append(message.text);result['consoleErrors'].append({'message':message.text,'location':message.location});save()
 page.on('pageerror',pageerror);page.on('console',console)
 try:
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
  frame=page.frame_locator('#wasm-host iframe')
  def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
  def diag(method,*args):return frame.locator('body').evaluate("""async (e,params)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[params[0]](...params.slice(1))}""",[method,*args])
  cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable');cdp.send('Runtime.enable');cdp.send('Log.enable')
  cdp.on('Runtime.exceptionThrown',lambda event:result['exceptions'].append(event))
  cdp.on('Runtime.consoleAPICalled',lambda event:result['consoleErrors'].append(event) if event.get('type')=='error' else None)
  cdp.on('Log.entryAdded',lambda event:result['consoleErrors'].append(event) if event.get('entry',{}).get('level')=='error' else None)
  loc('분석 Report').click();loc(r'열린 Report 0 / 생성된 세션 0',True).wait_for()
  def snapshot(iteration):
   cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(150)
   heap=diag('ManagedHeapSnapshot')
   cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(150)
   census=diag('AttachedCensusSnapshot') if variant=='capture' else ''
   values=[]
   for line in census.splitlines():
    kind,typ,count,alive=line.split('|')
    values.append({'kind':kind,'type':typ,'captured':int(count),'alive':int(alive)})
   totals={}
   for item in values:
    t=totals.setdefault(item['kind'],{'captured':0,'alive':0})
    t['captured']+=item['captured'];t['alive']+=item['alive']
   sample={'iteration':iteration,'managed':heap,'census':values,'totals':totals,'interop':frame.locator('body').evaluate("()=>({ids:Object.keys(document.interopErrors||{}).length,refs:Object.keys(document.jsObjRef||{}).length})")}
   result['samples'].append(sample);save();print('CENSUS109',mode,iteration,json.dumps(totals),flush=True)
  for i in range(40):
   tracked=i in (0,4,9,19,39)
   if tracked and variant=='capture':diag('BeginAttachedCensus')
   diag('BeginLifetimeObservation')
   try:assert diag('ProbeReportPhase',int(mode),640)
   finally:diag('EndLifetimeObservation')
   page.wait_for_timeout(250)
   if tracked:
    snapshot(i+1)
    if i==39:
     page.wait_for_timeout(10000);snapshot('idle-10000ms')
    if variant=='capture':diag('EndAttachedCensus')
  if variant=='capture':assert all(s['totals'].get('visual',{}).get('captured',0)>0 and s['totals'].get('property-storage',{}).get('captured',0)>0 for s in result['samples'])
  assert not result['errors'],result['errors']
  result['complete']=True;save();print('CENSUS109_MEASURED',mode,flush=True)
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
