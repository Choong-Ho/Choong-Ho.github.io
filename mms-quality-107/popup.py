from pathlib import Path
import json,re
from playwright.sync_api import sync_playwright,expect
D=Path('/tmp/mms107-popup');D.mkdir(exist_ok=True)
result={'cases':[],'errors':[]}
def save():(D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
with sync_playwright() as p:
 b=p.chromium.launch();page=b.new_page(viewport={'width':1440,'height':1100})
 page.on('pageerror',lambda e:result['errors'].append(str(e)))
 page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
 try:
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
  f=page.frame_locator('#wasm-host iframe')
  def loc(t,regex=False):return f.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
  loc('Report 열기 / 재사용').click();loc(r'전체 640 / 선택 0 / 제외 0',True).wait_for();loc('분석 갱신 완료').wait_for()
  session=page.context.new_cdp_session(page)
  frame_id=session.send('Page.getFrameTree')['frameTree']['childFrames'][0]['frame']['id']
  def snapshot(label,combo):
   return {'label':label,'combo':combo.evaluate("""e=>({id:e.id,role:e.getAttribute('role'),name:e.getAttribute('aria-label'),expanded:e.getAttribute('aria-expanded'),controls:e.getAttribute('aria-controls'),active:e.getAttribute('aria-activedescendant'),text:e.innerText,tabIndex:e.tabIndex,outer:e.outerHTML.slice(0,1800)})"""),
    'dom':f.locator('body').evaluate("""()=>{function meta(e){return {tag:e.tagName,id:e.id,cls:e.className,role:e.getAttribute('role'),name:e.getAttribute('aria-label'),selected:e.getAttribute('aria-selected'),tabIndex:e.tabIndex,text:(e.innerText||'').slice(0,100),children:e.children.length}};return {focus:meta(document.activeElement),popups:[...document.querySelectorAll('.opensilver-popup')].filter(e=>e.getClientRects().length&&e.offsetWidth>0&&e.offsetHeight>0&&getComputedStyle(e).visibility!=='hidden').map(e=>({root:meta(e),desc:[...e.querySelectorAll('*')].filter(c=>c.id||c.getAttribute('role')).slice(0,70).map(meta)}))}}"""),
    'ax':[{'name':n.get('name',{}).get('value'),'role':n.get('role',{}).get('value'),'ignored':n.get('ignored'),'properties':n.get('properties',[])} for n in session.send('Accessibility.getFullAXTree',{'frameId':frame_id})['nodes'] if n.get('role',{}).get('value') in ('combobox','listbox','option') or n.get('name',{}).get('value') in ('전체 Lot','LOT A','LOT B')]}
  for label in ('Lot 필터','맵 표시 모드'):
   combo=f.get_by_role('combobox',name=label,exact=True).filter(visible=True).first
   case={'name':label,'states':[]};result['cases'].append(case)
   case['states'].append(snapshot('closed',combo))
   combo.click();expect(combo).to_have_attribute('aria-expanded','true')
   case['states'].append(snapshot('opened',combo))
   page.keyboard.press('ArrowDown');page.wait_for_timeout(100)
   case['states'].append(snapshot('arrow-down',combo))
   page.keyboard.press('Enter');expect(combo).to_have_attribute('aria-expanded','false')
   loc('분석 갱신 완료').wait_for()
   case['states'].append(snapshot('committed',combo))
   print('POPUP107',label,json.dumps(case,ensure_ascii=False),flush=True);save()
  page.screenshot(path=str(D/'report.png'))
  assert not result['errors'],result['errors']
  result['complete']=True
 finally:
  save();b.close()
print('POPUP107_MEASURED',flush=True)
