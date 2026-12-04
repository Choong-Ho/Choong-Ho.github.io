import re, json
from pathlib import Path
from playwright.sync_api import sync_playwright
D=Path('diagnostics')
passed=[]
errors=[]
def mark(name):
    passed.append(name)
    print('PASS',name,flush=True)
with sync_playwright() as p:
    b=p.chromium.launch()
    page=b.new_page(viewport={'width':1440,'height':1100})
    page.set_default_timeout(30000)
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('console',lambda m: errors.append(m.text) if m.type=='error' and 'Unhandled C#' in m.text else None)
    try:
        page.goto('http://127.0.0.1:8766/?lang=ko#mirero-mms',wait_until='domcontentloaded')
        link=page.locator('#mirero-mms a[href="./mms/"]')
        assert '기술 설계·시연 보기' in link.inner_text()
        page.locator('[data-language-option="en"]').click()
        assert 'View MMS client architecture & interactive demo' in link.inner_text()
        page.locator('[data-language-option="ko"]').click()
        link.click()
        page.locator('[data-page="contribution"]').wait_for(state='visible')
        assert page.locator('.mms-site-footer').count()==1
        assert page.locator('.mms-site-footer a[href="../#mirero-mms"]').count()==1
        mark('bilingual main navigation and detailed portfolio footer')
        nav=page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
        if nav.count()==0:
            page.locator('.side-nav details[data-group="lab"] > summary').click()
            nav=page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
        nav.first.click()
        frame=page.frame_locator('#wasm-host iframe')
        def exact(label):
            return frame.get_by_text(label,exact=True).filter(visible=True)
        def wait(pattern):
            frame.get_by_text(re.compile(pattern)).filter(visible=True).first.wait_for(timeout=90000)
        wait(r'검색 720 / 생성')
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for()
        assert 'date=' not in page.request.get('http://127.0.0.1:8766/mms/wasm/index.html').text()
        mark('stable boot resources and actual runtime-ready signal')
        exact('분석 Report').click()
        exact('Report 추가').click()
        exact('Report-1').click()
        wait(r'전체 10,?000 / 선택 0 / 제외 0')
        exact('전체 선택').click()
        wait(r'전체 10,?000 / 선택 10,?000 / 제외 0')
        exact('전체 선택').click()
        wait(r'전체 10,?000 / 선택 0 / 제외 0')
        mark('single select-all checkbox toggles whole report')
        exact('썸네일 보기').click()
        # A valid image, not M-0 (the deliberate missing-image fallback).
        exact('M-2').first.wait_for()
        assert exact('0').count()>0, 'default image delay must be zero'
        exact('M-2').first.locator('xpath=ancestor::div[contains(@class,"opensilver-border")][1]').get_by_text('원본',exact=True).click(timeout=45000)
        exact('현재 Job의 이미지 · 순환 탐색').wait_for()
        label=frame.get_by_text(re.compile(r'^\d[\d,]*/[\d,]+ · ')).filter(visible=True).first
        initial=label.inner_text()
        exact('다음').last.click()
        for _ in range(30):
            if label.inner_text()!=initial: break
            page.wait_for_timeout(100)
        assert label.inner_text()!=initial,(initial,label.inner_text())
        page.screenshot(path=str(D/'original-image.png'))
        exact('닫기').last.click()
        exact('현재 Job의 이미지 · 순환 탐색').wait_for(state='hidden')
        mark('original image viewer opens and advances within group')
        exact('전체 닫기').click()
        wait(r'열린 Report 0 / 생성된 세션 0')
        page.locator('#open-web-source').click()
        page.locator('#web-code-files .code-file').first.wait_for()
        files=page.locator('#web-code-files .code-file')
        assert files.count()>=90
        files.first.locator('summary').click()
        page.locator('.CodeMirror').wait_for()
        files.nth(1).locator('summary').click()
        page.locator('.CodeMirror').wait_for()
        assert page.locator('.CodeMirror').count()==1
        page.locator('.side-nav [data-nav="contribution"]').click()
        assert page.locator('.CodeMirror').count()==0
        mark('one on-demand source editor and release on navigation')
        assert not errors,errors
    finally:
        (D/'additional-result.json').write_text(json.dumps({'passed':passed,'errors':errors},ensure_ascii=False,indent=2))
        try: page.screenshot(path=str(D/'additional-last.png'),timeout=5000)
        except Exception: pass
        b.close()
