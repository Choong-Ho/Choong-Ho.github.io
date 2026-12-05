from pathlib import Path
import json,re
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms106-accessibility');D.mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch();page=b.new_page(viewport={'width':1440,'height':1100})
 page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
 page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
 f=page.frame_locator('#wasm-host iframe')
 def loc(t,regex=False):return f.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
 loc('Report 열기 / 재사용').click();loc(r'전체 640 / 선택 0 / 제외 0',True).wait_for();loc('분석 갱신 완료').wait_for()
 loc('썸네일 보기').click()
 f.locator('img[data-mms-a11y="image"][alt^="M-"]').filter(visible=True).first.wait_for()
 page.wait_for_timeout(300)
 data=f.locator('body').evaluate("""()=>({
 images:[...document.querySelectorAll('img[data-mms-a11y="image"]')].slice(0,3).map(img=>{let parents=[],e=img;for(let i=0;e&&i<12;i++,e=e.parentElement)parents.push({tag:e.tagName,id:e.id,cls:e.getAttribute('class'),role:e.getAttribute('role'),name:e.getAttribute('aria-label'),alt:e.getAttribute('alt'),children:e.children.length,text:(e.innerText||'').slice(0,100),names:[...e.querySelectorAll('[data-mms-a11y]')].slice(0,8).map(c=>[c.tagName,c.getAttribute('role'),c.getAttribute('aria-label'),c.getAttribute('alt')])});return parents}),
 names:[...document.querySelectorAll('[data-mms-a11y]')].reduce((a,e)=>{let k=[e.getAttribute('role'),e.getAttribute('aria-label'),e.getAttribute('alt')].join('|');a[k]=(a[k]||0)+1;return a},{}),
 missing:Object.keys(document.interopErrors||{}).length})""")
 (D/'result.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
 print('THUMB106',json.dumps(data,ensure_ascii=False),flush=True)
 page.screenshot(path=str(D/'report.png'));b.close()
