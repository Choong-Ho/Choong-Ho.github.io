from pathlib import Path
import json,re
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms102-input');D.mkdir(exist_ok=True)
result={'passes':[],'errors':[]}
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1440,'height':1100})
    page.on('pageerror',lambda e:result['errors'].append(str(e)))
    page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False):loc(t,regex).wait_for(timeout=20000)
        def click(t):loc(t).click()
        def selected(n):wait(r'전체 640 / 선택 '+str(n)+r' / 제외 0',True)
        def mark(t):
            result['passes'].append(t)
            print('INPUT102',t,flush=True)
            (D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        click('Report 열기 / 재사용');selected(0);wait('분석 갱신 완료')
        # Native image click uses the actual converter and focuses the list;
        # the title also occurs in Detail, hence require the original button.
        click('썸네일 보기')
        def card(id):
            return frame.locator('span.opensilver-inline').filter(has_text=re.compile('^M-'+str(id)+'$')).filter(visible=True).locator('xpath=../..').filter(has=frame.get_by_text('원본',exact=True)).first
        card(2).wait_for(timeout=30000)
        picture=card(2).locator('img').first
        picture.click();selected(1)
        page.keyboard.press('ArrowRight');selected(1)
        page.keyboard.press('Control+ArrowRight');selected(1)
        page.keyboard.press('Control+Space');selected(2)
        page.keyboard.press('Enter')
        original=frame.locator('[data-mms-original-window]')
        original.wait_for(timeout=30000)
        wait(r'^\d[\d,]*/[\d,]+ · .*#6 /',True)
        mark('ordinary ArrowRight selects; Ctrl+Right moves focus; Ctrl+Space toggles; Enter opens exact ID 6')
        frame.get_by_text('닫기',exact=True).filter(visible=True).last.click();original.wait_for(state='detached')
        # The second click deliberately establishes a fresh anchor.
        click('썸네일 보기')
        picture.click();selected(1)
        page.keyboard.press('Shift+ArrowRight');selected(2)
        page.keyboard.press('Shift+ArrowRight');selected(3)
        page.keyboard.press('Escape');selected(0)
        page.keyboard.press('Control+a');selected(320)
        page.keyboard.press('Escape');selected(0)
        mark('Shift extension, Escape clear and Ctrl+A selects only owning Job')
        # Separate pointer sequence from the preceding keyboard/rapid-click sequence.
        page.wait_for_timeout(900)
        # Pointer converter shares the same platform-neutral modifiers.
        picture.click();selected(1)
        card(4).locator('img').first.click(modifiers=['Control']);selected(2)
        card(6).locator('img').first.click(modifiers=['Shift']);selected(2)
        page.keyboard.press('Escape');selected(0)
        mark('actual thumbnail pointer Ctrl toggle and Shift range')
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        # Actual late-index navigation at the previously problematic viewport.
        page.set_viewport_size({'width':1050,'height':1100})
        for i in range(12):click('Report 추가')
        wait(r'열린 Report 12 / 생성된 세션 0',True)
        frame.get_by_text('Report-1',exact=True).filter(visible=True).last.click()
        wait('분석 갱신 완료')
        toolbar=loc('탭 이동').locator('xpath=../..')
        selected_title=toolbar.get_by_text('Report-1',exact=True).filter(visible=True).last
        selected_title.scroll_into_view_if_needed()
        box=selected_title.bounding_box();assert box
        page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
        popup=frame.locator('.opensilver-popup').filter(visible=True)
        target=popup.get_by_text('Report-12',exact=True).filter(visible=True).last
        popup.first.wait_for()
        bounds=popup.first.bounding_box();assert bounds
        page.mouse.move(bounds['x']+bounds['width']/2,bounds['y']+bounds['height']/2)
        page.mouse.wheel(0,1000)
        page.wait_for_timeout(250)
        target.scroll_into_view_if_needed()
        target.click(timeout=12000)
        wait(r'열린 Report 12 / 생성된 세션 2',True)
        wait('분석 갱신 완료')
        assert toolbar.get_by_text('Report-12',exact=True).filter(visible=True).count()>=1
        mark('physical last-item navigator reaches Report-12 at 1050px')
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        assert not result['errors'],result['errors']
        print('INPUT102_PASS',flush=True)
    finally:
        (D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        try:page.screenshot(path=str(D/'last.png'))
        except Exception:pass
        browser.close()
