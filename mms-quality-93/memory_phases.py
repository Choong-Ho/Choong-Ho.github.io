from pathlib import Path
import json,re,time
from collections import defaultdict
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms-memory-phases');D.mkdir(exist_ok=True)
result={'samples':[],'errors':[]}
with sync_playwright() as p:
    b=p.chromium.launch()
    page=b.new_page(viewport={'width':1440,'height':1100})
    page.set_default_timeout(25000)
    page.on('pageerror',lambda e:result['errors'].append(str(e)))
    page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False):loc(t,regex).wait_for(timeout=90000)
        def click(t):loc(t).click()
        def tab(n):frame.get_by_text('Report-'+str(n),exact=True).filter(visible=True).last.click()
        def choose(current,target):
            loc(current).scroll_into_view_if_needed();box=loc(current).bounding_box();assert box
            page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
            frame.locator('.opensilver-popup').filter(visible=True).get_by_text(target,exact=True).filter(visible=True).last.click()
        def ready(n):
            wait('분석 갱신 완료')
            wait(r'^n='+f'{n:,}'+r' · μ',True)
        def obs(method):
            return frame.locator('body').evaluate("""async (element,name)=>{const runtime=globalThis.getDotnetRuntime(0);const exports=await runtime.getAssemblyExports('MmsWebLab.Browser.dll');return exports.MmsWebLab.Browser.RuntimeDiagnostics[name]()}""",method)
        wait(r'검색 720 / 생성',True)
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True);ready(640)
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        choose('10000','100000')
        cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
        obs('BeginLifetimeObservation')
        def sample(phase,iteration,empty):
            # Alternate collections of both heaps. A single managed collection followed by JS GC
            # can miss wrappers that become collectible only after the JS collection.
            values=[]
            for i in range(3):
                cdp.send('HeapProfiler.collectGarbage')
                page.wait_for_timeout(80)
                values.append(int(obs('ManagedHeapSnapshot').split('|')[0]))
            raw=obs('LifetimeSnapshot')
            lifetimes={k:{'created':int(c),'alive':int(a)} for k,c,a in (v.split(':') for v in raw.split(';') if v)}
            heap=cdp.send('Runtime.getHeapUsage');dom=cdp.send('Memory.getDOMCounters')
            linear=frame.locator('body').evaluate("""()=>globalThis.getDotnetRuntime(0)?.Module?.HEAPU8?.buffer?.byteLength??null""")
            d={'phase':phase,'iteration':iteration,'managedRounds':values,'managed':values[-1],'js':heap['usedSize'],'embedder':heap.get('embedderHeapUsedSize'),'backing':heap.get('backingStorageSize'),'wasmLinear':linear,'dom':dom,'lifetime':lifetimes}
            d['interop']=frame.locator('body').evaluate("""()=>{const refs=Object.values(document.jsObjRef||{});return {references:refs.length,nonNull:refs.filter(v=>v!=null).length,detachedElements:refs.filter(v=>v instanceof Element&&!v.isConnected).length,missingDomIds:Object.keys(document.interopErrors||{}).length,missingDomCalls:Object.values(document.interopErrors||{}).reduce((a,b)=>a+(Number(b)||0),0)}}""")
            if empty:assert all(x['alive']==0 for x in lifetimes.values()),d
            result['samples'].append(d)
            (D/'phase-samples.json').write_text(json.dumps(result,indent=2))
            print('MEMORY_PHASE',json.dumps(d),flush=True)
        def profile_start():
            cdp.send('HeapProfiler.startSampling',{'samplingInterval':16384})
        def profile_end(name):
            prof=cdp.send('HeapProfiler.stopSampling')['profile']
            (D/(name+'-js-sampling.json')).write_text(json.dumps(prof))
            by=defaultdict(int)
            def walk(node):
                f=node['callFrame'];by[(f.get('url',''),f.get('functionName',''),f.get('lineNumber',-1))]+=node['selfSize']
                for c in node.get('children',[]):walk(c)
            walk(prof['head'])
            result.setdefault('jsProfiles',{})[name]=[{'url':k[0],'function':k[1],'line':k[2],'sampledBytes':v} for k,v in sorted(by.items(),key=lambda x:-x[1])[:12]]
        sample('baseline',0,True)
        n=0
        profile_start()
        for i in range(6):
            click('Report 추가');n+=1
            wait(r'열린 Report 1 / 생성된 세션 0',True)
            click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
            sample('header-only',i+1,True)
        profile_end('headers')
        profile_start()
        for i in range(6):
            click('Report 추가');n+=1;tab(n)
            wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
            click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
            sample('realized-no-selection',i+1,True)
        profile_end('reports')
        profile_start()
        click('Report 추가');n+=1;tab(n);wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
        sample('one-report',0,False)
        for i in range(6):
            click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            click('전체 선택');wait(r'전체 100,?000 / 선택 0 / 제외 0',True)
            sample('one-report-select-clear',i+1,False)
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        sample('selection-report-closed',1,True);profile_end('selection')
        obs('EndLifetimeObservation')
        assert not result['errors'],result['errors']
        print('PHASE93_PASS',flush=True)
    finally:
        (D/'phase-samples.json').write_text(json.dumps(result,indent=2))
        page.screenshot(path=str(D/'last.png'))
        b.close()
