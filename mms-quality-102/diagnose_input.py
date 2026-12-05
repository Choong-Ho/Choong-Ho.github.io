from pathlib import Path
import json,re,traceback,time
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms102-diagnostic');D.mkdir(exist_ok=True)
result={'schema':1,'cases':{},'errors':[]}
def save():
    (D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
def snap(page,name):
    try: page.screenshot(path=str(D/(name+'.png')))
    except Exception: pass
def trial(browser,name,width,fn):
    rec=result['cases'][name]={}
    page=browser.new_page(viewport={'width':width,'height':1100})
    page.on('pageerror',lambda e:result['errors'].append(str(e)))
    page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False,timeout=20000):loc(t,regex).wait_for(timeout=timeout)
        def click(t):loc(t).click()
        iframe=page.locator('#wasm-host iframe')
        f=iframe.content_frame
        root=f.locator('html')
        root.evaluate("""()=>{window.__mmsDiag=[];for(let type of ['pointerdown','mousedown','mouseup','click','dblclick','keydown','keyup','focusin','wheel','scroll']) document.addEventListener(type,e=>{let t=e.target;window.__mmsDiag.push({type:e.type,t:performance.now(),detail:e.detail,key:e.key,ctrl:e.ctrlKey,shift:e.shiftKey,tag:t.tagName,id:t.id,cls:String(t.className),text:(t.textContent||'').slice(0,80),x:e.clientX,y:e.clientY,delta:e.deltaY,active:document.activeElement?.id});if(window.__mmsDiag.length>500)window.__mmsDiag.shift()},true)}""")
        def trace():return root.evaluate('()=>window.__mmsDiag')
        def reset():root.evaluate('()=>{window.__mmsDiag=[]}')
        try: fn(page,frame,loc,wait,click,rec,trace,reset,root)
        finally:rec['tailEvents']=trace()
    except Exception:
        rec['exception']=traceback.format_exc()
        snap(page,name+'-exception')
    finally:
        save(); print('CASE',name,json.dumps({k:v for k,v in rec.items() if k not in ('tailEvents','trace','before','afterWheel','afterScroll','afterDrag','wheelRounds','allWheelEvents')},ensure_ascii=False)[:4000],flush=True)
        page.close()
def thumbnail(page,frame,loc,wait,click,rec,trace,reset,root):
    click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True);wait('분석 갱신 완료')
    click('썸네일 보기')
    def card(id):return frame.locator('span.opensilver-inline').filter(has_text=re.compile('^M-'+str(id)+'$')).filter(visible=True).locator('xpath=../..').filter(has=frame.get_by_text('원본',exact=True)).first
    def selected(n,t=10000):wait(r'전체 640 / 선택 '+str(n)+r' / 제외 0',True,t)
    pic=card(2).locator('img').first
    pic.click();selected(1)
    page.keyboard.press('ArrowRight');selected(1)
    page.keyboard.press('Control+ArrowRight');selected(1)
    page.keyboard.press('Control+Space');selected(2)
    page.keyboard.press('Enter')
    orig=frame.locator('[data-mms-original-window]');orig.wait_for(timeout=30000)
    wait(r'^\d[\d,]*/[\d,]+ · .*#6 /',True)
    frame.get_by_text('닫기',exact=True).filter(visible=True).last.click();orig.wait_for(state='detached')
    click('썸네일 보기')
    pic.click();selected(1)
    page.keyboard.press('Shift+ArrowRight');selected(2)
    page.keyboard.press('Shift+ArrowRight');selected(3)
    page.keyboard.press('Escape');selected(0)
    page.keyboard.press('Control+a');selected(320)
    page.keyboard.press('Escape');selected(0)
    reset();pic.click()
    try:selected(1,2500);rec['rapidSelection']=True
    except Exception:rec['rapidSelection']=False
    rec['trace']=trace()
    rec['originalWindowCount']=orig.count()
    rec['status']=root.evaluate("""()=>Array.from(document.querySelectorAll('span')).map(e=>e.textContent).filter(t=>/^전체 640 \/ 선택 /.test(t)).slice(0,5)""")
    snap(page,'thumbnail-rapid')
    if orig.count():
        frame.get_by_text('닫기',exact=True).filter(visible=True).last.click();orig.wait_for(state='detached')
    click('썸네일 보기');page.keyboard.press('Escape');selected(0)
    page.wait_for_timeout(900)
    reset();pic.click()
    try:selected(1,3000);rec['spacedSelection']=True
    except Exception:rec['spacedSelection']=False
    rec['spacedEvents']=trace()
    snap(page,'thumbnail-spaced')
def popup(page,frame,loc,wait,click,rec,trace,reset,root):
    # A fresh page removes thumbnail failure as a precondition.
    click('Report 열기 / 재사용');wait('분석 갱신 완료');click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
    for i in range(12):click('Report 추가')
    wait(r'열린 Report 12 / 생성된 세션 0',True)
    frame.get_by_text('Report-1',exact=True).filter(visible=True).last.click();wait('분석 갱신 완료')
    toolbar=loc('탭 이동').locator('xpath=../..')
    title=toolbar.get_by_text('Report-1',exact=True).filter(visible=True).last
    title.scroll_into_view_if_needed()
    box=title.bounding_box();assert box
    page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
    popup=frame.locator('.opensilver-popup').filter(visible=True)
    popup.first.wait_for(timeout=10000)
    target=popup.get_by_text('Report-12',exact=True).filter(visible=True).last
    target.wait_for(timeout=10000)
    def geom():
        return target.evaluate("""el=>{
          const rect=e=>{let r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
          let a=[],e=el;while(e&&a.length<20){let s=getComputedStyle(e);a.push({id:e.id,tag:e.tagName,cls:String(e.className),rect:rect(e),overflow:s.overflow,overflowY:s.overflowY,pointer:s.pointerEvents,top:e.scrollTop,client:e.clientHeight,height:e.scrollHeight});e=e.parentElement}
          let r=el.getBoundingClientRect(),h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
          return {ancestors:a,hit:h?{id:h.id,tag:h.tagName,cls:String(h.className),text:(h.textContent||'').slice(0,120),reachable:el.contains(h)}:null,popups:[...document.querySelectorAll('.opensilver-popup')].map(p=>({id:p.id,rect:rect(p),html:p.outerHTML.slice(0,16000)}))}
        }""")
    rec['before']=geom();snap(page,'popup-'+str(page.viewport_size['width'])+'-before')
    bounds=popup.get_by_text('Report-3',exact=True).filter(visible=True).last.bounding_box();assert bounds
    reset();page.mouse.move(bounds['x']+bounds['width']/2,bounds['y']+bounds['height']/2);page.mouse.wheel(0,1000);page.wait_for_timeout(300)
    rec['afterWheel']=geom();rec['wheelEvents']=trace();rec['wheelReachedPopup']=any(e['type']=='wheel' for e in rec['wheelEvents'])
    rec['wheelRounds']=[rec['afterWheel']]
    for _ in range(5):
        if rec['wheelRounds'][-1]['hit']['reachable']:break
        page.mouse.wheel(0,120);page.wait_for_timeout(200)
        rec['wheelRounds'].append(geom())
    rec['allWheelEvents']=trace()
    target.scroll_into_view_if_needed();rec['afterScroll']=geom()
    try:
        target.click(timeout=2000);wait(r'열린 Report 12 / 생성된 세션 2',True,5000);rec['nativeWheelClick']=True
    except Exception:
        rec['nativeWheelClick']=False;rec['nativeWheelFailure']=traceback.format_exc()
    snap(page,'popup-'+str(page.viewport_size['width'])+'-wheel')
    if not rec['nativeWheelClick']:
        # Keyboard access is a separate path, never a substitute for pointer reachability.
        if popup.count():
            reset();page.keyboard.press('End');page.keyboard.press('Enter')
            try:wait(r'열린 Report 12 / 생성된 세션 2',True,5000);rec['keyboardEndEnter']=toolbar.get_by_text('Report-12',exact=True).filter(visible=True).count()>0
            except Exception:rec['keyboardEndEnter']=False;rec['keyboardFailure']=traceback.format_exc()
            rec['keyboardEvents']=trace()
    rec['status']=root.evaluate("""()=>Array.from(document.querySelectorAll('span')).map(e=>e.textContent).filter(t=>/^열린 Report /.test(t)).slice(0,5)""")
    snap(page,'popup-'+str(page.viewport_size['width'])+'-final')
with sync_playwright() as p:
    browser=p.chromium.launch()
    trial(browser,'rapid_thumbnail',1440,thumbnail)
    trial(browser,'popup_1050',1050,popup)
    trial(browser,'popup_520',520,popup)
    browser.close()
save()
print('DIAGNOSTIC_COMPLETE',flush=True)
# Diagnostic is not a passing product acceptance test.
