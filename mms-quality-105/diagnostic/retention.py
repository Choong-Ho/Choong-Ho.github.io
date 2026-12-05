from pathlib import Path
import json,re,os
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms105-retention');D.mkdir(exist_ok=True)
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
  def diag(method,*args):return frame.locator('body').evaluate("""async (e,a)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return await x.MmsWebLab.Browser.RuntimeDiagnostics[a[0]](...a.slice(1))}""",[method,*args])
  cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
  def sample(label):
   a=diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage');b=diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage')
   metrics={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
   d={'label':label,'managed':int(b.split('|')[0]),'js':metrics['JSHeapUsedSize'],'nodes':metrics['Nodes'],'listeners':metrics['JSEventListeners']}
   d.update({k:int(v) for k,v in (x.split('=') for x in diag('Registry105').split(';') if x)})
   result['samples'].append(d);save();print('REGISTRY105',json.dumps(d),flush=True)
  if mode=='real':
   click('분석 Report')
   loc('10000').scroll_into_view_if_needed();box=loc('10000').bounding_box();assert box
   page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
   frame.locator('.opensilver-popup').filter(visible=True).get_by_text('1000',exact=True).filter(visible=True).last.click()
   sample('baseline')
   for i in range(20):
    click('Report 추가');wait(r'열린 Report 1 / 생성된 세션 0',True)
    frame.get_by_text(re.compile(r'^Report-\d+$')).filter(visible=True).first.click()
    wait(r'전체 1,?000 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
    click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
    page.wait_for_timeout(250);sample(f'close-{i+1}')
  else:
   diag('BeginLifetimeObservation');sample('baseline')
   for stage in (0,1,2,3,4,5,6,7,8):
    for i in range(5):
     assert diag('ProbeReportPhase',stage,640)
     page.wait_for_timeout(250);sample(f'phase-{stage}-{i+1}')
   diag('EndLifetimeObservation')
  page.wait_for_timeout(6000);sample('idle-6000ms')
  assert not result['errors'],result['errors']
  result['complete']=True;print('REGISTRY105_PASS',mode,flush=True)
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
