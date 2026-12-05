from pathlib import Path
import json,re,os,statistics
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms107-roots');D.mkdir(exist_ok=True)
mode=os.environ['MODE']
result={'mode':mode,'samples':[],'errors':[]}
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
  def wait(t,regex=False):loc(t,regex).wait_for(timeout=30000)
  def click(t):loc(t).click()
  def diag(method):return frame.locator('body').evaluate("""async (e,m)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[m]()}""",method)
  cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
  click('분석 Report')
  loc('10000').scroll_into_view_if_needed();box=loc('10000').bounding_box();assert box
  page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
  frame.locator('.opensilver-popup').filter(visible=True).get_by_text('1000',exact=True).filter(visible=True).last.click()
  result['runtime']=diag('RuntimeIdentity107')
  def sample(label):
   before=diag('RuntimeRoots107')
   first=int(diag('ManagedHeapSnapshot').split('|')[0])
   cdp.send('HeapProfiler.collectGarbage')
   # Allow runtime finalizer and JS wrapper notifications to cross the event loop.
   page.wait_for_timeout(100)
   second=int(diag('ManagedHeapSnapshot').split('|')[0])
   cdp.send('HeapProfiler.collectGarbage')
   page.wait_for_timeout(100)
   third=int(diag('ManagedHeapSnapshot').split('|')[0])
   metrics={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
   read=lambda s:{k:(int(v) if re.fullmatch(r'-?\d+',v) else v) for k,v in (x.split('=',1) for x in s.split(';') if x)}
   record={'label':label,'managedFirst':first,'managedSecond':second,'managedThird':third,
     'beforeRoots':read(before),'afterRoots':read(diag('RuntimeRoots107')),
     'js':metrics['JSHeapUsedSize'],'nodes':metrics['Nodes'],'listeners':metrics['JSEventListeners'],
     'interop':frame.locator('body').evaluate("()=>({ids:Object.keys(document.interopErrors||{}).length,refs:Object.keys(document.jsObjRef||{}).length})")}
   result['samples'].append(record);save()
   print('ROOTS107',mode,json.dumps(record),flush=True)
   return record
  sample('baseline')
  for i in range(40):
   if mode=='report':
    click('Report 추가');wait(r'열린 Report 1 / 생성된 세션 0',True)
    frame.get_by_text(re.compile(r'^Report-\d+$')).filter(visible=True).first.click()
    wait(r'전체 1,?000 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
    click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
   else:
    # No Report creation. Match elapsed loop and diagnostics, not app allocations.
    page.wait_for_timeout(1700)
   page.wait_for_timeout(250)
   # Sparse sampling distinguishes per-cycle measurement cost from report growth.
   if i in (0,4,9,19,29,39):sample(f'close-{i+1}')
  page.wait_for_timeout(10000);sample('idle-10000ms')
  assert not result['errors'],result['errors']
  result['complete']=True;save();print('ROOTS107_PASS',mode,flush=True)
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
