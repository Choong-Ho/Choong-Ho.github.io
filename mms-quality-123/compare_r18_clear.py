import functools,http.server,json,re,sys,threading,time,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright

# Same browser, viewport and host for two verified artifacts. A separate process
# for each version, one unreported warm-up and three measured cycles per block, ABBA version order.
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
def run(p,version,site,block):
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=site))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1440,'height':1100})
    page.set_default_timeout(30000)
    result={'version':version,'block':block,'chromium':browser.version,'cycles':[],'errors':[]}
    page.on('pageerror',lambda e:result['errors'].append(str(e)))
    page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
    try:
        page.goto(f'http://127.0.0.1:{server.server_port}/mms/',wait_until='domcontentloaded')
        nav=page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
        if not nav.count():
            page.locator('.side-nav details[data-group="lab"] > summary').click()
            nav=page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
        nav.first.click()
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):
            return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False):loc(t,regex).wait_for(timeout=90000)
        def click(t):loc(t).click()
        def choose(current,target):
            loc(current).scroll_into_view_if_needed()
            box=loc(current).bounding_box();assert box,current
            page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
            frame.locator('.opensilver-popup').filter(visible=True).get_by_text(target,exact=True).filter(visible=True).last.click()
        def managed():
            raw=frame.locator('body').evaluate("""async ()=>{const runtime=globalThis.getDotnetRuntime(0);const exports=await runtime.getAssemblyExports('MmsWebLab.Browser.dll');return exports.MmsWebLab.Browser.RuntimeDiagnostics.ManagedHeapSnapshot()}""")
            parts=[int(x) for x in raw.split('|')]
            assert len(parts)==4 and parts[0]>0
            return parts[0]
        def settle_chart():
            frame.locator('[aria-label="CD 분석 영역"]').filter(visible=True).first.evaluate("""async e=>{await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));for(const img of e.querySelectorAll('img'))if(img.src)await img.decode();}""")
        def raster_digest(selected):
            images=frame.locator('[aria-label="CD 분석 영역"]').filter(visible=True).first.evaluate("""async e=>{const out=[];for(const img of e.querySelectorAll('img')){if(img.naturalWidth!==920||img.naturalHeight!==230)continue;await img.decode();const c=document.createElement('canvas');c.width=920;c.height=230;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);const p=ctx.getImageData(0,0,920,230).data;let purple=0;for(let i=0;i<p.length;i+=4)if(p[i]===124&&p[i+1]===58&&p[i+2]===237&&p[i+3]===255)purple++;out.push({png:c.toDataURL(),purple});}return out;}""")
            assert len(images)==2,[(x['purple']) for x in images]
            assert (sum(x['purple'] for x in images)>0)==selected,[(x['purple']) for x in images]
            return [{'sha256':hashlib.sha256(x['png'].encode()).hexdigest(),'purple':x['purple']} for x in images]
        wait(r'검색 720 / 생성',True)
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        wait(r'보간 [1-9][0-9,]* / 색상 [1-9][0-9,]*',True)
        wait(r'표시 24 / 완료 24 / 계산 0 / 실패 0',True)
        # The initial tab is the preview; activate the same analysis workspace as the regression.
        click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True)
        wait('분석 갱신 완료');wait(r'^n=640 · μ',True)
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        choose('10000','100000');wait('새 분석 Report를 시작하세요')
        frame.locator('body').evaluate("""async ()=>{const runtime=globalThis.getDotnetRuntime(0);const exports=await runtime.getAssemblyExports('MmsWebLab.Browser.dll');exports.MmsWebLab.Browser.RuntimeDiagnostics.BeginVisualObservation()}""")
        # Use one active 100k Report per block, no forced GC in timing.
        click('Report 추가');wait(r'열린 Report 1 / 생성된 세션 0',True)
        frame.get_by_text(re.compile(r'^Report-\d+$')).filter(visible=True).first.click()
        wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
        wait('분석 갱신 완료');wait(r'^n=100,000 · μ',True)
        def all_rasters():
            areas=frame.locator('[aria-label="맵 분석 영역"],[aria-label="CD 분석 영역"]').filter(visible=True)
            assert areas.count()==5,areas.count()
            result=areas.evaluate_all("""async nodes=>{
                await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                const out=[];
                for(const node of nodes){
                    const rasters=[];
                    for(const img of node.querySelectorAll('img')){
                        if(!img.src||!img.getBoundingClientRect().width)continue;
                        await img.decode();
                        const w=img.naturalWidth,h=img.naturalHeight;
                        if(!((w===256&&h===256)||(w===920&&h===230)))continue;
                        const c=document.createElement('canvas');c.width=w;c.height=h;
                        const ctx=c.getContext('2d');ctx.drawImage(img,0,0);
                        const px=ctx.getImageData(0,0,w,h).data;
                        let ink=0;for(let n=0;n<px.length;n+=4)if(px[n]===124&&px[n+1]===58&&px[n+2]===237&&px[n+3]===255)ink++;
                        rasters.push({png:c.toDataURL(),ink});
                    }
                    out.push({name:node.getAttribute('aria-label'),rasters});
                }return out;
            }""")
            assert len(result)==5 and all(len(area['rasters'])==2 for area in result),[(x['name'],len(x['rasters'])) for x in result]
            for area in result:
                for im in area['rasters']:
                    im['sha256']=hashlib.sha256(im.pop('png').encode()).hexdigest()
            return result
        def chart_ink(rasters):
            return next(x['rasters'][1]['ink'] for x in rasters if x['name']=='CD 분석 영역')
        def toggle(select):
            start=time.perf_counter()
            click('전체 선택')
            wait(r'전체 100,?000 / 선택 '+('100,?000' if select else '0')+r' / 제외 0',True)
            settle_chart()
            ms=1000*(time.perf_counter()-start)
            return ms,all_rasters()
        initial=all_rasters()
        assert chart_ink(initial)==0
        for cycle in range(10):
            sel,selected=toggle(True)
            clear,cleared=toggle(False)
            assert chart_ink(selected)>0 and cleared==initial,(version,cycle,'point full-clear mismatch')
            assert sum(x['rasters'][1]['ink'] for x in selected if x['name']=='맵 분석 영역')>0
            result['cycles'].append({'cycle':cycle,'warmup':cycle<2,'select_ms':sel,'clear_ms':clear,'selected':selected,'cleared':cleared})
            (out/f'{version}-{block}.json').write_text(json.dumps(result,indent=2))
        # Other projections, including hidden groups: restore exactly empty state then reselect.
        result['modes']={}
        from playwright.sync_api import expect
        def projection(current,target):
            choose(current,target)
            if target in ('Distance','Angle'):
                title={'Distance':'웨이퍼 중심 거리 · 반경 비율 (R)','Angle':'웨이퍼 각도 · +Y 기준, +X 방향 증가 (°)'}[target]
                wait(title);frame.locator('[aria-label="공간 분석 준비 상태"]').filter(visible=True).wait_for(state='hidden',timeout=90000)
            elif target=='GroupLine':
                expect(frame.locator('[aria-label="다중 시리즈 범례"] [role="checkbox"]')).to_have_count(36)
            settle_chart()
        def validate_mode(key,visible=True):
            empty=all_rasters()
            _,selected=toggle(True)
            _,cleared=toggle(False)
            assert cleared==empty,(version,key,'clear did not restore all map and chart pixels')
            assert (chart_ink(selected)>0)==visible,(version,key,'visible selection')
            _,again=toggle(True)
            assert again==selected,(version,key,'reselect mismatch')
            _,again_empty=toggle(False)
            assert again_empty==empty,(version,key,'second clear mismatch')
            result['modes'][key]={'empty':empty,'selected':selected,'cleared':cleared}
            (out/f'{version}-{block}.json').write_text(json.dumps(result,indent=2))
        projection('Point','Histogram');validate_mode('Histogram')
        projection('Histogram','GroupMean');validate_mode('GroupMean')
        projection('GroupMean','GroupLine');validate_mode('GroupLine')
        legend=frame.locator('[aria-label="다중 시리즈 범례"]').filter(visible=True).first
        first=legend.get_by_text(re.compile(r'^Job \d+ / G \d+$')).first.inner_text()
        choose('모든 그룹',first)
        validate_mode('GroupLineFocus')
        choose(first,'모든 그룹')
        projection('GroupLine','Distance');validate_mode('Distance')
        projection('Distance','Angle');validate_mode('Angle')
        # Empty visible group mask: the Report still has 100k selections and all are cleared.
        # Use the actual checkboxes rather than changing business selection from JS.
        toggles=frame.locator('[aria-label="다중 시리즈 범례"] [role="checkbox"]')
        expect(toggles).to_have_count(36)
        for index in range(36):
            toggles.nth(index).click()
            expect(toggles.nth(index)).to_have_attribute('aria-checked','false')
        wait('표시 그룹 0 / 36 · Report 선택과 독립')
        validate_mode('AngleHidden',False)
        # Restore using the same real checkbox controls. A long ComboBox popup
        # intercepted the first run's pointer in the baseline; that independent
        # navigation observation is not a full-clear correctness assertion.
        for index in range(36):
            toggles.nth(index).click()
            expect(toggles.nth(index)).to_have_attribute('aria-checked','true')
        wait('표시 그룹 36 / 36 · Report 선택과 독립')
        validate_mode('AngleRestored')
        projection('Angle','Point')
        assert all_rasters()==initial,(version,'all projections restore initial point')
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        assert not result['errors'],result['errors']
    finally:
        (out/f'{version}-{block}.json').write_text(json.dumps(result,indent=2))
        page.screenshot(path=str(out/f'{version}-{block}-last.png'))
        browser.close();server.shutdown()
with sync_playwright() as p:
    for block,version,site in [(0,'r16fast',sys.argv[2]),(0,'r17',sys.argv[3]),(0,'r18',sys.argv[4]),(1,'r18',sys.argv[4]),(1,'r17',sys.argv[3]),(1,'r16fast',sys.argv[2])]:
        run(p,version,site,block)
for block in (0,1):
    a=json.loads((out/f'r16fast-{block}.json').read_text())
    for name in ['r17','r18']:
        b=json.loads((out/f'{name}-{block}.json').read_text())
        assert len(a['cycles'])==len(b['cycles'])==10 and not a['errors'] and not b['errors']
        for x,y in zip(a['cycles'],b['cycles']):
            assert x['selected']==y['selected'] and x['cleared']==y['cleared'],(block,name,'point raster mismatch')
        assert a['modes']==b['modes'],(block,name,'projection raster mismatch')
print('EXACT_FULL_CLEAR_ALL_PROJECTIONS_COMPARE_PASS',flush=True)
