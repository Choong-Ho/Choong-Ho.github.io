from pathlib import Path
import json,re
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms103-input');D.mkdir(exist_ok=True)
result={'passes':[],'errors':[],'managedInput':[],'browserInput':[]}
def save():
    (D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1440,'height':1100})
    page.on('pageerror',lambda e:result['errors'].append(str(e)))
    def console(m):
        if 'INPUT103_' in m.text:result['managedInput'].append(m.text)
        if m.type=='error':result['errors'].append(m.text)
    page.on('console',console)
    try:
        page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
        frame=page.frame_locator('#wasm-host iframe')
        def loc(t,regex=False):return frame.get_by_text(re.compile(t) if regex else t,exact=not regex).filter(visible=True).first
        def wait(t,regex=False):loc(t,regex).wait_for(timeout=20000)
        def click(t):loc(t).click()
        def selected(n):wait(r'전체 640 / 선택 '+str(n)+r' / 제외 0',True)
        def mark(t):
            result['passes'].append(t);print('INPUT103',t,flush=True);save()
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        frame.locator('body').evaluate("""async ()=>{const x=await globalThis.getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');x.MmsWebLab.Browser.RuntimeDiagnostics.TraceThumbnailPointer(true);window.__input103=[];for (const type of ['pointerdown','mousedown','dblclick','keydown']) document.addEventListener(type,e=>window.__input103.push({type,detail:e.detail,key:e.key,t:performance.now(),tag:e.target.tagName}),true)}""")
        click('Report 열기 / 재사용');selected(0);wait('분석 갱신 완료')
        click('썸네일 보기')
        def card(id):
            return frame.locator('span.opensilver-inline').filter(has_text=re.compile('^M-'+str(id)+'$')).filter(visible=True).locator('xpath=../..').filter(has=frame.get_by_text('원본',exact=True)).first
        picture=card(2).locator('img').first
        original=frame.locator('[data-mms-original-window]')
        picture.click();selected(1)
        page.keyboard.press('ArrowRight');selected(1)
        page.keyboard.press('Control+ArrowRight');selected(1)
        page.keyboard.press('Control+Space');selected(2)
        page.keyboard.press('Enter');original.wait_for(timeout=30000)
        wait(r'^\d[\d,]*/[\d,]+ · .*#6 /',True)
        mark('ordinary arrow selection, Ctrl focus and toggle, Enter exact ID 6')
        frame.get_by_text('닫기',exact=True).filter(visible=True).last.click();original.wait_for(state='detached')
        click('썸네일 보기')
        picture.click();selected(1)
        page.keyboard.press('Shift+ArrowRight');selected(2)
        page.keyboard.press('Shift+ArrowRight');selected(3)
        page.keyboard.press('Escape');selected(0)
        page.keyboard.press('Control+a');selected(320)
        page.keyboard.press('Escape');selected(0)
        mark('Shift extension and Ctrl+A scoped to owning job')
        # Do not add a sleep to the failed original scenario.
        picture.click();selected(1);assert original.count()==0
        assert any('native=2 normalized=1' in x or 'native=3 normalized=1' in x for x in result['managedInput']),result['managedInput']
        mark('rapid keyboard-to-same-image single click selects even with stale native count')
        card(4).locator('img').first.click(modifiers=['Control']);selected(2)
        card(6).locator('img').first.click(modifiers=['Shift']);selected(2)
        page.keyboard.press('Escape');selected(0)
        mark('actual pointer Ctrl toggle and Shift range without artificial spacing')
        picture.dblclick();original.wait_for(timeout=10000)
        wait(r'^\d[\d,]*/[\d,]+ · .*#2 /',True)
        assert any('id=2' in x and 'normalized=2' in x and 'serial=' in x for x in result['managedInput'])
        mark('actual double click still opens exact image ID 2')
        frame.get_by_text('닫기',exact=True).filter(visible=True).last.click();original.wait_for(state='detached')
        click('썸네일 보기')
        picture.click();selected(1)
        page.keyboard.press('Escape');selected(0)
        picture.click();selected(1);assert original.count()==0
        mark('immediate single click after clear does not open original')
        assert not result['errors'],result['errors']
        print('INPUT103_PASS',flush=True)
    finally:
        try:result['browserInput']=frame.locator('body').evaluate('()=>window.__input103||[]')
        except Exception:pass
        save()
        try:page.screenshot(path=str(D/'last.png'))
        except Exception:pass
        browser.close()
