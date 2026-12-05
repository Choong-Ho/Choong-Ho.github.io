from pathlib import Path
import os,json,re,time
from playwright.sync_api import sync_playwright
mode=os.environ['MODE']
trim=os.environ['TRIM']
D=Path('/tmp/mms108-phase');D.mkdir(exist_ok=True)
result={'mode':mode,'trim':trim,'count':1000 if mode=='actual' else 640 if mode!='idle' else 0,'samples':[],'iterations':[],'errors':[]}
def save(): (D/'result.json').write_text(json.dumps(result,indent=2))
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
  def wait(t,regex=False):loc(t,regex).wait_for(timeout=30000)
  def click(t):loc(t).click()
  def diag(method,*args):return frame.locator('body').evaluate("""async (e,params)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[params[0]](...params.slice(1))}""",[method,*args])
  cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
  click('분석 Report')
  loc('10000').scroll_into_view_if_needed();box=loc('10000').bounding_box();assert box
  page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
  frame.locator('.opensilver-popup').filter(visible=True).get_by_text('1000',exact=True).filter(visible=True).last.click()
  wait(r'열린 Report 0 / 생성된 세션 0',True)
  def sample(label):
   first=diag('ManagedHeapSnapshot')
   cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(100)
   second=diag('ManagedHeapSnapshot')
   cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(100)
   third=diag('ManagedHeapSnapshot')
   metrics={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
   record={'label':label,'managedFirst':first,'managedSecond':second,'managedThird':third,
     'js':metrics['JSHeapUsedSize'],'nodes':metrics['Nodes'],'listeners':metrics['JSEventListeners'],
     'interop':frame.locator('body').evaluate("()=>({ids:Object.keys(document.interopErrors||{}).length,refs:Object.keys(document.jsObjRef||{}).length})")}
   result['samples'].append(record);save()
   print('PHASE108',mode,trim,json.dumps(record),flush=True)
  sample('baseline')
  for i in range(20):
   start=time.monotonic()
   if mode=='actual':
    click('Report 추가');wait(r'열린 Report 1 / 생성된 세션 0',True)
    frame.get_by_text(re.compile(r'^Report-\d+$')).filter(visible=True).first.click()
    wait(r'전체 1,?000 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
    click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
   elif mode=='idle':
    page.wait_for_timeout(1700)
   else:
    diag('BeginLifetimeObservation')
    try:
     assert diag('ProbeReportPhase',int(mode),640),mode
     if i in (0,19):
      result.setdefault('lifetime',[]).append({'iteration':i+1,'snapshot':diag('LifetimeSnapshot')})
    finally:
     diag('EndLifetimeObservation')
    wait(r'열린 Report 0 / 생성된 세션 0',True)
   page.wait_for_timeout(250)
   result['iterations'].append(round(time.monotonic()-start,4))
   if i in (0,4,9,19):sample(f'close-{i+1}')
  page.wait_for_timeout(10000);sample('idle-10000ms')
  assert not result['errors'],result['errors']
  result['complete']=True;save();print('PHASE108_PASS',mode,trim,flush=True)
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
