from pathlib import Path
import json,re,csv,time,traceback
from playwright.sync_api import sync_playwright
D=Path('/tmp/csv90-evidence');D.mkdir(exist_ok=True)
result={'passed':[],'errors':[],'measurements':{},'source':'90 exact artifact SHA verified in workflow'}
def mark(s):result['passed'].append(s);print('PASS',s,flush=True)
with sync_playwright() as p:
    b=p.chromium.launch();page=b.new_page(viewport={'width':1440,'height':1100},accept_downloads=True);page.set_default_timeout(30000)
    page.on('pageerror',lambda e:result['errors'].append(str(e)))
    page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
    downloads=[];page.on('download',lambda d:downloads.append(d.suggested_filename))
    try:
        page.goto('http://127.0.0.1:8766/mms/',wait_until='domcontentloaded')
        nav=page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
        if not nav.count():page.locator('.side-nav details[data-group="lab"] > summary').click();nav=page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
        nav.first.click();frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False):loc(t,regex).wait_for(timeout=90000)
        def click(t):loc(t).click()
        def choose(current,target):
            loc(current).scroll_into_view_if_needed();box=loc(current).bounding_box();assert box,current
            page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
            frame.locator('.opensilver-popup').filter(visible=True).get_by_text(target,exact=True).filter(visible=True).last.click()
        def keys():return frame.locator('body').evaluate("()=>Object.keys(window).filter(k=>/^mms_[0-9a-f]{32}$/.test(k))")
        def until(f,desc,timeout=15):
            deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                if f():return
                page.wait_for_timeout(100)
            raise AssertionError(desc)
        wait(r'검색 720 / 생성',True);page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True)
        loc('M-0').click();loc('M-2').click(modifiers=['Control']);wait(r'전체 640 / 선택 2 / 제외 0',True)
        click('제외');wait('계측 데이터 제외');click('확인');wait(r'전체 640 / 선택 0 / 제외 2',True)
        loc('M-1').click();wait(r'전체 640 / 선택 1 / 제외 2',True)
        with page.expect_download(timeout=30000) as event:click('CSV 저장')
        d=event.value;d.save_as(D/'MMS_640.csv');assert d.suggested_filename=='MMS_Measurements.csv'
        with (D/'MMS_640.csv').open(newline='') as f:rows=list(csv.DictReader(f))
        assert len(rows)==640,len(rows);assert len({r['ID'] for r in rows})==640
        assert [r['ID'] for r in rows if r['Selected']=='1']==['1']
        assert {r['ID'] for r in rows if r['Excluded']=='1'}=={'0','2'}
        until(lambda:not keys(),'CSV JS buffer cleanup');mark('640-row actual download; unique IDs, exact selection/exclusion flags and JS buffer cleanup')
        result['measurements']['csv640_bytes']=(D/'MMS_640.csv').stat().st_size
        # Repeat the same export service instance after completion with a new selection snapshot.
        loc('M-3').click();wait(r'전체 640 / 선택 1 / 제외 2',True)
        with page.expect_download(timeout=30000) as event:click('CSV 저장')
        event.value.save_as(D/'MMS_640_repeat.csv')
        with (D/'MMS_640_repeat.csv').open(newline='') as f:repeat=list(csv.DictReader(f))
        assert len(repeat)==640
        assert [r['ID'] for r in repeat if r['Selected']=='1']==['3']
        assert {r['ID'] for r in repeat if r['Excluded']=='1'}=={'0','2'}
        until(lambda:not keys(),'repeated export cleanup');mark('repeated export on same report uses new snapshot and releases prior task')

        choose('10000','100000');click('Report 추가');click('Report-1');wait(r'전체 100,?000 / 선택 0 / 제외 0',True);wait(r'^n=100,000 · μ',True)
        click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
        start=time.monotonic()
        with page.expect_download(timeout=90000) as event:
            click('CSV 저장');until(lambda:bool(keys()),'CSV buffer starts');click('전체 선택');wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
        d=event.value;d.save_as(D/'MMS_100k.csv');result['measurements']['csv100k_seconds']=time.monotonic()-start
        with (D/'MMS_100k.csv').open(newline='') as f:rows=list(csv.DictReader(f))
        assert len(rows)==100000,len(rows);assert len({r['ID'] for r in rows})==100000;assert all(r['Selected']=='1' and r['Excluded']=='0' for r in rows)
        until(lambda:not keys(),'100k buffer cleanup');mark('100k actual CSV download preserves captured snapshot despite live deselection')
        result['measurements']['csv100k_bytes']=(D/'MMS_100k.csv').stat().st_size
        before=len(downloads);click('CSV 저장');until(lambda:bool(keys()),'cancel CSV buffer starts');click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        until(lambda:not keys(),'cancel buffer cleanup');page.wait_for_timeout(1500)
        assert len(downloads)==before,(before,downloads);mark('closing report cancels in-flight CSV and removes JS buffer without download')
        assert not result['errors'],result['errors']
        print('INDEPENDENT90_CSV_PASS',flush=True)
    except Exception as e:
        result['failure']=str(e);result['traceback']=traceback.format_exc();raise
    finally:
        result['downloads']=downloads
        (D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        print('CSV_RESULT',json.dumps(result,ensure_ascii=False),flush=True)
        try:page.screenshot(path=str(D/'last.png'),timeout=5000)
        except Exception:pass
        b.close()
