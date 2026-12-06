from pathlib import Path
import json,os
from playwright.sync_api import sync_playwright
out=Path('/tmp/mms111-fault');out.mkdir(exist_ok=True)
result={'mode':os.environ['PROBE_MODE'],'cases':[],'pageerrors':[],'console_errors':[]}
try:
 with sync_playwright() as p:
  browser=p.chromium.launch()
  page=browser.new_page(viewport={'width':1440,'height':1100})
  page.on('pageerror',lambda e:result['pageerrors'].append(str(e)))
  page.on('console',lambda m:result['console_errors'].append(m.text) if m.type=='error' else None)
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=120000)
  frame=page.frame_locator('#wasm-host iframe')
  for direct in (False,True):
   value=frame.locator('body').evaluate("""async(e,d)=>{const x=await getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return await x.MmsWebLab.Browser.RuntimeDiagnostics.ProbeDeferredCloseFault(d)}""",direct)
   result['cases'].append({'direct':direct,'value':value})
   print('DEFERRED111_PROBE',direct,value,flush=True)
   expected=('False|False' if result['mode']=='baseline' else 'True|True')+'|1|1|True|True|True'
   assert value==expected,(direct,value,expected)
  assert not result['pageerrors'],result['pageerrors']
  assert all('MMS111_INJECTED_EXPORT' in e for e in result['console_errors']),result['console_errors']
  result['complete']=True
  browser.close()
finally:
 (out/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
