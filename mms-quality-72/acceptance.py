from playwright.sync_api import sync_playwright
from pathlib import Path
import re, json
D = Path('diagnostics')
errors = []
passed = []
def mark(name):
    passed.append(name)
    print('PASS', name, flush=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={'width': 1440, 'height': 1100})
    page.set_default_timeout(45000)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' and 'Unhandled C#' in m.text else None)
    try:
        page.goto('http://127.0.0.1:8766/mms/', wait_until='domcontentloaded')
        page.locator('[data-page="contribution"]').wait_for(state='visible')
        assert page.locator('#wasm-host iframe').count() == 0
        nav = page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
        if nav.count() == 0:
            page.locator('.side-nav details[data-group="lab"] > summary').click()
            nav = page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
        nav.first.click()
        frame = page.frame_locator('#wasm-host iframe')
        def exact(label):
            return frame.get_by_text(label, exact=True).filter(visible=True)
        def wait(pattern):
            frame.get_by_text(re.compile(pattern)).filter(visible=True).first.wait_for(timeout=90000)
        exact('MMS | C# · XAML Web Technical Lab').wait_for(timeout=90000)
        wait(r'검색 720 / 생성')
        page.screenshot(path=str(D / 'preview.png'))
        buttons = exact('Report 열기 / 재사용')
        assert buttons.count() < 100, buttons.count()
        boxes = [buttons.nth(i).bounding_box() for i in range(min(buttons.count(), 20))]
        assert len({round(x['y']) for x in boxes if x}) > 1, boxes
        mark('CDU rows wrap and only limited containers are present')
        exact('분석 Report').click()
        exact('Report 추가').click()
        wait(r'열린 Report 1 / 생성된 세션 0')
        assert frame.get_by_text(re.compile(r'^전체 [0-9,]+ / 선택')).filter(visible=True).count() == 0
        mark('first report add does not instantiate or select')
        exact('Report-1').click()
        wait(r'열린 Report 1 / 생성된 세션 1')
        wait(r'전체 10,?000 / 선택 0 / 제외 0')
        exact('Report 추가').click()
        wait(r'열린 Report 2 / 생성된 세션 1')
        wait(r'전체 10,?000 / 선택 0 / 제외 0')
        mark('second add preserves active report and does not construct another session')
        exact('Report-2').click()
        wait(r'열린 Report 2 / 생성된 세션 2')
        exact('Report-1').click()
        wait(r'열린 Report 2 / 생성된 세션 2')
        mark('explicit selection realizes once; reselection does not construct a new session')
        page.screenshot(path=str(D / 'report.png'))
        exact('전체 닫기').click()
        wait(r'열린 Report 0 / 생성된 세션 0')
        mark('close all releases report sessions')
        page.locator('.side-nav [data-nav="contribution"]').click()
        assert page.locator('#wasm-host iframe').count() == 1
        mark('runtime preserved across page navigation')
        page.goto('http://127.0.0.1:8766/#mirero-mms', wait_until='domcontentloaded')
        links = page.locator('a[href="./mms/"]')
        assert links.count() == 2
        for i in range(2):
            assert 'design-jump' in links.nth(i).get_attribute('class').split()
        mark('main link uses existing project design class')
        assert not errors, errors
    finally:
        (D / 'quality-result.json').write_text(json.dumps({'passed': passed, 'errors': errors}, ensure_ascii=False, indent=2))
        try:
            page.screenshot(path=str(D / 'last.png'), timeout=5000)
        except Exception:
            pass
        b.close()
