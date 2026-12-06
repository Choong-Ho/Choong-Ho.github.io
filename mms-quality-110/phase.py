from pathlib import Path
import json,re,os
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms110-phase');D.mkdir(exist_ok=True)
stage=int(os.environ['SUITE'].replace('phase',''))
result={'trim':os.environ.get('TRIM'),'stage':stage,'samples':[],'errors':[]}
def save():(D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
with sync_playwright() as p:
 browser=p.chromium.launch();page=browser.new_page(viewport={'width':1440,'height':1100})
 page.on('pageerror',lambda e:result['errors'].append(str(e)))
 page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
 try:
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
  f=page.frame_locator('#wasm-host iframe')
  def loc(t,regex=False):return f.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
  def diag(method,*args):return f.locator('body').evaluate("""async(e,params)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[params[0]](...params.slice(1))}""",[method,*args])
  # Count actual browser callback dispatches. Never change their arguments,
  # return flags, response, or error propagation.
  f.locator('body').evaluate("""()=>{
    window.__mms110Calls={};
    const original=document.eventCallback;
    document.eventCallback=function(id,args,sync,ret){
      const kind=args.length===1&&typeof args[0]==='string'?'oneString':
         args.length===3&&typeof args[0]==='string'&&typeof args[1]==='number'&&typeof args[2]==='number'?'resizeShape':'other';
      const key=id+'|'+kind+'|'+(ret===undefined?'default':ret)+'|'+sync;
      const info=window.__mms110Calls[key]??={count:0,nonNull:0};
      info.count++;
      const value=original.call(this,id,args,sync,ret);
      if(value!=null)info.nonNull++;
      return value;
    };
  }""")
  loc('분석 Report').click();loc(r'열린 Report 0 / 생성된 세션 0',True).wait_for()
  cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
  for i in range(60):
   diag('BeginLifetimeObservation')
   try:
    assert diag('ProbeReportPhase',stage,640)
    page.wait_for_timeout(250)
    if i in (0,4,9,19,39,59):
     cdp.send('HeapProfiler.collectGarbage');page.wait_for_timeout(100)
     managed=diag('ManagedHeapSnapshot')
     lifetime=diag('LifetimeSnapshot')
     interop=f.locator('body').evaluate("()=>({ids:Object.keys(document.interopErrors||{}).length,refs:Object.keys(document.jsObjRef||{}).length})")
     result['samples'].append({'iteration':i+1,'managed':managed,'lifetime':lifetime,'interop':interop})
     save()
   finally:diag('EndLifetimeObservation')
  page.wait_for_timeout(3000)
  result['calls']=f.locator('body').evaluate('()=>window.__mms110Calls')
  assert any('|oneString|false|true' in k and v['count']>=60 for k,v in result['calls'].items()),result['calls']
  assert any('|resizeShape|false|true' in k and v['count']>0 for k,v in result['calls'].items()),result['calls']
  assert all(v['nonNull']==0 for k,v in result['calls'].items() if '|false|true' in k),result['calls']
  assert all(s['interop']=={'ids':0,'refs':0} for s in result['samples']),result['samples']
  assert not result['errors'],result['errors']
  result['complete']=True;save();print('PHASE110_VOID_CALLBACK_PASS',stage,result['calls'],flush=True)
 finally:
  save()
  try:page.screenshot(path=str(D/'last.png'))
  except Exception:pass
  browser.close()
