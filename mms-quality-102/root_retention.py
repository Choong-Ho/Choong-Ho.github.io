from pathlib import Path
import json,re,os
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms-root-retention');D.mkdir(exist_ok=True)
results={'cases':{},'errors':[]}
def save():
    (D/'result.json').write_text(json.dumps(results,indent=2))
def trial(browser,observe,count,cycles):
    name=f'ui-{count}-observe-{observe}'
    record=results['cases'][name]={'samples':[]}
    page=browser.new_page(viewport={'width':1440,'height':1100})
    page.on('pageerror',lambda e:results['errors'].append(str(e)))
    page.on('console',lambda m:results['errors'].append(m.text) if m.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False):loc(t,regex).wait_for(timeout=30000)
        def click(t):loc(t).click()
        def diagnostic(method):
            return frame.locator('body').evaluate("""async (e,m)=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return x.MmsWebLab.Browser.RuntimeDiagnostics[m]()}""",method)
        cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
        if observe:
            diagnostic('BeginLifetimeObservation')
            diagnostic('BeginVisualObservation')
        # Enter the actual report workspace first. The default count is 10000;
        # choose 1000 using the same actual native control as the regression.
        click('분석 Report')
        if count==1000:
            loc('10000').scroll_into_view_if_needed();box=loc('10000').bounding_box();assert box
            page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
            frame.locator('.opensilver-popup').filter(visible=True).get_by_text('1000',exact=True).filter(visible=True).last.click()
        def sample(label):
            # Collect managed and JS independently; no claims about total memory.
            a=diagnostic('ManagedHeapSnapshot')
            cdp.send('HeapProfiler.collectGarbage')
            b=diagnostic('ManagedHeapSnapshot')
            cdp.send('HeapProfiler.collectGarbage')
            metrics={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
            data={'label':label,'managedBeforeJS':int(a.split('|')[0]),'managedAfterJS':int(b.split('|')[0]),'gc':[int(x) for x in b.split('|')[1:]],'js':metrics.get('JSHeapUsedSize'),'nodes':metrics.get('Nodes'),'listeners':metrics.get('JSEventListeners'),'documents':metrics.get('Documents')}
            data['framework']=json.loads(diagnostic('FrameworkRetentionSnapshot'))
            if observe:
                data['lifetime']=diagnostic('LifetimeSnapshot')
                data['visuals']=diagnostic('VisualSnapshot')
            record['samples'].append(data);save();print('RETENTION',name,json.dumps(data),flush=True)
        sample('baseline')
        for i in range(cycles):
            click('Report 추가');wait(r'열린 Report 1 / 생성된 세션 0',True)
            frame.get_by_text(re.compile(r'^Report-\d+$')).filter(visible=True).first.click()
            wait(r'전체 '+('1,?000' if count==1000 else '100,?000')+r' / 선택 0 / 제외 0',True)
            wait('분석 갱신 완료')
            click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
            page.wait_for_timeout(250)
            sample(f'close-{i+1}')
        page.wait_for_timeout(1500);sample('idle-1500ms')
        page.wait_for_timeout(4500);sample('idle-6000ms')
        if observe:
            diagnostic('EndVisualObservation');diagnostic('EndLifetimeObservation')
            sample('observation-disabled')
        assert not results['errors'],results['errors']
        record['complete']=True
    finally:
        save()
        try:page.screenshot(path=str(D/(name+'.png')))
        except Exception:pass
        page.close()
with sync_playwright() as p:
    browser=p.chromium.launch()
    # Independent pages separate observation overhead and prevent cross-case cache reuse.
    for observe in (False,True):
        trial(browser,observe,1000,12)
    browser.close()
print('RETENTION_DIAGNOSTIC_COMPLETE',flush=True)
