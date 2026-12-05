from pathlib import Path
import json,re
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms100-preview');D.mkdir(exist_ok=True)
result={'samples':[],'errors':[],'passes':[]}
pattern=re.compile(r'검색 ([\d,]+) / 생성 ([\d,]+) / 캐시 (\d+) / 보간 ([\d,]+) / 색상 ([\d,]+) / 표시 (\d+) / 완료 (\d+) / 계산 (\d+) / 실패 (\d+) / 비가시 예상 ([\d,]+)/([\d,]+) KiB / 표시 예상 ([\d,]+) KiB')
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={'width':1200,'height':1050})
    page.on('pageerror',lambda e:result['errors'].append(str(e)))
    page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
    page.add_init_script("""if(window===window.top){window.__previewEvents=[];window.addEventListener('message',e=>{const f=document.querySelector('#wasm-host iframe');if(f&&e.source===f.contentWindow&&e.origin===location.origin&&['mms-lab-shell-ready','mms-lab-preview-state'].includes(e.data?.type))window.__previewEvents.push({type:e.data.type,state:e.data.state??null})})}""")
    try:
        page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
        frame=page.frame_locator('#wasm-host iframe')
        status=frame.get_by_text(pattern).filter(visible=True).first
        def loc(t):return frame.get_by_text(t,exact=True).filter(visible=True).first
        def click(t):loc(t).click()
        def settle(label):
            for _ in range(600):
                if status.count():
                    m=pattern.search(status.inner_text())
                    if m:
                        nums=[int(v.replace(',','')) for v in m.groups()]
                        found,created,cached,fields,colors,visible,ready,pending,failed,idle,budget,active=nums
                        assert idle<=budget and budget==384,nums
                        if visible>0 and ready==visible and pending==0 and failed==0:
                            row=dict(zip(('found','created','cached','fields','colors','visible','ready','pending','failed','idleKiB','budgetKiB','activeKiB'),nums))
                            row['phase']=label
                            result['samples'].append(row)
                            print('PREVIEW100',json.dumps(row),flush=True)
                            return row
                page.wait_for_timeout(100)
            raise AssertionError(('preview did not settle',label,status.inner_text()))
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        first=settle('initial')
        events=page.evaluate('window.__previewEvents')
        result['events']=events
        assert any(e['type']=='mms-lab-shell-ready' for e in events),events
        i=next(i for i,e in enumerate(events) if e['state']=='ready')
        assert any(e['type']=='mms-lab-shell-ready' for e in events[:i]),events
        assert first['ready']>0 and first['found']==720
        # Real decoded CDU preview is present, not a placeholder.
        def images():
            return frame.locator('body').evaluate("""async ()=>{const out=[];for(const i of document.images){if(!i.src.startsWith('data:image/png'))continue;try{await i.decode()}catch{continue}if(i.naturalWidth===72&&i.naturalHeight===72&&i.getBoundingClientRect().width>0)out.push(i.src)}return out}""")
        before=images();assert before
        result['passes'].append('same-origin shell signal precedes ready; actual CDU image decoded')
        # Native palette change must not rebuild numerical fields.
        current=loc('Thermal');current.scroll_into_view_if_needed();box=current.bounding_box();assert box
        page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
        frame.locator('.opensilver-popup').filter(visible=True).get_by_text('Blue',exact=True).filter(visible=True).last.click()
        for _ in range(200):
            after=images()
            if after and after!=before:break
            page.wait_for_timeout(100)
        else:raise AssertionError('actual palette pixels unchanged')
        changed=settle('palette')
        assert changed['fields']==first['fields'] and changed['colors']>=first['colors'],(first,changed)
        result['passes'].append('palette changes actual pixels without recomputing numerical field')
        for n in range(6):
            click('다음 페이지');page.wait_for_timeout(250)
            settle('next-'+str(n+1))
        for n in range(3):
            click('이전 페이지');page.wait_for_timeout(250)
            settle('previous-'+str(n+1))
        assert result['samples'][-1]['created']>first['created'],result
        result['passes'].append('paging preserves pinned visible maps and bounded inactive estimated cost')
        # Widening the visual tree may realize adjacent prefetch rows that are
        # clipped by the native scroll viewer. Shrink to a two-column view to
        # exercise actual inactive cache retention, then hit-test the card.
        page.set_viewport_size({'width':680,'height':1050})
        page.wait_for_timeout(400)
        narrow=settle('narrow')
        for n in range(2):
            click('다음 페이지')
            page.wait_for_timeout(250)
            settle('narrow-next-'+str(n+1))
        assert any(row['idleKiB']>0 for row in result['samples']),result
        candidates=frame.get_by_text('Report 열기 / 재사용',exact=True).filter(visible=True)
        target=None
        for candidate in candidates.all():
            if candidate.evaluate("""e=>{const r=e.getBoundingClientRect();const h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!h&&(e.contains(h)||e.parentElement.contains(h))}"""):
                target=candidate
                break
        assert target is not None,'No pointer-reachable preview card'
        target.click()
        page.get_by_text('실행 중 · Report 페이지',exact=True).wait_for(timeout=90000)
        loc('분석 갱신 완료').wait_for(timeout=90000)
        click('CDU 검색 및 미리보기')
        page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=90000)
        settle('return')
        result['passes'].append('report page does not misrepresent preview readiness; returning resumes visible preview')
        assert not result['errors'],result['errors']
        print('PREVIEW100_PASS',flush=True)
    finally:
        result['events']=page.evaluate('window.__previewEvents??[]')
        (D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        try:page.screenshot(path=str(D/'last.png'))
        except Exception:pass
        browser.close()
