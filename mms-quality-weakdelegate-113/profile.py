from pathlib import Path
import json,os
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms113-brush');D.mkdir(exist_ok=True)
r={'mode':os.environ['MODE'],'samples':[],'errors':[],'complete':False}
def save():(D/'result.json').write_text(json.dumps(r,indent=2,ensure_ascii=False))
with sync_playwright() as p:
 b=p.chromium.launch()
 page=b.new_page(viewport={'width':1440,'height':1100})
 page.on('pageerror',lambda e:r['errors'].append(str(e)))
 page.on('console',lambda m:r['errors'].append(m.text) if m.type=='error' else None)
 try:
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=120000)
  f=page.frame_locator('#wasm-host iframe')
  def diag(m,*args):return f.locator('body').evaluate("""async(e,p)=>{const x=await getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return await x.MmsWebLab.Browser.RuntimeDiagnostics[p[0]](...p.slice(1))}""",[m,*args])
  f.get_by_text('분석 Report',exact=True).filter(visible=True).first.click()
  def sample(label):
   v=diag('BrushCensus113').split('|')
   rec={'label':label,'managed':int(v[0]),'publishers':{}}
   for x in v[1:]:
    name,values=x.split(':');rec['publishers'][name]=dict(zip(['sealed','total','live','dead','disposed','unknown'],map(int,values.split(','))))
   r['samples'].append(rec);save();print('BRUSH113',json.dumps(rec),flush=True)
   return rec
  r['delegateEquality']=diag('DelegateEquality113');print('DELEGATE113',r['delegateEquality'],flush=True)
  sample('initial')
  assert diag('HoldBrushTargets113',32)==32
  held=sample('held')
  assert held['publishers']['Control']['live']==32,held
  diag('HoldBrushTargets113',0)
  for i in range(4):
   page.wait_for_timeout(250)
   released=sample('release'+str(i))
  assert released['publishers']['Control']['live']==0,released
  if r['mode']=='patched':assert released['publishers']['Control']['total']==0,released
  if r['mode']=='seal':assert diag('SealBrushPublishers113')==8
  sample('baseline')
  for i in range(20):
   diag('BeginLifetimeObservation')
   try:assert diag('ProbeReportPhase',8,640)
   finally:diag('EndLifetimeObservation')
   page.wait_for_timeout(100)
   if (i+1)%5==0:sample('close'+str(i+1))
  for i in range(3):
   page.wait_for_timeout(2000)
   sample('idle'+str(i+1))
  assert not r['errors'],r
  if r['mode']=='patched':
   assert all(v['disposed']==0 for v in r['samples'][-1]['publishers'].values()),r['samples'][-1]
  r['complete']=True
 finally:save();b.close()
