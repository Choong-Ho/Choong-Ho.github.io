from playwright.sync_api import sync_playwright
import json,sys
from pathlib import Path
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
rows=[];errors=[];cancellations=[]
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1440,'height':1100})
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
    page.goto('http://127.0.0.1:8765/mms/',wait_until='domcontentloaded')
    nav=page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
    if not nav.count():
        page.locator('.side-nav details[data-group="lab"] > summary').click()
        nav=page.locator('.side-nav [data-nav="lab-page"]').filter(visible=True)
    nav.first.click()
    page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
    frame=page.frame_locator('#wasm-host iframe')
    for count in (16,117,128):
        for cycle in range(4):
            order=(False,True) if cycle%2==0 else (True,False)
            pair={}
            for candidate in order:
                value=frame.locator('body').evaluate("""async (element, arg) => {
                    const e=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');
                    const d=e.MmsWebLab.Browser.RuntimeDiagnostics;
                    await new Promise(r=>setTimeout(r,20));
                    let start=performance.now(), last=start, gaps=[];
                    const id=setInterval(()=>{const now=performance.now();gaps.push(now-last);last=now;},4);
                    let raw;
                    try {
                        raw=await d.ProbeRbfPreparation(arg.candidate,arg.count);
                        const complete=performance.now();
                        await new Promise(r=>setTimeout(r,8));
                        return {raw,wallMs:complete-start,maxTimerGap:gaps.length?Math.max(...gaps):complete-start,ticks:gaps.length};
                    } finally {clearInterval(id);}
                }""",{'count':count,'candidate':candidate})
                parts=value.pop('raw').split('|')
                value.update({'count':count,'cycle':cycle,'warmup':cycle==0,'candidate':candidate,'prepareMs':float(parts[0]),'threadAllocatedBytes':int(parts[1]),'rbf':parts[2],'rmse':parts[3],'value':float(parts[4])})
                pair[candidate]=value
                rows.append(value)
                (out/'wasm-preparation.json').write_text(json.dumps({'chromium':browser.version,'rows':rows,'errors':errors},indent=2))
            assert pair[True]['rbf']==pair[False]['rbf'],pair
            assert abs(pair[True]['value']-pair[False]['value'])<=1e-10,pair
            if pair[True]['rmse']!='NaN':
                assert abs(float(pair[True]['rmse'])-float(pair[False]['rmse']))<=1e-10,pair
    for _ in range(4):
        r=frame.locator('body').evaluate("""async ()=>{const e=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return e.MmsWebLab.Browser.RuntimeDiagnostics.ProbeRbfPreparationCancellation(128)}""")
        cancellations.append(r)
    (out/'wasm-preparation.json').write_text(json.dumps({'chromium':browser.version,'rows':rows,'errors':errors,'cancellations':cancellations},indent=2))
    assert not errors,errors
    assert all(x.startswith('cancelled|') for x in cancellations),cancellations
    print('R17_WASM_RBF_PREPARATION_PASS',len(rows),cancellations,flush=True)
    browser.close()
