from pathlib import Path
import json,re,os
from playwright.sync_api import sync_playwright,expect
D=Path('/tmp/mms109-popup');D.mkdir(exist_ok=True)
result={'trim':os.environ.get('TRIM'),'cases':[],'errors':[]}
def save():(D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
def mark(case,name):case.setdefault('passes',[]).append(name);save();print('POPUP109_PASS',case['width'],name,flush=True)
with sync_playwright() as p:
 browser=p.chromium.launch()
 for width in (1440,1050,520):
  page=browser.new_page(viewport={'width':width,'height':1100});page.set_default_timeout(30000)
  case={'width':width,'passes':[],'states':[]};result['cases'].append(case)
  page.on('pageerror',lambda e:result['errors'].append(str(e)))
  page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
  try:
   page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
   page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
   frame=page.frame_locator('#wasm-host iframe')
   def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
   loc('Report 열기 / 재사용').click();loc(r'전체 640 / 선택 0 / 제외 0',True).wait_for();loc('분석 갱신 완료').wait_for()
   session=page.context.new_cdp_session(page)
   frame_id=session.send('Page.getFrameTree')['frameTree']['childFrames'][0]['frame']['id']
   def ax():
    return [dict(role=n.get('role',{}).get('value'),name=n.get('name',{}).get('value'),value=n.get('value',{}).get('value'),ignored=n.get('ignored'),properties=n.get('properties',[]),backendDOMNodeId=n.get('backendDOMNodeId')) for n in session.send('Accessibility.getFullAXTree',{'frameId':frame_id})['nodes'] if n.get('role',{}).get('value') in ('combobox','listbox','option')]
   def snapshot(combo,stage):
    record={'stage':stage,'dom':combo.evaluate("""e=>{
      const id=e.getAttribute('aria-controls'), list=id&&document.getElementById(id);
      const opts=list?[...list.querySelectorAll('[role=option]')]:[];
      const f=document.activeElement;
      return {id:e.id,expanded:e.getAttribute('aria-expanded'),controls:id,description:e.getAttribute('aria-description'),text:e.innerText,active:e.getAttribute('aria-activedescendant'),
        listRole:list?.getAttribute('role'),listName:list?.getAttribute('aria-label'),
        options:opts.map(o=>({text:o.innerText.trim(),selected:o.getAttribute('aria-selected'),pos:o.getAttribute('aria-posinset'),size:o.getAttribute('aria-setsize'),id:o.id,focused:o.contains(f)})),
        focus:{id:f?.id,role:f?.getAttribute('role'),text:f?.innerText?.slice(0,100),focusVisible:f?.matches(':focus-visible'),outline:f&&getComputedStyle(f).outlineWidth}};
    }"""),'ax':ax()}
    case['states'].append(record);save();return record
   def popup(label,values,initial,final):
    combo=frame.get_by_role('combobox',name=label,exact=True).filter(visible=True).first
    expect(combo).to_have_attribute('aria-expanded','false')
    expect(combo).to_have_attribute('aria-description','현재 선택: '+initial)
    assert not combo.get_attribute('aria-controls')
    snapshot(combo,label+' closed')
    combo.click()
    expect(combo).to_have_attribute('aria-expanded','true')
    expect(combo).to_have_attribute('aria-controls',re.compile(r'.+'))
    record=snapshot(combo,label+' open')
    d=record['dom'];assert d['listRole']=='listbox' and d['listName']==label,d
    assert [o['text'] for o in d['options']]==values,d
    assert [o['text'] for o in d['options'] if o['selected']=='true']==[initial],d
    assert all(int(o['pos'])==i+1 and int(o['size'])==len(values) for i,o in enumerate(d['options'])),d
    visible=[n for n in record['ax'] if not n['ignored']]
    assert any(n['role']=='listbox' and n['name']==label for n in visible),visible
    for value in values:
     assert any(n['role']=='option' and n['name']==value for n in visible),visible
    mark(case,label+' actual popup ownership and AX listbox/options')
    page.keyboard.press('End');page.wait_for_timeout(100)
    focused=snapshot(combo,label+' keyboard End')
    assert any(o['focused'] and o['text']==final for o in focused['dom']['options']),focused['dom']
    page.keyboard.press('Enter');expect(combo).to_have_attribute('aria-expanded','false')
    expect(combo).to_have_attribute('aria-description','현재 선택: '+final)
    assert not combo.get_attribute('aria-controls')
    loc('분석 갱신 완료').wait_for()
    snapshot(combo,label+' committed')
    mark(case,label+' physical keyboard focus/selection/current value description')
    combo.click();expect(combo).to_have_attribute('aria-controls',re.compile(r'.+'))
    selected=snapshot(combo,label+' reopen')['dom']
    assert [o['text'] for o in selected['options'] if o['selected']=='true']==[final],selected
    page.keyboard.press('Home');page.keyboard.press('Escape')
    expect(combo).to_have_attribute('aria-expanded','false')
    expect(combo).to_have_attribute('aria-description','현재 선택: '+final)
    assert not combo.get_attribute('aria-controls')
    mark(case,label+' reopening selected state and Escape does not commit')
   popup('Lot 필터',['전체 Lot','LOT A','LOT B'],'전체 Lot','LOT B')
   popup('맵 조작 모드',['선택','이동','영역 확대'],'선택','영역 확대')
   loc('전체 닫기').click();loc(r'열린 Report 0 / 생성된 세션 0',True).wait_for()
   expect(frame.locator('[aria-label="Lot 필터"]')).to_have_count(0)
   case['missingDomIds']=frame.locator('body').evaluate("()=>Object.keys(document.interopErrors||{}).length")
   assert case['missingDomIds']==0,case
   mark(case,'Closed Report has no missing DOM lookups')
  finally:
   save()
   try:page.screenshot(path=str(D/f'last-{width}.png'))
   except Exception:pass
   page.close()
 browser.close()
assert not result['errors'],result['errors']
result['complete']=True;save();print('POPUP109_ALL_PASS',flush=True)
