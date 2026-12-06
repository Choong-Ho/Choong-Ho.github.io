from playwright.sync_api import sync_playwright
from pathlib import Path
import json
D=Path('/tmp/inspect120');D.mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch()
 page=b.new_page(viewport={'width':1440,'height':1100})
 page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
 page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=120000)
 f=page.frame_locator('#wasm-host iframe')
 d=f.locator('body').evaluate("""()=>Array.from(document.querySelectorAll('input,textarea,[contenteditable]')).map(e=>({html:e.outerHTML.slice(0,1600),parent:e.parentElement.outerHTML.slice(0,2400),rect:e.getBoundingClientRect().toJSON(),name:e.getAttribute('aria-label'),value:e.value}))""")
 print('INPUTS',json.dumps(d,ensure_ascii=False),flush=True)
 (D/'dom.json').write_text(json.dumps(d,ensure_ascii=False,indent=2))
 (D/'ax.txt').write_text(f.locator('body').aria_snapshot())
 page.screenshot(path=str(D/'preview.png'))
 b.close()
