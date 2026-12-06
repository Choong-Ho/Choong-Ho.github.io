from pathlib import Path
import json,os
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms118-fault');D.mkdir(exist_ok=True)
r={'mode':os.environ['PROBE_MODE'],'pageerrors':[],'console_errors':[],'complete':False}
try:
 with sync_playwright() as p:
  b=p.chromium.launch()
  page=b.new_page(viewport={'width':1440,'height':1100})
  page.on('pageerror',lambda e:r['pageerrors'].append(str(e)))
  page.on('console',lambda m:r['console_errors'].append(m.text) if m.type=='error' else None)
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=120000)
  f=page.frame_locator('#wasm-host iframe')
  v=f.locator('body').evaluate("""async()=>{const x=await getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return await x.MmsWebLab.Browser.RuntimeDiagnostics.Probe118()}""")
  r['value']=v
  print('FAULT118',v,flush=True)
  assert v==('True|False|False|0|0|0|False|False;True|False|False;baseline' if r['mode']=='baseline' else 'True|True|True|1|1|1|True|True;True|True|True;True|True|0|True'),v
  assert not r['pageerrors'],r
  assert [x for x in r['console_errors'] if not (x.startswith('   at ') or x=='--- End of stack trace from previous location ---')]==['System.InvalidOperationException: publication118'],r
  r['complete']=True
  b.close()
finally:(D/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
