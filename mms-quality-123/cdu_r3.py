from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import re,json
D=Path('/tmp/cdu-r2-final');D.mkdir(exist_ok=True)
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
        def count(n):frame.get_by_text(re.compile('^검색 '+f'{n:,}'+' / 생성')).filter(visible=True).first.wait_for(timeout=45000)
        count(720)
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        checks=frame.get_by_text('전체 선택',exact=True).filter(visible=True)
        assert checks.count()==6,checks.count()
        mark('six actual bulk selection labels')
        def enabled(name, expected=True):
            element=frame.locator('[aria-label="'+name+'"]').filter(visible=True).first
            expect(element).to_have_attribute('aria-disabled', 'false' if expected else 'true',timeout=10000)
        enabled('CDU 이전 페이지',False)
        enabled('CDU 다음 페이지')
        mark('first page has only meaningful navigation')

        # Realized overscan nodes may be outside the scroll viewport. Test each complete card in view,
        # and independently require the first action to be completely painted and hit-testable.
        def measure(text):
            action=loc(text)
            action.scroll_into_view_if_needed()
            data=action.evaluate(r"""e=>{
                const r=document.createRange();r.selectNodeContents(e);
                const b=r.getBoundingClientRect();const clips=[];
                for(let a=e;a;a=a.parentElement){
                    const c=a.getBoundingClientRect(),s=getComputedStyle(a),v=a.style.clip.match(/-?[\d.]+px/g)?.map(parseFloat);
                    if(v?.length===4)clips.push({left:c.left+v[3],right:c.left+v[1],top:c.top+v[0],bottom:c.top+v[2]});
                    if(['hidden','clip','auto','scroll'].includes(s.overflowX)||['hidden','clip','auto','scroll'].includes(s.overflowY))clips.push({left:c.left,right:c.right,top:c.top,bottom:c.bottom});
                }
                const hit=document.elementFromPoint((b.left+b.right)/2,(b.top+b.bottom)/2);
                const fit=b.width>0&&b.height>0&&clips.every(c=>b.left>=c.left-1&&b.right<=c.right+1&&b.top>=c.top-1&&b.bottom<=c.bottom+1);
                return {text:e.textContent,rect:{left:b.left,right:b.right,top:b.top,bottom:b.bottom},clips,fit,hit:!!hit&&(hit===e||e.contains(hit)||hit.contains(e))};
            }""")
            assert data['fit'] and data['hit'],data
            action.click(trial=True,timeout=5000)
            return data
        g=measure('Report 열기 / 재사용')
        (D/'preview-geometry.json').write_text(json.dumps(g,indent=2))
        page.screenshot(path=str(D/'preview.png'))
        mark('actual preview action glyph fits all ancestor clip bounds and hit test')
        loc('LOT-1').click();loc('검색').click();count(660)
        loc('LOT-1').click();loc('검색').click();count(720)
        mark('actual row selection toggles filter without checkbox')
        loc('전체 선택').click();loc('검색').click();count(0)
        enabled('CDU 이전 페이지',False);enabled('CDU 다음 페이지',False)
        loc('전체 선택').click();loc('검색').click();count(720)
        mark('XAML bulk selection toggles and restores 720 previews')
        # Viewport intersection is required: Playwright visible alone includes overscan.
        def titles():
            return frame.get_by_text(re.compile(r'^LOT-\d+ / CD-\d+ / CDU-\d+$')).filter(visible=True).evaluate_all(r"""nodes=>nodes.map(x=>{
                const b=x.getBoundingClientRect();let ok=b.height>0;
                for(let a=x.parentElement;a;a=a.parentElement){
                    const c=a.getBoundingClientRect(),v=a.style.clip.match(/-?[\d.]+px/g)?.map(parseFloat);
                    if(v?.length===4&&!(b.top>=c.top+v[0]-1&&b.bottom<=c.top+v[2]+1))ok=false;
                }
                return {text:x.textContent,top:b.top,left:b.left,ok}
            }).filter(x=>x.ok).sort((a,b)=>a.top-b.top||a.left-b.left).map(x=>x.text)""")
        before=titles();assert before,before
        loc('다음 페이지').click()
        for _ in range(60):
            after=titles()
            if after and after[0]!=before[0]:break
            page.wait_for_timeout(100)
        else:raise AssertionError(('page movement',before,after))
        enabled('CDU 이전 페이지')
        loc('이전 페이지').click()
        for _ in range(60):
            restored=titles()
            if restored and restored[0]==before[0]:break
            page.wait_for_timeout(100)
        else:raise AssertionError(('page restore',before,restored))
        (D/'pages.json').write_text(json.dumps({'before':before,'after':after,'restored':restored},ensure_ascii=False,indent=2))
        enabled('CDU 이전 페이지',False)
        mark('XAML page actions change and restore actual preview IDs')
        preview=frame.locator('img[alt="LOT-1 / CD-1 / CDU-1"]').filter(visible=True).first
        preview.wait_for(timeout=30000);preview.dblclick()
        frame.get_by_text(re.compile('전체 640 / 선택 0 / 제외 0')).filter(visible=True).first.wait_for(timeout=45000)
        mark('double click opens actual report')
        enabled('재사용');enabled('선택 탭 닫기');enabled('전체 닫기')
        enabled('다른 탭 닫기',False);enabled('선택 탭 왼쪽 이동',False);enabled('선택 탭 오른쪽 이동',False)
        enabled('제외',False);enabled('복원',False);enabled('필터 초기화',False)
        enabled('계측 목록 이전 페이지',False);enabled('계측 목록 다음 페이지')
        loc('다음 페이지').click();enabled('계측 목록 이전 페이지')
        loc('이전 페이지').click();enabled('계측 목록 이전 페이지',False)
        mark('single Report and detail page availability follows actual state')
        loc('전체 선택').click();enabled('제외')
        loc('제외').click();loc('확인').click();enabled('복원');enabled('제외',False)
        loc('복원').click();enabled('복원',False)
        mark('exclude and restore availability tracks selection and exclusion')

        loc('썸네일 보기').click()
        g=measure('원본')
        (D/'thumbnail-geometry.json').write_text(json.dumps(g,indent=2))
        page.screenshot(path=str(D/'thumbnail.png'))
        mark('actual thumbnail action glyph fits all ancestor clip bounds and hit test')
        loc('전체 닫기').click()
        frame.get_by_text(re.compile('열린 Report 0 / 생성된 세션 0')).filter(visible=True).first.wait_for(timeout=30000)
        assert not errors,errors
        mark('report disposed without browser errors')
        for name in ['재사용','선택 탭 닫기','다른 탭 닫기','전체 닫기','선택 탭 왼쪽 이동','선택 탭 오른쪽 이동','Report 탭 이동']:
            enabled(name,False)
        loc('Report 추가').click();loc('Report-1').wait_for()
        enabled('전체 닫기');enabled('선택 탭 닫기',False);enabled('Report 탭 이동')
        loc('Report 추가').click();loc('Report-2').wait_for();loc('Report-1').click()
        enabled('선택 탭 왼쪽 이동',False);enabled('선택 탭 오른쪽 이동');enabled('다른 탭 닫기')
        frame.locator('[aria-label="선택 탭 오른쪽 이동"]').click()
        enabled('선택 탭 왼쪽 이동');enabled('선택 탭 오른쪽 이동',False)
        loc('다른 탭 닫기').click();enabled('다른 탭 닫기',False);enabled('선택 탭 왼쪽 이동',False);enabled('선택 탭 오른쪽 이동',False)
        loc('선택 탭 닫기').click()
        frame.get_by_text(re.compile('열린 Report 0 / 생성된 세션 0')).filter(visible=True).first.wait_for(timeout=30000)
        enabled('전체 닫기',False)
        mark('empty, deferred, selected, reordered and closed Report command state')
        assert not errors,errors

    finally:
        (D/'result.json').write_text(json.dumps({'passed':passed,'errors':errors},ensure_ascii=False,indent=2))
        page.screenshot(path=str(D/'last.png'))
        try:(D/'dom.html').write_text(frame.locator('html').inner_html(timeout=3000),encoding='utf-8')
        except Exception:pass
        browser.close()
