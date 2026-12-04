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
        mark('individual CDU cards wrap and only limited containers are present')
        source = page.request.get('http://127.0.0.1:8766/mms/assets/code/web71/MmsWebLab/PreviewWorkspaceView.xaml').text()
        panel_source = page.request.get('http://127.0.0.1:8766/mms/assets/code/web71/Demo.Web.Controls/VirtualizingWrapPanel.cs').text()
        assert 'controls:VirtualizingWrapPanel' in source and 'PreviewRows' not in source
        assert 'VirtualizingWrapPanel : VirtualizingPanel, IScrollInfo' in panel_source
        assert 'recycler.Recycle(position, 1)' in panel_source
        status = frame.get_by_text(re.compile(r'검색 720 / 생성')).filter(visible=True).first
        def preview_counts():
            match = re.search(r'생성 ([0-9,]+) / 캐시 ([0-9,]+)', status.inner_text())
            assert match, status.inner_text()
            return tuple(int(value.replace(',', '')) for value in match.groups())
        initial = preview_counts()
        assert 0 < initial[0] < 100, initial
        for _ in range(3):
            exact('다음 페이지').click()
            page.wait_for_timeout(300)
            assert buttons.count() < 100, buttons.count()
        moved = preview_counts()
        assert moved[0] > initial[0] and moved[1] < 100, (initial, moved)
        exact('이전 페이지').click()
        page.wait_for_timeout(300)
        assert buttons.count() < 100
        mark('real per-item panel scrolls and creates only bounded visible maps')

        # 좁은 화면에서도 여섯 검색 컨트롤을 한 줄에 강제하지 않는다.
        page.set_viewport_size({'width': 1100, 'height': 1100})
        fields = ['LOT', 'DEVICE', 'STEP', 'EQUIP', 'VARIABLE', 'PPID']
        for field in fields:
            exact(field).first.wait_for()
        def search_boxes():
            return [exact(field).first.bounding_box() for field in fields]
        import time
        deadline = time.monotonic() + 10
        while True:
            search = search_boxes()
            host = page.locator('#wasm-host iframe').bounding_box()
            if all(search) and host and len({round(x['y']) for x in search}) > 1 and all(x['x'] >= host['x'] - 1 and x['x'] + x['width'] <= host['x'] + host['width'] + 1 for x in search):
                break
            if time.monotonic() >= deadline:
                raise AssertionError((search, host))
            page.wait_for_timeout(100)
        page.screenshot(path=str(D / 'preview-narrow.png'))
        mark('six search controls wrap within the iframe at a narrower viewport')
        page.set_viewport_size({'width': 1440, 'height': 1100})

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
        # 비활성 Report를 닫고 다시 선택해도 이미 열린 Report는 재생성되지 않는다.
        exact('Report 추가').click()
        wait(r'열린 Report 3 / 생성된 세션 2')
        exact('다른 탭 닫기').click()
        wait(r'열린 Report 1 / 생성된 세션 1')
        mark('close inactive and unrealized tabs without realizing them')
        exact('전체 닫기').click()
        wait(r'열린 Report 0 / 생성된 세션 0')
        mark('close all releases report sessions')
        page.locator('.side-nav [data-nav="contribution"]').click()
        assert page.locator('#wasm-host iframe').count() == 1
        mark('runtime preserved across page navigation')
        page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True).first.click()
        assert page.locator('#wasm-host iframe').count() == 1
        wait(r'열린 Report 0 / 생성된 세션 0')
        page.locator('#wasm-stop').click()
        assert page.locator('#wasm-host iframe').count() == 0
        mark('explicit stop removes runtime after navigation and releases iframe')
        page.goto('http://127.0.0.1:8766/#mirero-mms', wait_until='domcontentloaded')
        links = page.locator('a[href="./mms/"]')
        assert links.count() == 2
        for i in range(2):
            link = links.nth(i)
            assert link.get_attribute('class').split() == ['design-jump', 'resource-action']
            assert 'MMS 클라이언트 기술 설계·시연 보기' in link.inner_text()
        expected = page.locator('a[data-analytics-id="mirero-service-design"]').first
        keys = ['display', 'alignItems', 'gap', 'fontSize', 'fontWeight', 'color', 'textDecorationLine']
        def style(locator):
            return locator.evaluate('(el, keys) => Object.fromEntries(keys.map(k => [k, getComputedStyle(el)[k]]))', keys)
        assert style(links.first) == style(expected), (style(links.first), style(expected))
        mark('main link text, layout and computed style match existing project design link')
        assert not errors, errors
    finally:
        (D / 'quality-result.json').write_text(json.dumps({'passed': passed, 'errors': errors}, ensure_ascii=False, indent=2))
        try:
            page.screenshot(path=str(D / 'last.png'), timeout=5000)
        except Exception:
            pass
        b.close()
