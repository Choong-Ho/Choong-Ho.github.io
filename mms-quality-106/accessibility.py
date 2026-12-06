from pathlib import Path
import json,re,os
from playwright.sync_api import sync_playwright,expect
D=Path('/tmp/mms106-accessibility');D.mkdir(exist_ok=True)
result={'trim':os.environ.get('TRIM'),'cases':[],'errors':[]}
def save():(D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
def mark(case,label):case['passes'].append(label);save();print('ACCESS106_PASS',case['width'],label,flush=True)
with sync_playwright() as p:
 browser=p.chromium.launch()
 for width in (1440,1050,520):
  page=browser.new_page(viewport={'width':width,'height':1100});page.set_default_timeout(30000)
  case={'width':width,'passes':[]};result['cases'].append(case)
  page.on('pageerror',lambda e:result['errors'].append(str(e)))
  page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
  try:
   page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
   page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
   frame=page.frame_locator('#wasm-host iframe')
   def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
   def click(t):loc(t).click()
   click('Report 열기 / 재사용')
   loc(r'전체 640 / 선택 0 / 제외 0',True).wait_for(timeout=30000)
   loc('분석 갱신 완료').wait_for(timeout=30000)
   session=page.context.new_cdp_session(page)
   tree=session.send('Page.getFrameTree')['frameTree']
   children=tree.get('childFrames',[]);assert children
   def ax():
    return session.send('Accessibility.getFullAXTree',{'frameId':children[0]['frame']['id']})['nodes']
   names={'맵 확대':'button','맵 축소':'button','Lot 필터':'combobox','Die 필터':'combobox','맵 조작 모드':'combobox','맵 표시 모드':'combobox','보간 해상도':'combobox','표시 소수점':'combobox'}
   case['labels']={}
   actual=ax()
   for label,role in names.items():
    match=frame.locator('[aria-label='+json.dumps(label,ensure_ascii=False)+']').filter(visible=True)
    nodes=[{'role':n.get('role',{}).get('value'),'name':n.get('name',{}).get('value'),'ignored':n.get('ignored')} for n in actual if n.get('name',{}).get('value')==label]
    case['labels'][label]={'dom':match.count(),'ax':nodes}
   save()
   assert all(info['dom']>=1 and any(n['role']==names[label] and not n['ignored'] for n in info['ax']) for label,info in case['labels'].items()),case['labels']
   mark(case,'Eight names and semantic roles in actual browser accessibility tree')
   # Use physical clicks and native keyboard, not a fabricated DOM state.
   combo=frame.get_by_role('combobox',name='Lot 필터',exact=True).filter(visible=True).first
   expect(combo).to_have_attribute('aria-expanded','false')
   combo.click()
   expect(combo).to_have_attribute('aria-expanded','true')
   page.keyboard.press('Escape')
   expect(combo).to_have_attribute('aria-expanded','false')
   case['comboExpandedTransitions']=['false','true','false']
   mark(case,'Actual native ComboBox open and Escape update aria-expanded')
   # Focus from native keyboard traversal. Capture the actual focused element
   # (including OpenSilver's possible internal focus target).
   focus=[]
   for i in range(12):
    page.keyboard.press('Tab')
    info=frame.locator('body').evaluate("""()=>{const e=document.activeElement,s=getComputedStyle(e);return {name:e?.getAttribute('aria-label'),role:e?.getAttribute('role'),visible:e?.matches(':focus-visible'),outline:s.outlineStyle,width:s.outlineWidth}}""")
    focus.append(info)
    if info['name'] and info['visible'] and info['outline']=='solid' and info['width']=='2px':break
   case['focus']=focus;save()
   assert any(x['name'] and x['visible'] and x['outline']=='solid' and x['width']=='2px' for x in focus),focus
   mark(case,'Physical Tab reaches named control with visible 2px focus outline')
   # Thumbnail bindings: compare the currently realized C# names with actual
   # semantic children, not just the static XAML declaration.
   click('썸네일 보기')
   image=frame.locator('img[data-mms-a11y="image"][alt^="M-"]').filter(visible=True).first
   image.wait_for(timeout=30000)
   def bound():
    return frame.locator('body').evaluate("""()=>{
      const out=[];for(const img of document.querySelectorAll('img[data-mms-a11y="image"]')){
        if(!img.getClientRects().length)continue;
        const cell=img.closest('[aria-label^="M-"][role="group"]');
        if(!cell)continue;
        const button=cell.querySelector('[role="button"][aria-label^="원본 "]');
        if(button)out.push({name:cell.getAttribute('aria-label'),alt:img.getAttribute('alt'),button:button.getAttribute('aria-label'),id:cell.id});
      }return out;}""")
   initial=bound();case['initialBindings']=initial
   assert initial and all(x['name']==x['alt'] and x['button']=='원본 '+x['name'] for x in initial),initial
   assert len(initial)==frame.locator('img[data-mms-a11y="image"][alt^="M-"]').filter(visible=True).count(), 'Some realized images lack named group/button'
   # The first Job has 20 or more images. Use the existing native navigation
   # controls and allow virtualized cells to be rebound before reading names.
   # The native overlay is conditional on actual pointer/focus entry. Do not rely on the cursor left by the preceding page scroll.
   image.scroll_into_view_if_needed()
   image.hover()
   nav=frame.get_by_role('button',name='다음 썸네일',exact=True).filter(visible=True).first
   nav.wait_for()
   mark(case,'Pointer enters actual thumbnail viewport and exposes named navigation')
   for i in range(5):nav.click();page.wait_for_timeout(160)
   after=bound();case['afterBindings']=after;save()
   assert after and all(x['name']==x['alt'] and x['button']=='원본 '+x['name'] for x in after),after
   assert {x['name'] for x in after}!={x['name'] for x in initial},'Virtualized navigation did not change realized names'
   reused={x['id']:x['name'] for x in initial}
   case['reboundSameDomIds']=[x['id'] for x in after if x['id'] in reused and reused[x['id']]!=x['name']]
   mark(case,'Bound thumbnail group name, native image alt, original button name remain consistent during native navigation')
   case['hostGeometry']=page.evaluate("()=>({client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth})")
   case['frameGeometry']=frame.locator('body').evaluate("()=>({client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth})")
   assert case['hostGeometry']['client']==case['hostGeometry']['scroll'] and case['frameGeometry']['client']==case['frameGeometry']['scroll']
   mark(case,'No horizontal document overflow')
   page.screenshot(path=str(D/f'report-{width}.png'))
   # Whole close must remove actual report-owned DOM labels.
   click('전체 닫기')
   loc(r'열린 Report 0 / 생성된 세션 0',True).wait_for()
   expect(frame.locator('[aria-label="Lot 필터"]')).to_have_count(0)
   expect(frame.locator('img[data-mms-a11y="image"][alt^="M-"]')).to_have_count(0)
   case['missingDomIds']=frame.locator('body').evaluate("()=>Object.keys(document.interopErrors||{}).length")
   assert case['missingDomIds']==0,case['missingDomIds']
   mark(case,'Closed report removes accessible DOM nodes without missed DOM lookups')
  finally:
   save()
   try:page.screenshot(path=str(D/f'last-{width}.png'))
   except Exception:pass
   page.close()
 browser.close()
assert not result['errors'],result['errors']
result['complete']=True;save();print('ACCESS106_ALL_PASS',flush=True)
