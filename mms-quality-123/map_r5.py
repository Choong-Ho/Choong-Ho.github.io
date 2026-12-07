from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import re,json
D=Path('/tmp/map-r4');D.mkdir(exist_ok=True)
passed=[];errors=[]
def mark(s):passed.append(s);print('PASS',s,flush=True)
with sync_playwright() as p:
    b=p.chromium.launch()
    page=b.new_page(viewport={'width':1440,'height':1100})
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda e:errors.append(e.text) if e.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8765/mms/#lab-page',wait_until='domcontentloaded')
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t):return frame.get_by_text(t,exact=True).filter(visible=True).first
        def named(t):return frame.locator('[aria-label="'+t+'"]').filter(visible=True)
        def choose(name,target):
            combo=named(name).first
            combo.click()
            frame.locator('.opensilver-popup').filter(visible=True).get_by_text(target,exact=True).filter(visible=True).last.click()
        def enabled(element,value=True):
            expect(element).to_have_attribute('aria-disabled','false' if value else 'true',timeout=10000)
        def text(name,value):expect(named(name).first).to_have_text(value,timeout=10000)
        def gradient(name):
            return named(name).first.evaluate(r"""e=>{
                for(let a=e;a;a=a.parentElement){
                    for(const n of a.querySelectorAll('*')){
                        const bg=getComputedStyle(n).backgroundImage;
                        if(bg.includes('linear-gradient')&&n.getBoundingClientRect().width>=100)return bg;
                    }
                    if(a===document.body)break;
                }
                return '';
            }""")
        def validate_gradient(name,low,high):
            g=gradient(name)
            assert 'linear-gradient' in g,(name,g)
            def rgb(t):return 'rgb('+', '.join(map(str,t))+')'
            assert rgb(low) in g and rgb(high) in g,(name,g,rgb(low),rgb(high))
            return g
        def edit(name,value):
            n=named(name).first;n.fill(value)
            n.press('Tab')
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        apply=named('CDU 색상 적용').first
        enabled(apply,False)
        edit('CDU 색상 범위 최소','NaN')
        enabled(apply,False);loc('유한한 숫자를 입력하세요.').wait_for()
        edit('CDU 색상 범위 최소','40')
        enabled(apply,False);loc('최소값은 최대값보다 작아야 합니다.').wait_for()
        edit('CDU 색상 범위 최소','-1.7976931348623157E308')
        edit('CDU 색상 범위 최대','1.7976931348623157E308')
        enabled(apply,False);loc('색상 범위의 폭이 너무 큽니다.').wait_for()
        edit('CDU 색상 범위 최소','27.0');edit('CDU 색상 범위 최대','35.0')
        enabled(apply,False)
        text('CDU 적용 최소','27');text('CDU 적용 최대','35')
        mark('preview rejects invalid and overflow range, equivalent edit is not an actionable change')
        def field_geometry(pairs,width):
            result=[]
            for label,name in pairs:
                c=named(name).first
                c.scroll_into_view_if_needed()
                q=c.bounding_box();t=loc(label).bounding_box()
                assert q and t,(label,name,q,t)
                cy=q['y']+q['height']/2;ty=t['y']+t['height']/2
                assert abs(cy-ty)<=max(4,q['height']/2) and t['x']+t['width']<=q['x']+1 and q['x']+q['width']<=width+1,(label,name,q,t,width)
                result.append({'label':label,'name':name,'control':q,'labelBox':t})
            return result
        preview_pairs=[('팔레트','CDU 팔레트'),('최소','CDU 색상 범위 최소'),('최대','CDU 색상 범위 최대')]
        for width in (520,1050,1440):
            page.set_viewport_size({'width':width,'height':1100})
            page.wait_for_timeout(150)
            g=field_geometry(preview_pairs,width)
            (D/f'preview-fields-{width}.json').write_text(json.dumps(g,ensure_ascii=False,indent=2))
        mark('preview labels stay with their own inputs at all three viewport widths')

        text('CDU 적용 최소','27');text('CDU 적용 최대','35')
        thermal=validate_gradient('CDU 적용 최소',(35,150,220),(245,150,55))
        choose('CDU 팔레트','Blue')
        blue=validate_gradient('CDU 적용 최소',(20,30,110),(210,215,255))
        assert blue!=thermal
        mark('actual preview palette scale is shared with thermal/blue raster formulas')
        edit('CDU 색상 범위 최소','28');edit('CDU 색상 범위 최대','34')
        text('CDU 적용 최소','27');text('CDU 적용 최대','35')
        enabled(apply);loc('색상 적용').click();text('CDU 적용 최소','28');text('CDU 적용 최대','34');enabled(apply,False)
        mark('preview legend distinguishes pending edits and applied numeric range')
        loc('CDU 미리보기').scroll_into_view_if_needed()
        page.screenshot(path=str(D/'preview-scale.png'))
        loc('Report 열기 / 재사용').click()
        frame.get_by_text(re.compile('전체 640 / 선택 0 / 제외 0')).filter(visible=True).first.wait_for(timeout=90000)
        loc('분석 갱신 완료').wait_for()
        text('맵 적용 최소','27');text('맵 적용 최대','35')
        heat=validate_gradient('맵 적용 최소',(50,180,125),(250,90,0))
        assert heat!=thermal
        assert frame.get_by_text('색상 범위 변경',exact=True).count()==0
        choose('맵 표시 모드','Normal')
        expect(named('맵 적용 최소').first).to_be_hidden()
        choose('맵 표시 모드','CDU')
        text('맵 적용 최소','27')
        assert validate_gradient('맵 적용 최소',(35,150,220),(245,150,55))==thermal
        choose('맵 표시 모드','Heat')
        mark('report color legend follows actual mode, no misleading range shortcut')
        loc('맵 표시 설정').click()
        confirm=named('맵 설정 확인').first
        enabled(confirm)
        edit('Dialog 색상 범위 최소','NaN')
        enabled(confirm,False);loc('유한한 숫자를 입력하세요.').wait_for()
        edit('Dialog 색상 범위 최소','40')
        enabled(confirm,False);loc('최소값은 최대값보다 작아야 합니다.').wait_for()
        edit('Dialog 색상 범위 최소','-1.7976931348623157E308');edit('Dialog 색상 범위 최대','1.7976931348623157E308')
        enabled(confirm,False);loc('색상 범위의 폭이 너무 큽니다.').wait_for()
        edit('Dialog 색상 범위 최소','26');edit('Dialog 색상 범위 최대','36')
        enabled(confirm)
        page.screenshot(path=str(D/'map-options.png'))
        confirm.click()
        text('맵 적용 최소','26');text('맵 적용 최대','36')
        loc('맵 표시 설정').click()
        edit('Dialog 색상 범위 최소','25')
        named('맵 설정 취소').first.click()
        text('맵 적용 최소','26');text('맵 적용 최대','36')
        mark('actual dialog validation, commit and cancel preserve one authoritative range')
        z_in=named('맵 확대');z_out=named('맵 축소');reset=named('맵 초기화')
        assert z_in.count()==z_out.count()==reset.count()==4
        for i in range(4):
            enabled(z_in.nth(i));enabled(z_out.nth(i),False);enabled(reset.nth(i),False)
        z_in.first.click();loc('130%').wait_for()
        enabled(z_out.first);enabled(reset.first)
        assert frame.get_by_text('100%',exact=True).filter(visible=True).count()==3
        for _ in range(12):
            if z_in.first.get_attribute('aria-disabled')=='true':break
            z_in.first.click()
            page.wait_for_timeout(50)
        loc('800%').wait_for();enabled(z_in.first,False)
        enabled(z_in.nth(1));enabled(z_out.nth(1),False)
        reset.first.click()
        assert frame.get_by_text('100%',exact=True).filter(visible=True).count()==4
        enabled(z_out.first,False);enabled(reset.first,False);enabled(z_in.first)
        mark('actual XAML camera actions respect 100/800 percent endpoints and four independent views')
        choose('Lot 필터','LOT A')
        loc('분석 갱신 완료').wait_for()
        assert named('맵 확대').count()==2
        choose('Lot 필터','전체 Lot')
        loc('분석 갱신 완료').wait_for()
        assert named('맵 확대').count()==4
        mark('parent Lot visibility controls both map pairs without duplicate child binding')
        loc('WaferMap · Die 개요').scroll_into_view_if_needed()
        page.screenshot(path=str(D/'report-maps.png'))
        # Actual small-screen bounds for the legend, all 4 toolbars and input glyphs.
        for width in (1440,1050,520):
            page.set_viewport_size({'width':width,'height':1100})
            loc('WaferMap · Die 개요').scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            toolbars=z_in.evaluate_all(r"""nodes=>nodes.map(e=>{let a=e.parentElement;const b=e.getBoundingClientRect();return {left:b.left,right:b.right,width:document.documentElement.clientWidth,visible:b.width>0&&b.height>0}})""")
            assert len(toolbars)==4 and all(t['visible'] and t['left']>=-1 and t['right']<=t['width']+1 for t in toolbars),toolbars
            (D/f'toolbars-{width}.json').write_text(json.dumps(toolbars,indent=2))
            page.screenshot(path=str(D/f'maps-{width}.png'))
        mark('map action geometry at 1440/1050/520 viewport widths')
        report_pairs=[('Lot','Lot 필터'),('Die','Die 필터'),('맵 모드','맵 표시 모드'),('보간 해상도','보간 해상도'),('표시 소수점','표시 소수점'),('Chart type','차트 표현 방식'),('크기','썸네일 이미지 크기'),('지연(ms)','이미지 요청 지연')]
        for width in (520,1050,1440):
            page.set_viewport_size({'width':width,'height':1100})
            page.wait_for_timeout(150)
            g=field_geometry(report_pairs,width)
            (D/f'report-fields-{width}.json').write_text(json.dumps(g,ensure_ascii=False,indent=2))
        mark('report map, chart, filter and thumbnail labels stay with their inputs at all three widths')
        assert not errors,errors
    finally:
        (D/'result.json').write_text(json.dumps({'passed':passed,'errors':errors},ensure_ascii=False,indent=2))
        page.screenshot(path=str(D/'last.png'))
        try:(D/'dom.html').write_text(frame.locator('html').inner_html(timeout=3000),encoding='utf-8')
        except Exception:pass
        b.close()
