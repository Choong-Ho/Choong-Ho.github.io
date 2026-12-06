from pathlib import Path
import json,re,time,os
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms114-capacity')/os.environ['MODE'];D.mkdir(exist_ok=True)
result={'mode':os.environ['MODE'],'samples':[],'errors':[],'passes':[],'operations':[],'complete':False}
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1920,'height':1150})
    if os.environ['MODE']=='113-off':
        def route_index(route):
            response=route.fetch();html=response.text();needle='                document.body.appendChild(scriptWebAssembly);'
            assert html.count(needle)==1
            html=html.replace(needle,'''                scriptWebAssembly.setAttribute('autostart','false');
                scriptWebAssembly.addEventListener('load', () => {
                    Blazor.start({configureRuntime: builder => builder.withRuntimeOptions(['--no-jiterpreter-traces-enabled','--no-jiterpreter-interp-entry-enabled','--no-jiterpreter-jit-call-enabled'])}).catch(console.error);
                });
'''+needle)
            route.fulfill(response=response,body=html)
        page.route(re.compile(r'/mms/wasm/(?:index\.html)?(?:\?.*)?$'),route_index)
    page.on('pageerror',lambda e:result['errors'].append(str(e)))
    page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False):loc(t,regex).wait_for(timeout=90000)
        def click(t):loc(t).click()
        def choose(current,target):
            loc(current).scroll_into_view_if_needed();box=loc(current).bounding_box();assert box
            page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
            frame.locator('.opensilver-popup').filter(visible=True).get_by_text(target,exact=True).filter(visible=True).last.click()
        def obs(name):
            return frame.locator('body').evaluate("""async (element,name)=>{const rt=globalThis.getDotnetRuntime(0);const e=await rt.getAssemblyExports('MmsWebLab.Browser.dll');return await e.MmsWebLab.Browser.RuntimeDiagnostics[name]()}""",name)
        wait(r'검색 720 / 생성',True)
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        result['runtimeOptions']=frame.locator('body').evaluate("()=>getDotnetRuntime(0).getConfig().runtimeOptions||[]")
        if os.environ['MODE']=='113-off':assert '--no-jiterpreter-traces-enabled' in result['runtimeOptions'],result['runtimeOptions']
        click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        choose('10000','100000')
        obs('BeginLifetimeObservation')
        cdp=page.context.new_cdp_session(page)
        def sample(phase,n):
            for _ in range(2):
                cdp.send('HeapProfiler.collectGarbage')
                page.wait_for_timeout(80)
                managed=int(obs('ManagedHeapSnapshot').split('|')[0])
            lifetime={k:{'created':int(c),'alive':int(a)} for k,c,a in (v.split(':') for v in obs('LifetimeSnapshot').split(';') if v)}
            linear=frame.locator('body').evaluate("()=>globalThis.getDotnetRuntime(0)?.Module?.HEAPU8?.buffer?.byteLength??null")
            row={'phase':phase,'n':n,'managed':managed,'js':cdp.send('Runtime.getHeapUsage'),'dom':cdp.send('Memory.getDOMCounters'),'linear':linear,'lifetime':lifetime}
            row['retainedRasterBytes']=obs('RetainedRasterBytes')
            if phase in ('realized','after-edit'):
                assert 0<row['retainedRasterBytes']<=3000000,row
            if phase=='all-live':assert 0<=row['retainedRasterBytes']<=3000000,row
            if phase.startswith('closed'):assert row['retainedRasterBytes']==0,row
            result['samples'].append(row)
            (D/'result.json').write_text(json.dumps(result,indent=2))
            print('CAPACITY99',json.dumps(row),flush=True)
            return row
        sample('baseline',0)
        for i in range(12):click('Report 추가')
        wait(r'열린 Report 12 / 생성된 세션 0',True)
        def select_tab(n,current=None):
            title='Report-'+str(n)
            if current is None:
                frame.get_by_text(title,exact=True).filter(visible=True).last.click()
                return
            if current==n:return
            # Use the native header scroll buttons for clipped late entries.
            # The navigator's dropdown has a scrollable viewport, not all
            # rendered text nodes are reachable by a physical pointer.
            if n>=10:
                click('›|')
                frame.get_by_text(title,exact=True).filter(visible=True).last.click()
                return
            if n<=2:
                click('|‹')
                frame.get_by_text(title,exact=True).filter(visible=True).last.click()
                return
            popup=frame.locator('.opensilver-popup').filter(visible=True)
            # The selected title also occurs in the clipped tab strip. Use the
            # actual navigator adjacent to its fixed label, not those headers.
            toolbar=loc('탭 이동').locator('xpath=../..')
            selected=toolbar.get_by_text('Report-'+str(current),exact=True).filter(visible=True).last
            selected.scroll_into_view_if_needed()
            box=selected.bounding_box();assert box
            page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
            target=popup.get_by_text(title,exact=True).filter(visible=True).last
            target.wait_for(timeout=10000)
            def hit(node):
                return node.evaluate("""el=>{const r=el.getBoundingClientRect(); const h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!h && el.contains(h)}""")
            # A visible text node can be clipped by the native ComboBox viewport.
            # Deliver wheel to an actually reachable item, not the hidden target.
            for step in range(14):
                if hit(target):break
                visible=[]
                for idx in range(1,13):
                    item=popup.get_by_text('Report-'+str(idx),exact=True).filter(visible=True).last
                    if item.count() and hit(item):visible.append((idx,item))
                assert visible, "No pointer-reachable popup item"
                center,item=visible[len(visible)//2]
                bounds=item.bounding_box();assert bounds
                page.mouse.move(bounds['x']+bounds['width']/2,bounds['y']+bounds['height']/2)
                page.mouse.wheel(0,120 if n>center else -120)
                page.wait_for_timeout(200)
            assert hit(target), ('Popup remains clipped',n)
            target.click()
        current=None
        for n in range(1,13):
            start=time.perf_counter()
            select_tab(n,current);current=n
            wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
            wait('분석 갱신 완료');wait(r'^n=100,000 · μ',True)
            wait(r'열린 Report 12 / 생성된 세션 '+str(n)+r'\s*/',True)
            if n%2==1:
                click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            result['operations'].append({'type':'realize-and-select','n':n,'seconds':time.perf_counter()-start})
            sample('realized',n)
        result['passes'].append('all 12 real reports realized at 100k each')
        for n in [1,2,5,6,11,12]:
            select_tab(n,current);current=n
            wait(r'전체 100,?000 / 선택 '+('100,?000' if n%2 else '0')+r' / 제외 0',True)
            wait('분석 갱신 완료')
        result['passes'].append('six revisited sessions retain independent selection')
        select_tab(1,current);current=1
        wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
        click('전체 선택');wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
        click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
        sample('after-edit',1)
        select_tab(2,current);current=2
        wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
        result['passes'].append('edit after dormant raster buffer release, independent selection preserved')
        sample('all-live',12)
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        page.wait_for_timeout(500)
        final=sample('closed',0)
        assert final['lifetime'] and all(v['alive']==0 for v in final['lifetime'].values()),final
        result['passes'].append('close all releases every tracked report')
        for delay in (2,5,10):
            page.wait_for_timeout(delay*1000)
            last=sample('closed-idle'+str(delay),0)
            assert all(v['alive']==0 for v in last['lifetime'].values()),last
        obs('EndLifetimeObservation')
        assert not result['errors'],result['errors']
        result['complete']=True
        print('CAPACITY114_PASS',os.environ['MODE'],[(x['phase'],x['managed']) for x in result['samples'] if x['phase']=='baseline' or x['phase'].startswith('closed')],flush=True)
    finally:
        (D/'result.json').write_text(json.dumps(result,indent=2))
        try:page.screenshot(path=str(D/'last.png'))
        except Exception:pass
        browser.close()
),route_index)
    page.on('pageerror',lambda e:result['errors'].append(str(e)))
    page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False):loc(t,regex).wait_for(timeout=90000)
        def click(t):loc(t).click()
        def choose(current,target):
            loc(current).scroll_into_view_if_needed();box=loc(current).bounding_box();assert box
            page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
            frame.locator('.opensilver-popup').filter(visible=True).get_by_text(target,exact=True).filter(visible=True).last.click()
        def obs(name):
            return frame.locator('body').evaluate("""async (element,name)=>{const rt=globalThis.getDotnetRuntime(0);const e=await rt.getAssemblyExports('MmsWebLab.Browser.dll');return await e.MmsWebLab.Browser.RuntimeDiagnostics[name]()}""",name)
        wait(r'검색 720 / 생성',True)
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        choose('10000','100000')
        obs('BeginLifetimeObservation')
        cdp=page.context.new_cdp_session(page)
        def sample(phase,n):
            for _ in range(2):
                cdp.send('HeapProfiler.collectGarbage')
                page.wait_for_timeout(80)
                managed=int(obs('ManagedHeapSnapshot').split('|')[0])
            lifetime={k:{'created':int(c),'alive':int(a)} for k,c,a in (v.split(':') for v in obs('LifetimeSnapshot').split(';') if v)}
            linear=frame.locator('body').evaluate("()=>globalThis.getDotnetRuntime(0)?.Module?.HEAPU8?.buffer?.byteLength??null")
            row={'phase':phase,'n':n,'managed':managed,'js':cdp.send('Runtime.getHeapUsage'),'dom':cdp.send('Memory.getDOMCounters'),'linear':linear,'lifetime':lifetime}
            row['retainedRasterBytes']=obs('RetainedRasterBytes')
            if phase in ('realized','after-edit'):
                assert 0<row['retainedRasterBytes']<=3000000,row
            if phase=='all-live':assert 0<=row['retainedRasterBytes']<=3000000,row
            if phase=='closed':assert row['retainedRasterBytes']==0,row
            result['samples'].append(row)
            (D/'result.json').write_text(json.dumps(result,indent=2))
            print('CAPACITY99',json.dumps(row),flush=True)
            return row
        sample('baseline',0)
        for i in range(12):click('Report 추가')
        wait(r'열린 Report 12 / 생성된 세션 0',True)
        def select_tab(n,current=None):
            title='Report-'+str(n)
            if current is None:
                frame.get_by_text(title,exact=True).filter(visible=True).last.click()
                return
            if current==n:return
            # Use the native header scroll buttons for clipped late entries.
            # The navigator's dropdown has a scrollable viewport, not all
            # rendered text nodes are reachable by a physical pointer.
            if n>=10:
                click('›|')
                frame.get_by_text(title,exact=True).filter(visible=True).last.click()
                return
            if n<=2:
                click('|‹')
                frame.get_by_text(title,exact=True).filter(visible=True).last.click()
                return
            popup=frame.locator('.opensilver-popup').filter(visible=True)
            # The selected title also occurs in the clipped tab strip. Use the
            # actual navigator adjacent to its fixed label, not those headers.
            toolbar=loc('탭 이동').locator('xpath=../..')
            selected=toolbar.get_by_text('Report-'+str(current),exact=True).filter(visible=True).last
            selected.scroll_into_view_if_needed()
            box=selected.bounding_box();assert box
            page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
            target=popup.get_by_text(title,exact=True).filter(visible=True).last
            target.wait_for(timeout=10000)
            def hit(node):
                return node.evaluate("""el=>{const r=el.getBoundingClientRect(); const h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!h && el.contains(h)}""")
            # A visible text node can be clipped by the native ComboBox viewport.
            # Deliver wheel to an actually reachable item, not the hidden target.
            for step in range(14):
                if hit(target):break
                visible=[]
                for idx in range(1,13):
                    item=popup.get_by_text('Report-'+str(idx),exact=True).filter(visible=True).last
                    if item.count() and hit(item):visible.append((idx,item))
                assert visible, "No pointer-reachable popup item"
                center,item=visible[len(visible)//2]
                bounds=item.bounding_box();assert bounds
                page.mouse.move(bounds['x']+bounds['width']/2,bounds['y']+bounds['height']/2)
                page.mouse.wheel(0,120 if n>center else -120)
                page.wait_for_timeout(200)
            assert hit(target), ('Popup remains clipped',n)
            target.click()
        current=None
        for n in range(1,13):
            select_tab(n,current);current=n
            wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
            wait('분석 갱신 완료');wait(r'^n=100,000 · μ',True)
            wait(r'열린 Report 12 / 생성된 세션 '+str(n)+r'\s*/',True)
            if n%2==1:
                click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            sample('realized',n)
        result['passes'].append('all 12 real reports realized at 100k each')
        for n in [1,2,5,6,11,12]:
            select_tab(n,current);current=n
            wait(r'전체 100,?000 / 선택 '+('100,?000' if n%2 else '0')+r' / 제외 0',True)
            wait('분석 갱신 완료')
        result['passes'].append('six revisited sessions retain independent selection')
        select_tab(1,current);current=1
        wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
        click('전체 선택');wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
        click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
        sample('after-edit',1)
        select_tab(2,current);current=2
        wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
        result['passes'].append('edit after dormant raster buffer release, independent selection preserved')
        sample('all-live',12)
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        page.wait_for_timeout(500)
        final=sample('closed',0)
        assert final['lifetime'] and all(v['alive']==0 for v in final['lifetime'].values()),final
        result['passes'].append('close all releases every tracked report')
        obs('EndLifetimeObservation')
        assert not result['errors'],result['errors']
        print('CAPACITY99_PASS',flush=True)
    finally:
        (D/'result.json').write_text(json.dumps(result,indent=2))
        try:page.screenshot(path=str(D/'last.png'))
        except Exception:pass
        browser.close()
