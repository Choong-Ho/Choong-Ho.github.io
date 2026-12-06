from pathlib import Path
import json,os,re
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms114-fault');D.mkdir(exist_ok=True)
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
  value=frame.locator('body').evaluate("""async()=>{const x=await getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return await x.MmsWebLab.Browser.RuntimeDiagnostics.Probe114()}""")
  r['value']=value
  print('FAULT114',value,flush=True)
  # Test the exact generated CSV publication script with real native Blob and URL.
  script=Path('/tmp/mms110/verification/csv114-publish.js').read_text()
  key=re.search(r'window\.(mms_[a-f0-9]+)',script).group(1)
  r['url']=page.evaluate("""({script,key})=>{
    const create=URL.createObjectURL,revoke=URL.revokeObjectURL,click=HTMLAnchorElement.prototype.click;
    const urls=[],revoked=[]; let caught='';
    window[key]=['ID,Lot\\r\\n1,2\\r\\n'];
    try {
      URL.createObjectURL=function(blob){const u=create.call(URL,blob);urls.push(u);return u};
      URL.revokeObjectURL=function(u){revoked.push(u);return revoke.call(URL,u)};
      HTMLAnchorElement.prototype.click=function(){throw Error('controlled-download-failure')};
      try{(0,eval)(script)}catch(e){caught=e.message}
      return {created:urls.length,revoked:revoked.length,caught};
    }finally{
      URL.createObjectURL=create;URL.revokeObjectURL=revoke;HTMLAnchorElement.prototype.click=click;
      for(const u of urls)revoke.call(URL,u);delete window[key];
    }
  }""",{'script':script,'key':key})
  print('URL114',json.dumps(r['url']),flush=True)
  baseline=r['mode']=='baseline'
  assert value==('True|1|False|False|1|0|0' if baseline else 'True|4|True|True|1|0|0'),value
  assert r['url']=={'created':1,'revoked':0 if baseline else 1,'caught':'controlled-download-failure'},r
  assert not r['pageerrors'],r
  if baseline:
   assert not r['console_errors'],r
  else:
   assert any('label-fault114' in x for x in r['console_errors']),r
   assert any('image-fault114' in x for x in r['console_errors']),r
  r['complete']=True
  browser.close()
finally:(D/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
