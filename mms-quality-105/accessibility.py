from pathlib import Path
import json,re,os
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms105-accessibility');D.mkdir(exist_ok=True)
result={'cases':[],'errors':[]}
def save():(D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
with sync_playwright() as p:
 browser=p.chromium.launch()
 for width in (1440,1050,520):
  page=browser.new_page(viewport={'width':width,'height':1100})
  case={'width':width};result['cases'].append(case)
  page.on('pageerror',lambda e:result['errors'].append(str(e)))
  page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
  try:
   page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
   page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
   frame=page.frame_locator('#wasm-host iframe')
   def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
   loc('Report 열기 / 재사용').click()
   loc(r'전체 640 / 선택 0 / 제외 0',True).wait_for(timeout=30000)
   loc('분석 갱신 완료').wait_for(timeout=30000)
   case['labels']={}
   for label in ['맵 확대','맵 축소','Lot 필터','Die 필터','맵 조작 모드']:
    match=frame.locator('[aria-label='+json.dumps(label,ensure_ascii=False)+']')
    case['labels'][label]={'dom':match.count(),'roles':match.evaluate_all("els=>els.map(e=>({tag:e.tagName,role:e.getAttribute('role'),tabIndex:e.tabIndex}))")}
   session=page.context.new_cdp_session(page)
   tree=session.send('Page.getFrameTree')['frameTree']
   children=tree.get('childFrames',[])
   assert children,'actual iframe frame tree unavailable'
   ax=session.send('Accessibility.getFullAXTree',{'frameId':children[0]['frame']['id']})['nodes']
   case['axNames']={}
   for label in case['labels']:
    nodes=[{'role':n.get('role',{}).get('value'),'name':n.get('name',{}).get('value'),'ignored':n.get('ignored')} for n in ax if n.get('name',{}).get('value')==label]
    case['axNames'][label]=nodes
   case['hostGeometry']=page.evaluate("()=>({client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth})")
   case['frameGeometry']=frame.locator('body').evaluate("()=>({client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,body:document.body.scrollWidth})")
   case['textStyles']=loc('분석 갱신 완료').evaluate("e=>{const s=getComputedStyle(e);return {color:s.color,font:s.fontFamily,size:s.fontSize}}")
   page.screenshot(path=str(D/f'report-{width}.png'))
   print('ACCESS105',json.dumps(case,ensure_ascii=False),flush=True)
   save()
  finally:
   save();page.close()
 browser.close()
assert not result['errors'],result['errors']
print('ACCESS105_MEASURED',flush=True)
