from pathlib import Path
import json,re,os
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms106-interop');D.mkdir(exist_ok=True)
result={'revision':os.environ['REVISION'],'samples':[],'errors':[]}
def save():(D/'result.json').write_text(json.dumps(result,indent=2))
with sync_playwright() as p:
 browser=p.chromium.launch();page=browser.new_page(viewport={'width':1440,'height':1100})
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
  def sample(label):
   diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage')
   managed=int(diag('ManagedHeapSnapshot').split('|')[0]);cdp.send('HeapProfiler.collectGarbage')
   metrics={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
   d=frame.locator('body').evaluate("""()=>({missingDomIds:Object.keys(document.interopErrors||{}).length,missingDomCalls:Object.values(document.interopErrors||{}).reduce((a,b)=>a+b,0),jsRefCount:Object.keys(document.jsObjRef||{}).length,jsRefTypes:Object.values(document.jsObjRef||{}).reduce((a,x)=>{const k=x===null?'null':typeof x;a[k]=(a[k]||0)+1;return a},{}),a11yNodes:document.querySelectorAll('[data-mms-a11y]').length,reportNames:document.querySelectorAll('[aria-label="Lot 필터"]').length})""")
   record={'label':label,'managed':managed,'js':metrics['JSHeapUsedSize'],'nodes':metrics['Nodes'],'listeners':metrics['JSEventListeners'],**d}
   result['samples'].append(record);save();print('INTEROP106',json.dumps(record),flush=True)
   return record
  click('분석 Report')
  loc('10000').scroll_into_view_if_needed();box=loc('10000').bounding_box();assert box
  page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
  frame.locator('.opensilver-popup').filter(visible=True).get_by_text('1000',exact=True).filter(visible=True).last.click()
  base=sample('baseline')
  for i in range(20):
   click('Report 추가');wait(r'열린 Report 1 / 생성된 세션 0',True)
   frame.get_by_text(re.compile(r'^Report-\d+$')).filter(visible=True).first.click()
   wait(r'전체 1,?000 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
   if i in (0,19):sample(f'active-{i+1}')
   click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
   page.wait_for_timeout(250);sample(f'close-{i+1}')
  page.wait_for_timeout(6000);end=sample('idle-6000ms')
  assert not result['errors'],result['errors']
  if os.environ['REVISION']=='r2':
   assert all(s['missingDomIds']==base['missingDomIds'] and s['missingDomCalls']==base['missingDomCalls'] for s in result['samples']),result['samples']
   assert all(s['reportNames']==0 and s['a11yNodes']==base['a11yNodes'] for s in result['samples'] if s['label'].startswith('close-') or s['label'].startswith('idle')),result['samples']
   assert all(s['reportNames']>=1 for s in result['samples'] if s['label'].startswith('active-')),result['samples']
  result['complete']=True;save();print('INTEROP106_PASS',flush=True)
 finally:
  save();page.screenshot(path=str(D/'last.png'));browser.close()
