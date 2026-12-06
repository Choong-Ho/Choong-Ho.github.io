from pathlib import Path
from playwright.sync_api import sync_playwright
import re, json
D=Path('/tmp/cdu-r2');D.mkdir(parents=True,exist_ok=True)
passed=[];errors=[]
def mark(s):passed.append(s);print('PASS',s,flush=True)
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1440,'height':1100})
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda e:errors.append(e.text) if e.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8765/mms/#lab-page',wait_until='domcontentloaded')
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t):return frame.get_by_text(t,exact=True).filter(visible=True).first
        def count(n):frame.get_by_text(re.compile('^검색 '+f'{n:,}'+' / 생성')).filter(visible=True).first.wait_for(timeout=90000)
        count(720)
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        checks=frame.get_by_text('전체 선택',exact=True).filter(visible=True)
        assert checks.count()==6,checks.count()
        mark('six actual bulk selection labels')
        # Compare actual glyph and control clip, rather than assuming an element's DOM bounding box is fully visible.
        def geometry(text):
            return frame.get_by_text(text,exact=True).filter(visible=True).evaluate_all(r"""nodes=>nodes.map(x=>{const rect=x.getBoundingClientRect();let a=x.parentElement;while(a&&!a.style.clip)a=a.parentElement;if(!a)return null;const b=a.getBoundingClientRect(),v=a.style.clip.match(/-?[\d.]+px/g)?.map(parseFloat);return v?.length===4?{top:rect.top-b.top,bottom:rect.bottom-b.top,limitTop:v[0],limitBottom:v[2]}:null}).filter(Boolean)""")
        loc('CDU 미리보기').scroll_into_view_if_needed()
        g=geometry('Report 열기 / 재사용')
        assert g and all(x['top']>=x['limitTop']-1 and x['bottom']<=x['limitBottom']+1 for x in g),g
        (D/'preview-geometry.json').write_text(json.dumps(g,indent=2))
        page.screenshot(path=str(D/'preview.png'))
        mark('actual preview card button glyph fits clipping bounds')
        loc('LOT-1').click();loc('검색').click();count(660)
        loc('LOT-1').click();loc('검색').click();count(720)
        mark('row click independently toggles filter')
        loc('전체 선택').click();loc('검색').click();count(0)
        loc('전체 선택').click();loc('검색').click();count(720)
        mark('XAML bulk selection toggles all 720 previews')
        def titles():
            return frame.get_by_text(re.compile(r'^LOT-\d+ / CD-\d+ / CDU-\d+$')).filter(visible=True).evaluate_all(r"""nodes=>nodes.map(x=>{const box=x.getBoundingClientRect();let p=x.parentElement;while(p&&(!p.style.clip||p.getBoundingClientRect().width<200))p=p.parentElement;const clip=p?.getBoundingClientRect();return {text:x.textContent,box,clip}}).filter(x=>x.clip&&x.box.height>0&&x.box.top>=x.clip.top-1&&x.box.bottom<=x.clip.bottom+1).sort((a,b)=>a.box.top-b.box.top||a.box.left-b.box.left).map(x=>x.text)""")
        before=titles();assert before
        loc('다음 페이지').click()
        for _ in range(60):
            after=titles()
            if after and after[0]!=before[0]:break
            page.wait_for_timeout(100)
        else:raise AssertionError(('page movement',before,after))
        loc('이전 페이지').click()
        for _ in range(60):
            restored=titles()
            if restored and restored[0]==before[0]:break
            page.wait_for_timeout(100)
        else:raise AssertionError(('page restore',before,restored))
        (D/'pages.json').write_text(json.dumps({'before':before,'after':after,'restored':restored},ensure_ascii=False,indent=2))
        mark('XAML page actions change and restore actual preview IDs')
        preview=frame.locator('img[alt="LOT-1 / CD-1 / CDU-1"]').filter(visible=True).first
        preview.wait_for(timeout=30000);preview.dblclick()
        frame.get_by_text(re.compile('전체 640 / 선택 0 / 제외 0')).filter(visible=True).first.wait_for(timeout=90000)
        mark('double click opens actual report')
        loc('썸네일 보기').click()
        loc('원본').wait_for(timeout=30000)
        g=geometry('원본')
        assert g and all(x['top']>=x['limitTop']-1 and x['bottom']<=x['limitBottom']+1 for x in g),g
        (D/'thumbnail-geometry.json').write_text(json.dumps(g,indent=2))
        page.screenshot(path=str(D/'thumbnail.png'))
        mark('actual thumbnail action glyph fits clipping bounds')
        loc('전체 닫기').click()
        frame.get_by_text(re.compile('열린 Report 0 / 생성된 세션 0')).filter(visible=True).first.wait_for(timeout=30000)
        assert not errors,errors
        mark('report disposed without browser errors')
    finally:
        (D/'result.json').write_text(json.dumps({'passed':passed,'errors':errors},ensure_ascii=False,indent=2))
        page.screenshot(path=str(D/'last.png'))
        browser.close()
