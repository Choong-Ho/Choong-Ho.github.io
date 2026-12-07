import functools,http.server,json,re,sys,threading,time,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright

# Same browser, viewport and host for four verified artifacts. A separate process
# for each version, one unreported warm-up and three measured cycles per block, ABCDDCBA version order.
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
        # The initial tab is the preview; activate the same analysis workspace as the regression.
        click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True)
        wait('분석 갱신 완료');wait(r'^n=640 · μ',True)
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        choose('10000','100000');wait('새 분석 Report를 시작하세요')
        frame.locator('body').evaluate("""async ()=>{const runtime=globalThis.getDotnetRuntime(0);const exports=await runtime.getAssemblyExports('MmsWebLab.Browser.dll');exports.MmsWebLab.Browser.RuntimeDiagnostics.BeginVisualObservation()}""")
        for cycle in range(4):
            before=managed();start=time.perf_counter()
            click('Report 추가');wait(r'열린 Report 1 / 생성된 세션 0',True)
            frame.get_by_text(re.compile(r'^Report-\d+$')).filter(visible=True).first.click()
            wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
            wait('분석 갱신 완료');wait(r'^n=100,000 · μ',True);settle_chart()
            ready_ms=1000*(time.perf_counter()-start);active_empty=managed();rasters={'empty':raster_digest(False)}
            start=time.perf_counter();click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True);settle_chart()
            select_ms=1000*(time.perf_counter()-start);active_selected=managed();rasters['point']=raster_digest(True)
            start=time.perf_counter();choose('Point','GroupLine')
            wait(r'그룹 내 계측 순서 · 1 ~ [\d,]+',True);settle_chart()
            group_ms=1000*(time.perf_counter()-start)
            from playwright.sync_api import expect
            legend=frame.locator('[aria-label="다중 시리즈 범례"]').filter(visible=True).first
            names=legend.get_by_text(re.compile(r'^Job \d+ / G \d+$'))
            expect(names).to_have_count(36)
            if version in ('r16direct','r16fast'):
                expect(legend.locator('[role="checkbox"][aria-checked="true"]')).to_have_count(36)
            settle_chart()
            group_ready_ms=1000*(time.perf_counter()-start)
            legend_dom=legend.evaluate("e=>({descendants:e.querySelectorAll('*').length,toggles:e.querySelectorAll('[aria-label^=\"그룹 표시 \"]').length})")
            group_bytes=managed();rasters['group']=raster_digest(True)
            focus=None
            if version in ('r15','r16lean','r16direct','r16fast'):
                legend=frame.locator('[aria-label="다중 시리즈 범례"]').filter(visible=True).first
                name=legend.get_by_text(re.compile(r'^Job \d+ / G \d+$')).first.inner_text()
                start=time.perf_counter();choose('모든 그룹',name);settle_chart()
                focus_ms=1000*(time.perf_counter()-start);focus_bytes=managed();rasters['focus']=raster_digest(True)
                wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
                start=time.perf_counter();click('전체 선택');wait(r'전체 100,?000 / 선택 0 / 제외 0',True);settle_chart()
                focus_clear_ms=1000*(time.perf_counter()-start);rasters['focus_clear']=raster_digest(False)
                start=time.perf_counter();click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True);settle_chart()
                focus_select_ms=1000*(time.perf_counter()-start);rasters['focus_select']=raster_digest(True)
                choose(name,'모든 그룹');settle_chart()
                focus={'focus_ms':focus_ms,'focus_bytes':focus_bytes,'focus_clear_ms':focus_clear_ms,'focus_select_ms':focus_select_ms}
            spatial=None
            if version in ('r15','r16lean','r16direct','r16fast'):
                # New modes use the same live report; do not pollute the
                # comparable old-projection raster dictionary.
                # Sample the same live Report immediately before the spatial
                # requests, after the focus cycle, so the residual does not
                # conflate focus/legend allocations with spatial ownership.
                def diagnostic(method):
                    return frame.locator('body').evaluate("""async (element,name)=>{const runtime=globalThis.getDotnetRuntime(0);const exports=await runtime.getAssemblyExports('MmsWebLab.Browser.dll');return exports.MmsWebLab.Browser.RuntimeDiagnostics[name]()}""",method)
                spatial={'baseline_bytes':managed(),'baseline_raster_bytes':diagnostic('RetainedRasterBytes')}
                for current, target, title in [('GroupLine','Distance','웨이퍼 중심 거리 · 반경 비율 (R)'),('Distance','Angle','웨이퍼 각도 · +Y 기준, +X 방향 증가 (°)')]:
                    start=time.perf_counter();choose(current,target);wait(title)
                    frame.locator('[aria-label="공간 분석 준비 상태"]').filter(visible=True).wait_for(state='hidden',timeout=90000)
                    settle_chart();elapsed=1000*(time.perf_counter()-start)
                    wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
                    spatial[target]={'ms':elapsed,'bytes':managed(),'raster':raster_digest(True)}
                assert spatial['Distance']['raster']!=spatial['Angle']['raster']
                choose('Angle','GroupLine');wait(r'그룹 내 계측 순서 · 1 ~ [\d,]+',True);settle_chart()
                assert raster_digest(True)==rasters['group'],'Existing group raster changed after spatial projection release'
                spatial['released_bytes']=managed()
                spatial['released_raster_bytes']=diagnostic('RetainedRasterBytes')
                if version!='r15':
                    raw=frame.locator('body').evaluate("""async ()=>{const runtime=globalThis.getDotnetRuntime(0);const exports=await runtime.getAssemblyExports('MmsWebLab.Browser.dll');return exports.MmsWebLab.Browser.RuntimeDiagnostics.VisualSnapshot()}""")
                    counts={k:(int(c),int(a)) for k,c,a in (x.split(':') for x in raw.split(';') if x)}
                    assert counts['SpatialGroupSeriesIndex'][0]>0 and counts['SpatialGroupSeriesIndex'][1]==0,counts
                    spatial['projection_lifetime']=counts['SpatialGroupSeriesIndex']
            click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True);page.wait_for_timeout(250);closed=managed()
            row={'cycle':cycle,'warmup':cycle==0,'baseline':before,'active_empty':active_empty,'active_selected':active_selected,'active_group':group_bytes,'closed':closed,'ready_ms':ready_ms,'select_ms':select_ms,'group_ms':group_ms,'group_ready_ms':group_ready_ms,'legend_dom':legend_dom,'focus':focus,'rasters':rasters,'spatial':spatial}
            result['cycles'].append(row);print('ACTIVE_COMPARE',version,json.dumps(row),flush=True)
            (out/f'{version}-{block}.json').write_text(json.dumps(result,indent=2))
        assert not result['errors'],result['errors']
    finally:
        (out/f'{version}-{block}.json').write_text(json.dumps(result,indent=2));browser.close();server.shutdown()
with sync_playwright() as p:
    for block, version, site in [(0,'r15',sys.argv[2]),(0,'r16lean',sys.argv[3]),(0,'r16direct',sys.argv[4]),(0,'r16fast',sys.argv[5]),(1,'r16fast',sys.argv[5]),(1,'r16direct',sys.argv[4]),(1,'r16lean',sys.argv[3]),(1,'r15',sys.argv[2])]:
        run(p,version,site,block)

# Compare all identical synthetic Report cycles, not just the selected count.
records={};spatial_records={}
for version in ['r15','r16lean','r16direct','r16fast']:
    for block in [0,1]:
        result=json.loads((out/f'{version}-{block}.json').read_text())
        assert len(result['cycles'])==4 and not result['errors']
        for row in result['cycles']:
            key=(version,block,row['cycle'])
            records[key]=row['rasters']
            spatial_records[key]={mode:row['spatial'][mode]['raster'] for mode in ('Distance','Angle')}
for block in [0,1]:
    for cycle in range(4):
        for candidate in ['r16lean','r16direct','r16fast']:
            assert records['r15',block,cycle]==records[candidate,block,cycle],(block,cycle,candidate,'existing raster mismatch')
            assert spatial_records['r15',block,cycle]==spatial_records[candidate,block,cycle],(block,cycle,candidate,'spatial raster mismatch')
print('R16_FAST_EXACT_100K_RASTER_COMPARE_PASS 192 candidate-to-baseline states',flush=True)
