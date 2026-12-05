from pathlib import Path
import json,re,os,collections
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms104-dom-retention');D.mkdir(exist_ok=True)
variant=os.environ.get('VARIANT','unknown')
result={'variant':variant,'samples':[],'errors':[]}
def save():
 (D/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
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
  def registry():
   return {a:(b,c) for a,b,c in (line.split('|') for line in diag('DomRegistrationSnapshot').splitlines())}
  def dead(d):return {k for k,v in d.items() if v[0]=='dead'}
  cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
  click('분석 Report')
  loc('10000').scroll_into_view_if_needed();box=loc('10000').bounding_box();assert box
  page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
  frame.locator('.opensilver-popup').filter(visible=True).get_by_text('1000',exact=True).filter(visible=True).last.click()
  def collect():
   a=diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage');b=diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage')
   m={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
   return {'managedBeforeJS':int(a.split('|')[0]),'managedAfterJS':int(b.split('|')[0]),'js':m.get('JSHeapUsedSize'),'nodes':m.get('Nodes'),'listeners':m.get('JSEventListeners'),'documents':m.get('Documents')}
  def sample(label,before,active):
   stats=collect();d=registry();newdead=dead(d)-dead(before)
   classified=collections.Counter('|'.join(active.get(k,('unknown','unknown'))) for k in newdead)
   record={'label':label,**stats,'registered':len(d),'dead':len(dead(d)),'live':len(d)-len(dead(d)),'newDeadTypes':dict(classified),'newDeadIDs':sorted(newdead),'activeInnerTypes':dict(collections.Counter(v[0] for v in active.values() if v[1]=='inner'))}
   result['samples'].append(record);save();print('DOM104',json.dumps({k:v for k,v in record.items() if k!='newDeadIDs'}),flush=True)
   return d
  before=sample('baseline',{}, {})
  for i in range(20):
   click('Report 추가');wait(r'열린 Report 1 / 생성된 세션 0',True)
   frame.get_by_text(re.compile(r'^Report-\d+$')).filter(visible=True).first.click()
   wait(r'전체 1,?000 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
   active=registry()
   click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
   page.wait_for_timeout(250)
   before=sample(f'close-{i+1}',before,active)
  page.wait_for_timeout(6000);sample('idle-6000ms',before,{})
  assert not result['errors'],result['errors']
  if variant=='patched':
   assert all(s['dead']==result['samples'][0]['dead'] for s in result['samples']),[(s['label'],s['dead']) for s in result['samples']]
  else:
   assert result['samples'][-1]['dead']>result['samples'][0]['dead'],'baseline must independently reproduce'
  result['complete']=True
  print('DOM104_DIAGNOSTIC_PASS',variant,flush=True)
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
