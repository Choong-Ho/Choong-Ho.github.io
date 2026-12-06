from pathlib import Path
import json,os
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms112-fault');D.mkdir(exist_ok=True)
r={'mode':os.environ['PROBE_MODE'],'pageerrors':[],'console_errors':[],'complete':False}
try:
 with sync_playwright() as p:
  browser=p.chromium.launch()
  page=browser.new_page(viewport={'width':1440,'height':1100})
  page.on('pageerror',lambda e:r['pageerrors'].append(str(e)))
  page.on('console',lambda m:r['console_errors'].append(m.text) if m.type=='error' else None)
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=120000)
  frame=page.frame_locator('#wasm-host iframe')
  value=frame.locator('body').evaluate("""async()=>{const x=await getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return await x.MmsWebLab.Browser.RuntimeDiagnostics.ProbeOwnedResources112()}""")
  r['value']=value
  print('OWNERS112_PROBE',value,flush=True)
  assert not r['pageerrors'] and not r['console_errors'],r
  if r['mode']=='candidate':
   assert value=='True|True|True|1|True|True|True|True|1|0|0',value
  else:
   # Baseline masks the rejection and detach faults; nested consumer sees
   # a null, not-yet-published shared Task. Preserve the actual result.
   fields=value.split('|')
   assert fields[:6]==['False','True','False','1','True','True'],value
   assert fields[7]=='False',value
  r['complete']=True
  browser.close()
finally:(D/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
