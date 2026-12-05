from pathlib import Path
import re,json,time,sys
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms91-stress');D.mkdir(exist_ok=True)
passed=[];errors=[];measurements={}
def mark(s):passed.append(s);print('PASS',s,flush=True)
with sync_playwright() as p:
    b=p.chromium.launch()
    page=b.new_page(viewport={'width':1440,'height':1100});page.set_default_timeout(25000)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8766/mms/',wait_until='domcontentloaded')
        nav=page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
        if not nav.count():page.locator('.side-nav details[data-group="lab"] > summary').click();nav=page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
        nav.first.click();frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False):loc(t,regex).wait_for(timeout=90000)
        def click(t):loc(t).click()
        def tab(t):return frame.get_by_text(t,exact=True).filter(visible=True).last
        def choose(current,target):
            loc(current).scroll_into_view_if_needed();box=loc(current).bounding_box();assert box
            page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
            frame.locator('.opensilver-popup').filter(visible=True).get_by_text(target,exact=True).filter(visible=True).last.click()
        def ready(n):wait('분석 갱신 완료');wait(r'^n='+f'{n:,}'+r' · μ',True)
        wait(r'검색 720 / 생성',True)
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True);ready(640)
        if sys.argv[1]=='stress':
            click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
            choose('10000','100000')
            def observation(method):
                return frame.locator('body').evaluate("""async (element,name)=>{const runtime=globalThis.getDotnetRuntime(0);const exports=await runtime.getAssemblyExports('MmsWebLab.Browser.dll');return exports.MmsWebLab.Browser.RuntimeDiagnostics[name]()}""",method)
            observation('BeginLifetimeObservation')
            cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
            def resources():
                raw=observation('ManagedHeapSnapshot')
                live=observation('LifetimeSnapshot')
                lifetime={k:{'created':int(c),'alive':int(a)} for k,c,a in (v.split(':') for v in live.split(';') if v)}
                cdp.send('HeapProfiler.collectGarbage')
                perf={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
                heap=cdp.send('Runtime.getHeapUsage')
                dom=cdp.send('Memory.getDOMCounters')
                browser=frame.locator('body').evaluate("""()=>{const rt=globalThis.getDotnetRuntime(0);const heap=rt?.Module?.HEAPU8?.buffer;const imgs=Array.from(document.images).filter(x=>x.complete&&x.naturalWidth>0);return {wasmLinearBytes:heap?.byteLength??null,domImageCount:imgs.length,domImageRGBAEstimate:imgs.reduce((s,x)=>s+x.naturalWidth*x.naturalHeight*4,0),windowCount:document.querySelectorAll('[data-mms-original-window]').length}}""")
                return {'managedLiveBytes':int(raw.split('|')[0]),'lifetime':lifetime,'JSHeapUsedSize':perf.get('JSHeapUsedSize'),'heapUsage':heap,'dom':dom,**browser}
            samples=[resources()]
            activeSlots=[]
            t=time.monotonic()
            for cycle in range(12):
                first='Report-'+str(1+cycle*2);second='Report-'+str(2+cycle*2)
                click('Report 추가');click('Report 추가');wait(r'열린 Report 2 / 생성된 세션 0',True)
                tab(first).click();wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
                click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
                activeSlots.append(observation('AllocatedWrapperSlots'))
                tab(second).click();wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
                if cycle%3==0:
                    click('썸네일 보기');card=frame.locator('[data-measurement-id="2"]').filter(visible=True).first
                    card.wait_for();card.get_by_text('원본',exact=True).click()
                    original=frame.locator('[data-mms-original-window]');original.wait_for()
                    caption=original.get_by_text(re.compile(r'^\d[\d,]*/[\d,]+ · ')).filter(visible=True).first
                    caption.click();page.keyboard.press('ArrowRight');page.keyboard.press('Escape');original.wait_for(state='detached')
                tab(first).click();wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
                click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
                page.wait_for_timeout(350)
                sample=resources();samples.append(sample)
                assert sample['windowCount']==0
                measurements['samples']=samples
                (D/'stress-samples.json').write_text(json.dumps(samples,indent=2))
                print('STRESS_CYCLE',cycle+1,json.dumps(sample),flush=True)
            measurements['elapsed_seconds']=time.monotonic()-t
            measurements['activeSlots']=activeSlots
            print('ACTIVE_WRAPPER_SLOTS',activeSlots,flush=True)
            final=resources()
            measurements['final']=final
            assert final['lifetime'] and all(x['alive']==0 for x in final['lifetime'].values()),final
            observation('EndLifetimeObservation')
            mark('12 cycles: 24 realized 100k reports, isolated selections, periodic original image navigation and final weak-reference collection')
        elif sys.argv[1]=='windows':
            choose('10000','1000');click('Report 추가');wait('Report-1')
            click('썸네일 보기')
            card=frame.locator('[data-measurement-id="2"]').filter(visible=True).first
            card.wait_for();card.get_by_text('원본',exact=True).click()
            windows=frame.locator('[data-mms-original-window]');windows.first.wait_for();assert windows.count()==1
            first_id=windows.first.get_attribute('id');assert first_id
            first=frame.locator('#'+first_id)
            def label(w):return w.get_by_text(re.compile(r'^\d[\d,]*/[\d,]+ · ')).filter(visible=True).first
            assert '#2 /' in label(first).inner_text()
            caption=frame.get_by_text('합성 원본 이미지 탐색',exact=True).filter(visible=True).first
            label(first).click();caption.scroll_into_view_if_needed();page.wait_for_timeout(350)
            box=caption.bounding_box();assert box and 0<=box['y']<page.viewport_size['height']-box['height'],box
            prior=first.bounding_box();assert prior
            page.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
            page.mouse.down();page.mouse.move(box['x']+box['width']/2-300,box['y']+box['height']/2+10,steps=12);page.mouse.up()
            page.wait_for_timeout(250);after=first.bounding_box()
            measurements['drag']={'before':prior,'after':after}
            assert abs(prior['x']-after['x'])>100,measurements['drag']
            tab('Report-1').click();wait(r'전체 1,?000 / 선택 0 / 제외 0',True);ready(1000)
            assert first.count()==1,'deactivating report closed its independent nonmodal original'
            click('썸네일 보기')
            card=frame.locator('[data-measurement-id="4"]').filter(visible=True).first
            card.wait_for();card.get_by_text('원본',exact=True).click()
            for _ in range(30):
                if windows.count()==2:break
                page.wait_for_timeout(100)
            assert windows.count()==2
            second_id=next(x.get_attribute('id') for x in windows.all() if x.get_attribute('id')!=first_id)
            second=frame.locator('#'+second_id)
            assert '#4 /' in label(second).inner_text()
            page.screenshot(path=str(D/'two-windows.png'))
            label(first).click(position={'x':5,'y':5});page.keyboard.press('ArrowRight')
            for _ in range(30):
                if '#4 /' in label(first).inner_text():break
                page.wait_for_timeout(100)
            assert '#4 /' in label(first).inner_text() and '#4 /' in label(second).inner_text()
            label(first).click(position={'x':5,'y':5});page.keyboard.press('ArrowRight')
            for _ in range(30):
                if '#6 /' in label(first).inner_text():break
                page.wait_for_timeout(100)
            assert '#6 /' in label(first).inner_text() and '#4 /' in label(second).inner_text()
            label(second).click();page.keyboard.press('ArrowLeft')
            for _ in range(30):
                if '#2 /' in label(second).inner_text():break
                page.wait_for_timeout(100)
            assert '#6 /' in label(first).inner_text() and '#2 /' in label(second).inner_text()
            mark('two nonmodal original windows navigate independently with exclusive keyboard ownership')
            click('다른 탭 닫기');first.wait_for(state='detached');assert second.count()==1
            assert '#2 /' in label(second).inner_text()
            label(second).click();page.keyboard.press('Escape');second.wait_for(state='detached')
            assert frame.locator('body').evaluate("()=>!document.__mmsActiveOriginalWindow")
            click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
            mark('closing one report releases only its window; remaining window closes and clears input owner')
        else:raise ValueError(sys.argv[1])
        assert not errors,errors
        print('MMS91_STRESS_PASS',flush=True)
    finally:
        (D/'result.json').write_text(json.dumps({'passed':passed,'errors':errors,'measurements':measurements},ensure_ascii=False,indent=2))
        print('RESULT',json.dumps({'passed':passed,'errors':errors,'measurements':measurements},ensure_ascii=False),flush=True)
        try:page.screenshot(path=str(D/'last.png'),timeout=5000)
        except Exception:pass
        try:(D/'runtime-dom.html').write_text(frame.locator('body').inner_html(timeout=3000))
        except Exception:pass
        b.close()
