from pathlib import Path
import json,re,sys
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms97-memory-isolation');D.mkdir(exist_ok=True)
data={'samples':[],'errors':[]}
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1440,'height':1100})
    page.on('pageerror',lambda e:data['errors'].append(str(e)))
    page.on('console',lambda m:data['errors'].append(m.text) if m.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False):loc(t,regex).wait_for(timeout=90000)
        def click(t):loc(t).click()
        def obs(name,*args):
            return frame.locator('body').evaluate("""async (_,args)=>{const rt=globalThis.getDotnetRuntime(0);const e=await rt.getAssemblyExports('MmsWebLab.Browser.dll');return await e.MmsWebLab.Browser.RuntimeDiagnostics[args[0]](...args.slice(1))}""",[name,*args])
        wait(r'검색 720 / 생성',True)
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        cdp=page.context.new_cdp_session(page)
        cdp.send('Performance.enable')
        assert obs('ProbeReportPhase',0,640)==False
        obs('BeginLifetimeObservation')
        obs('BeginVisualObservation')
        def sample(stage,i):
            managed=[]
            for _ in range(3):
                cdp.send('HeapProfiler.collectGarbage')
                page.wait_for_timeout(80)
                managed.append(int(obs('ManagedHeapSnapshot').split('|')[0]))
            lifetime={k:{'created':int(c),'alive':int(a)} for k,c,a in (v.split(':') for v in obs('LifetimeSnapshot').split(';') if v)}
            assert all(x['alive']==0 for x in lifetime.values()),lifetime
            interop=frame.locator('body').evaluate("""()=>({missingDomIds:Object.keys(document.interopErrors||{}).length,missingDomCalls:Object.values(document.interopErrors||{}).reduce((a,b)=>a+(Number(b)||0),0),references:Object.keys(document.jsObjRef||{}).length})""")
            entry={'stage':stage,'iteration':i,'managedRounds':managed,'managed':managed[-1],'js':cdp.send('Runtime.getHeapUsage'),'dom':cdp.send('Memory.getDOMCounters'),'interop':interop,'lifetime':lifetime}
            entry['visual']={k:{'created':int(c),'alive':int(a)} for k,c,a in (v.split(':') for v in obs('VisualSnapshot').split(';') if v)}
            data['samples'].append(entry);(D/'samples.json').write_text(json.dumps(data,indent=2))
            print('ISOLATION97',json.dumps(entry),flush=True)
        sample('baseline',0)
        for stage in range(4,9):
            for iteration in range(6):
                assert obs('ProbeReportPhase',stage,100000)==True
                page.wait_for_timeout(150)
                sample(stage,iteration+1)
        obs('EndLifetimeObservation')
        obs('EndVisualObservation')
        assert not data['errors'],data['errors']
        assert all(s['interop']['missingDomIds']==0 for s in data['samples'])
        print('ISOLATION97_PASS',flush=True)
    finally:
        (D/'samples.json').write_text(json.dumps(data,indent=2))
        try:page.screenshot(path=str(D/'last.png'))
        except Exception:pass
        browser.close()
