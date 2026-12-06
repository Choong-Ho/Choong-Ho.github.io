from pathlib import Path
import json,os
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms116-fault');D.mkdir(exist_ok=True)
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
  value=frame.locator('body').evaluate("""async()=>{const x=await getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return await x.MmsWebLab.Browser.RuntimeDiagnostics.Probe116()}""")
  r['value']=value
  print('FAULT116',value,flush=True)
  a,b,c,d=value.split(';')
  if r['mode']=='candidate':
   assert a=='True|True|1|1|1|1',a
   assert b=='True|True|1|1|1|2|False',b
   assert c=='True|640|False|False',c
   assert d=='True|True|640|0|False',d
  else:
   assert a.split('|')[0]=='True' and a.split('|')[1]=='False',a
   assert b.split('|')[0]=='True' and b.split('|')[1]=='False',b
   assert c.split('|')[0]=='True' and c.split('|')[2]=='True',c
  assert not r['pageerrors'] and not r['console_errors'],r
  r['complete']=True
  browser.close()
finally:(D/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
