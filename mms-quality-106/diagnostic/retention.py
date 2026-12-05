from pathlib import Path
import json,re,os,collections
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms106-map-diagnostic');D.mkdir(exist_ok=True)
variant=os.environ['VARIANT']
result={'variant':variant,'cases':[],'errors':[]}
def save():(D/'result.json').write_text(json.dumps(result,indent=2))
def counts(d):return {'total':len(d),'dead':sum(v[0]=='dead' for v in d.values())}
def dead(d):return {k for k,v in d.items() if v[0]=='dead'}
with sync_playwright() as p:
 browser=p.chromium.launch()
 for mode in ('preview','report'):
  page=browser.new_page(viewport={'width':1440,'height':1100})
  page.on('pageerror',lambda e:result['errors'].append(str(e)))
  page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
  case={'mode':mode,'samples':[]};result['cases'].append(case)
  try:
   page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
   page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
   frame=page.frame_locator('#wasm-host iframe')
   def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
   def diag(method,*args):return frame.locator('body').evaluate("""async (e,a)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return await x.MmsWebLab.Browser.RuntimeDiagnostics[a[0]](...a.slice(1))}""",[method,*args])
   def registry(stage):
    return {a:tuple(rest) for a,*rest in (line.split('|') for line in diag('Registry106',stage).splitlines())}
   if mode=='report':
    loc('분석 Report').click()
    loc(re.compile(r'열린 Report 0 / 생성된 세션 0').pattern,True).wait_for(timeout=30000)
   cdp=page.context.new_cdp_session(page)
   def gc():
    diag('ManagedHeapSnapshot');cdp.send('HeapProfiler.collectGarbage');diag('ManagedHeapSnapshot')
   diag('BeginLifetimeObservation');gc()
   baseline=registry(3);case['baseline']=counts(baseline)
   previous=baseline
   for stage in (4,8):
    for i in range(5):
     assert diag('ProbeReportPhase',stage,640)
     before=registry(0);active=registry(1);detached=registry(2)
     page.wait_for_timeout(250);gc();after=registry(3)
     new=dead(after)-dead(previous)
     types=collections.Counter('|'.join(active.get(k,before.get(k,('unknown',)))) for k in new)
     activeLabels=sum(v[0]=='System.Windows.Controls.TextBlock' and v[2]=='Border' and v[3]=='Labels' for v in active.values())
     record={'stage':stage,'cycle':i+1,'before':counts(before),'active':counts(active),'detached':counts(detached),'after':counts(after),'newDead':len(new),'newDeadTypes':dict(types),'activeMapLabelTextBlocks':activeLabels}
     case['samples'].append(record);save();print('MAP106',mode,json.dumps(record),flush=True)
     previous=after
   diag('EndLifetimeObservation');page.wait_for_timeout(6000);gc()
   case['idle']=counts(registry(3))
   page.screenshot(path=str(D/f'{mode}.png'))
   if variant=='fixed':
    assert all(x['newDead']==0 for x in case['samples']),case
    assert case['idle']['dead']==case['baseline']['dead']
  finally:
   save();page.close()
 browser.close()
assert not result['errors'],result['errors']
if variant=='original':
 assert sum(x['newDead'] for case in result['cases'] for x in case['samples'])>0,'Original failure must reproduce'
result['complete']=True;save();print('MAP106_PASS',variant,flush=True)
