from playwright.sync_api import sync_playwright
from pathlib import Path
import re,time,json
D=Path('diagnostics')
errors=[]
with sync_playwright() as p:
    b=p.chromium.launch()
    page=b.new_page(viewport={'width':1440,'height':1100})
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:errors.append(m.text) if m.type=='error' and 'Unhandled C#' in m.text else None)
    page.set_default_timeout(30000)
    def loc(t,regex=False):
        return page.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
    def wait(t,regex=False):
        loc(t,regex).wait_for(timeout=90000)
    def click(t):
        loc(t).click()
    try:
        start=time.monotonic()
        page.goto('http://127.0.0.1:8765/mms/wasm/',wait_until='domcontentloaded')
        wait('MMS | C# · XAML Web Technical Lab')
        wait(r'검색 720 / 생성',True)
        print('BOOT_SECONDS',time.monotonic()-start,flush=True)
        wait(r'보간 [1-9][0-9,]* / 색상 [1-9][0-9,]*',True)
        page.screenshot(path=str(D/'preview.png'))
        click('Report 열기 / 재사용')
        wait(r'전체 640 / 선택 0 / 제외 0',True)
        click('전체 선택')
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        click('전체 선택')
        wait(r'전체 640 / 선택 0 / 제외 0',True)
        page.screenshot(path=str(D/'report.png'))
        # Restore the original confirmation contract, including cancellation.
        click('전체 선택')
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        click('선택 제외')
        wait('계측 데이터 제외')
        click('취소')
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        click('선택 제외')
        wait('계측 데이터 제외')
        click('확인')
        wait(r'전체 640 / 선택 0 / 제외 640',True)
        click('제외 복원')
        wait(r'전체 640 / 선택 0 / 제외 0',True)
        print('CONFIRMATION_PASS',flush=True)
        # 기존 640건 선택 상태를 보존하며 별도 대형 탭을 지연 등록한다.
        click('전체 선택')
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        combo=loc('10000').bounding_box()
        assert combo, 'size selector not visible'
        page.mouse.click(combo['x']+combo['width']/2,combo['y']+combo['height']/2)
        click('100000')
        click('Report 추가')
        wait('Report-1')
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        start=time.monotonic()
        click('Report-1')
        wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
        print('REPORT100K_SECONDS',time.monotonic()-start,flush=True)
        page.screenshot(path=str(D/'report100k.png'))
        click('CDU-1')
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        click('Report-1')
        wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
        # Actual visible tab header close button (not the toolbar command).
        close=page.get_by_text('×',exact=True).filter(visible=True)
        assert close.count()>=2, 'individual tab header close buttons absent'
        close.last.click()
        wait(r'열린 Report 1',True)
        click('전체 닫기')
        wait(r'열린 Report 0',True)
        assert not errors,errors
        print('BROWSER_SMOKE_PASS',flush=True)
    finally:
        (D/'errors.json').write_text(json.dumps(errors))
        page.screenshot(path=str(D/'last.png'),timeout=10000)
        b.close()
