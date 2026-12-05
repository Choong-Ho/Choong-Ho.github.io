from pathlib import Path
import os,json,re,time
from playwright.sync_api import sync_playwright
mode=os.environ['MODE']
D=Path('/tmp/mms109-census');D.mkdir(exist_ok=True)
result={'mode':mode,'count':640,'samples':[],'errors':[]}
def save():(D/'result.json').write_text(json.dumps(result,indent=2))
with sync_playwright() as p:
 browser=p.chromium.launch()
 page=browser.new_page(viewport={'width':1440,'height':1100})
 page.on('pageerror',lambda e:result['errors'].append(str(e)))
 page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
 try:
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
  frame=page.frame_locator('#wasm-host iframe')
  def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
  def diag(method,*args):return frame.locator('body').evaluate("""async (e,params)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[params[0]](...params.slice(1))}""",[method,*args])
  cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
  loc('분석 Report').click();loc(r'열린 Report 0 / 생성된 세션 0',True).wait_for()
  def snapshot(iteration):
   cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(150)
   heap=diag('ManagedHeapSnapshot')
   cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(150)
   census=diag('AttachedCensusSnapshot')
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
  for i in range(20):
   tracked=i in (0,4,9,19)
   if tracked:diag('BeginAttachedCensus')
   diag('BeginLifetimeObservation')
   try:assert diag('ProbeReportPhase',int(mode),640)
   finally:diag('EndLifetimeObservation')
   page.wait_for_timeout(250)
   if tracked:
    snapshot(i+1)
    if i==19:
     page.wait_for_timeout(10000);snapshot('idle-10000ms')
    diag('EndAttachedCensus')
  assert all(s['totals'].get('visual',{}).get('captured',0)>0 and s['totals'].get('property-storage',{}).get('captured',0)>0 for s in result['samples'])
  assert not result['errors'],result['errors']
  result['complete']=True;save();print('CENSUS109_MEASURED',mode,flush=True)
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
