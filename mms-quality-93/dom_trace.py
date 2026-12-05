from pathlib import Path
import json,re
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms-dom-trace');D.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1440,'height':1100})
    page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
    frame=page.frame_locator('#wasm-host iframe')
    def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
    def wait(t,regex=False):loc(t,regex).wait_for(timeout=90000)
    def click(t):loc(t).click()
    wait(r'검색 720 / 생성',True)
    page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
    frame.locator('body').evaluate("""()=>{window.__mmsTrace=[];window.__mmsPhase='open';const original=document.getElementByIdSafe;document.getElementByIdSafe=function(id){if(!document.getElementById(id)&&window.__mmsTrace.length<2000){window.__mmsTrace.push({id,phase:window.__mmsPhase,stack:new Error().stack})}return original.call(this,id)}}""")
    def phase(s):frame.locator('body').evaluate("(e,s)=>window.__mmsPhase=s",s)
    click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
    page.wait_for_timeout(300)
    phase('close')
    click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True);page.wait_for_timeout(500)
    phase('idle')
    report=frame.locator('body').evaluate("""()=>({calls:window.__mmsTrace,errors:document.interopErrors,refs:Object.keys(document.jsObjRef||{}).length})""")
    (D/'trace.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    from collections import Counter
    by=Counter((x['phase'],x['stack']) for x in report['calls'])
    print('DOM_TRACE',json.dumps([{'phase':k[0],'stack':k[1],'count':v} for k,v in by.most_common(12)],ensure_ascii=False),flush=True)
    browser.close()
