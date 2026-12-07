import json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
mode=sys.argv[1];out=Path('/tmp/focus-evidence');out.mkdir(exist_ok=True)
result={'mode':mode,'errors':[]}
with sync_playwright() as p:
    b=p.chromium.launch();page=b.new_page(viewport={'width':1440,'height':1100})
    page.on('pageerror',lambda e:result['errors'].append(str(e)))
    page.on('console',lambda e:result['errors'].append(e.text) if e.type=='error' else None)
    try:
        page.goto('http://127.0.0.1:8765/mms/#web-source-list',wait_until='domcontentloaded')
        files=page.locator('#web-code-files .code-file');files.first.wait_for()
        folders=page.locator('#web-code-files .project-node,#web-code-files .folder-node')
        initial=folders.evaluate_all('(nodes)=>nodes.map(n=>n.open)')
        filt=page.locator('#source-filter');only=page.locator('#source-review-only')
        only.check();filt.fill('BaseItemViewModel.cs')
        card=page.locator('#web-code-files .code-file:visible')
        expect(card).to_have_count(1);card.locator('summary').click()
        card.locator('.CodeMirror').wait_for()
        trigger=card.locator('.source-review button');trigger.click()
        page.locator('#inspectEditor .CodeMirror').wait_for()
        # Delay only the actual inline editor's fetch after modal close. Never
        # synthesize user selection or change the app's business state.
        page.evaluate("""()=>{const real=window.fetch.bind(window);window.__focusDelayStarted=0;window.__focusDelayCompleted=0;window.fetch=async (url,...args)=>{if(String(url).includes('/BaseItemViewModel.cs')){window.__focusDelayStarted++;await new Promise(r=>setTimeout(r,650));try{return await real(url,...args)}finally{window.__focusDelayCompleted++}}return real(url,...args)}}""")
        page.locator('#inspectClose').click()
        page.wait_for_function('window.__focusDelayStarted===1')
        filt.click();filt.fill('BaseItemViewModel')
        page.wait_for_function('window.__focusDelayCompleted===1')
        page.wait_for_function("()=>!!document.querySelector('#web-code-files .code-file:visible .CodeMirror')".replace(':visible','[open]'))
        page.wait_for_timeout(100)
        result['focus_after_fetch']=page.evaluate("document.activeElement?.id||document.activeElement?.textContent?.trim()?.slice(0,80)")
        result['focus_preserved']=page.evaluate("document.activeElement===document.getElementById('source-filter')")
        if mode=='before':
            assert not result['focus_preserved'], 'baseline stale-focus race was not reproduced'
        else:
            assert result['focus_preserved'],result
        # Actual user input and normal filter restoration, not a forced DOM write.
        filt.fill('');only.uncheck()
        expect(filt).to_have_value('')
        expect(page.locator('#source-count')).to_have_text('165 / 165개')
        result['tree_restored']=folders.evaluate_all('(nodes)=>nodes.map(n=>n.open)')==initial
        result['editor_count']=page.locator('#web-code-files .CodeMirror').count()
        if mode=='after':
            assert result['tree_restored'] and result['editor_count']==0,result
        assert not result['errors'],result
    finally:
        (out/(mode+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2))
        page.screenshot(path=str(out/(mode+'.png')));b.close()
print('FOCUS_DELAY_REPRODUCTION',json.dumps(result,ensure_ascii=False),flush=True)
