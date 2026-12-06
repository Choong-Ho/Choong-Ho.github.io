from pathlib import Path
import json,re
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms120-acceptance');D.mkdir(exist_ok=True)
r={'checks':[],'errors':[],'complete':False}
try:
 with sync_playwright() as p:
  b=p.chromium.launch()
  page=b.new_page(viewport={'width':1440,'height':1100})
  page.on('pageerror',lambda e:r['errors'].append(str(e)))
  page.on('console',lambda m:r['errors'].append(m.text) if m.type=='error' else None)
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=120000)
  f=page.frame_locator('#wasm-host iframe')
  for name in ['CDU 색상 범위 최소','CDU 색상 범위 최대']:
   loc=f.get_by_role('textbox',name=name,exact=True)
   loc.wait_for(timeout=30000)
   assert loc.evaluate("e=>e.tagName==='INPUT'||e.tagName==='TEXTAREA'"),name
   r['checks'].append(name)
  fields=f.locator('[data-mms-a11y="input"]')
  assert fields.count()==8,fields.count()
  names=fields.evaluate_all("es=>es.map(e=>e.getAttribute('aria-label'))")
  assert len(set(names))==8 and all(names),names
  r['input_names']=names
  r['checks'].append('6 named search inputs plus two range inputs')
  minimum=f.get_by_role('textbox',name='CDU 색상 범위 최소',exact=True)
  assert minimum.input_value()
  minimum.fill('25')
  minimum.press('Tab')
  assert minimum.input_value()=='25'
  r['checks'].append('native value and keyboard editing')
  page.screenshot(path=str(D/'preview1440.png'),full_page=True)
  f.get_by_text('분석 Report',exact=True).filter(visible=True).first.click()
  for _ in range(12):
   f.get_by_text('Report 추가',exact=True).click()
  f.get_by_text('Report 추가',exact=True).click()
  f.get_by_text(re.compile(r'열린 Report 12 .*Report는 최대 12개까지')).wait_for()
  assert not r['errors'],r
  r['checks'].append('13th tab admission is normal status, not exception')
  f.get_by_text('전체 닫기',exact=True).click()
  f.get_by_text(re.compile(r'열린 Report 0 / 생성된 세션 0')).wait_for()
  f.get_by_text('CDU 검색 및 미리보기',exact=True).filter(visible=True).first.click()
  f.get_by_text('Report 열기 / 재사용',exact=True).filter(visible=True).first.click()
  f.get_by_text('분석 갱신 완료',exact=True).wait_for(timeout=90000)
  f.get_by_text('공통 Dialog로 표시 옵션 변경',exact=True).filter(visible=True).first.click()
  for name in ['Dialog 색상 범위 최소','Dialog 색상 범위 최대']:
   loc=f.get_by_role('textbox',name=name,exact=True)
   loc.wait_for(timeout=30000)
   assert loc.input_value()
   r['checks'].append(name)
  page.screenshot(path=str(D/'options1440.png'),full_page=True)
  f.get_by_text('취소',exact=True).filter(visible=True).last.click()
  page.set_viewport_size({'width':1050,'height':1000})
  page.wait_for_timeout(800)
  page.screenshot(path=str(D/'report1050.png'),full_page=True)
  assert not r['errors'],r
  r['complete']=True
  b.close()
finally:
 (D/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
 print('ACCEPTANCE120',r,flush=True)
