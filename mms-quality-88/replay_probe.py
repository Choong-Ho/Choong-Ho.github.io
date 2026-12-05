from pathlib import Path
import sys
suite=sys.argv[1]
p=Path('/tmp/integration88/browser.py')
s=p.read_text()
start="        mark('actual same-origin runtime ready and CDU field')"
i=s.index(start)+len(start)
end=s.index('    finally:\n')
prefix=s[:i]+'\n'
suffix=s[end:]
body=r'''
        click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True);ready(640)
'''
if suite=='input':
    body+=r'''
        click('썸네일 보기')
        card=frame.locator('[data-measurement-id="2"]').filter(visible=True).first
        card.wait_for();card.get_by_text('원본',exact=True).click()
        original=frame.locator('[data-mms-original-window]');original.wait_for()
        label=original.get_by_text(re.compile(r'^\d[\d,]*/[\d,]+ · ')).filter(visible=True).first
        assert '#2 /' in label.inner_text()
        label.click();page.keyboard.press('ArrowRight');wait(r'^2/318 · .*#4 /',True)
        page.keyboard.press('ArrowLeft');wait(r'^1/318 · .*#2 /',True)
        original.evaluate("""root=>{const doc=root.ownerDocument;const log=[];window.__mmsProbeLog=log;
          for(const type of ['pointerdown','pointerup','pointercancel','gotpointercapture','lostpointercapture','mousedown','mouseup','click','focusin','focusout','mouseover','mouseout']) doc.addEventListener(type,e=>{if(root.contains(e.target)||type.includes('capture'))log.push({type,t:performance.now(),tag:e.target?.tagName,cls:e.target?.className?.toString().slice(0,120),active:doc.__mmsActiveOriginalWindow===root,buttons:e.buttons});},true);}""")
        image=original.locator('img').first;image.hover()
        nav=image.locator('xpath=../following-sibling::div').filter(visible=True);nav.nth(1).wait_for(state='visible')
        box=nav.last.bounding_box();assert box
        start_index=int(label.inner_text().split('/')[0])
        page.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
        page.mouse.down()
        samples=[]
        for _ in range(12):
            page.wait_for_timeout(125)
            samples.append(int(label.inner_text().split('/')[0]))
        page.mouse.up();page.wait_for_timeout(400)
        after=int(label.inner_text().split('/')[0])
        trace=original.evaluate('()=>window.__mmsProbeLog')
        (D/'hold-trace.json').write_text(json.dumps({'before':start_index,'held':samples,'released':after,'events':trace},ensure_ascii=False,indent=2))
        if max(samples+[after])-start_index>=2 and after==samples[-1]:
            mark('native hold repeats and release stops')
        else:
            errors.append('hold repeat/release contract failed: '+str((start_index,samples,after)))
        # A real click outside the non-modal window must remove keyboard ownership.
        outer=original.bounding_box();assert outer
        page.mouse.click(max(20,outer['x']-32),outer['y']+outer['height']/2)
        page.keyboard.press('ArrowRight');page.wait_for_timeout(200)
        assert int(label.inner_text().split('/')[0])==after
        assert not original.evaluate('root=>document.__mmsActiveOriginalWindow===root')
        mark('outside click deactivates original window and leaves its image unchanged')
        label.click();page.keyboard.press('Escape')
        original.wait_for(state='detached');assert frame.locator('body').evaluate("()=>!document.__mmsActiveOriginalWindow")
        mark('reactivation and close remove document input ownership')
        # Input lifetime regression after changes, with independent hold failure preserved.
        for cycle in range(12):
            click('썸네일 보기');card.wait_for();card.get_by_text('원본',exact=True).click();original.wait_for()
            label.click();page.keyboard.press('ArrowRight');wait(r'^2/318 · .*#4 /',True)
            page.keyboard.press('Escape');original.wait_for(state='detached')
            assert frame.locator('body').evaluate("()=>!document.__mmsActiveOriginalWindow")
        mark('12 real reopen, navigation and close input cleanup cycles')
'''
elif suite=='tabs':
    body+=r'''
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        page.set_viewport_size({'width':1050,'height':1100})
        choose('10000','1000')
        for _ in range(12):click('Report 추가')
        wait(r'열린 Report 12 / 생성된 세션 0',True)
        begin=loc('|‹');end=loc('›|');end.click()
        last=loc('Report-12');last.click();wait(r'전체 1,?000 / 선택 0 / 제외 0',True)
        click('전체 선택');wait(r'전체 1,?000 / 선택 1,?000 / 제외 0',True)
        begin.click();loc('Report-1').click();wait(r'전체 1,?000 / 선택 0 / 제외 0',True)
        end.click();last.click();wait(r'전체 1,?000 / 선택 1,?000 / 제외 0',True)
        mark('12 lazy headers, actual endpoint scrolling, selection retention')
        combo=frame.get_by_text('Report-12',exact=True).filter(visible=True).first
        combo.scroll_into_view_if_needed();box=combo.bounding_box();assert box
        page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
        popup=frame.locator('.opensilver-popup').filter(visible=True)
        if popup.count()==0:frame.get_by_text('Report-12',exact=True).filter(visible=True).last.click()
        popup.get_by_text('Report-6',exact=True).filter(visible=True).last.click()
        wait(r'전체 1,?000 / 선택 0 / 제외 0',True)
        for _ in range(40):
            center=(begin.bounding_box()['x']+end.bounding_box()['x']+end.bounding_box()['width'])/2
            positions=[t.bounding_box() for t in frame.get_by_text('Report-6',exact=True).filter(visible=True).all()]
            distances=[abs(q['x']+q['width']/2-center) for q in positions if q]
            if distances and min(distances)<36:break
            page.wait_for_timeout(100)
        else:raise AssertionError(('middle header not centered',positions,center))
        (D/'tab-center.json').write_text(json.dumps({'center':center,'positions':positions,'distances':distances}))
        page.screenshot(path=str(D/'tab-center.png'))
        mark('actual middle tab centered through navigator')
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
'''
elif suite=='memory':
    body+=r'''
        click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True)
        choose('10000','100000')
        cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
        def resources():
            raw=frame.locator('body').evaluate("""async ()=>{const runtime=globalThis.getDotnetRuntime(0);const exports=await runtime.getAssemblyExports('MmsWebLab.Browser.dll');return exports.MmsWebLab.Browser.RuntimeDiagnostics.ManagedHeapSnapshot()}""")
            parts=[int(x) for x in raw.split('|')];assert len(parts)==4 and parts[0]>0
            cdp.send('HeapProfiler.collectGarbage')
            values={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
            return {'ManagedLiveBytes':parts[0],**{k:values.get(k) for k in ('JSHeapUsedSize','Nodes','JSEventListeners','Documents')}}
        samples=[resources()]
        seq=0
        for cycle in range(3):
            first=f'Report-{seq+1}';second=f'Report-{seq+2}';seq+=2
            click('Report 추가');click('Report 추가')
            wait(r'열린 Report 2 / 생성된 세션 0',True)
            loc(first).click();wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
            click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            loc(second).click();wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
            loc(first).click();wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True);page.wait_for_timeout(300)
            samples.append(resources())
            (D/'multi-report-lifecycle.json').write_text(json.dumps(samples,indent=2))
        mark('3 cycles with 2 simultaneous 100k reports, selection retention and complete UI removal')
        print('MULTI_REPORT_RESOURCES',json.dumps(samples),flush=True)
'''
else:raise ValueError(suite)
p.with_name('probe.py').write_text(prefix+body+'\n        assert not errors,errors\n        print("MMS88_INDEPENDENT_PROBE_PASS",flush=True)\n'+suffix)
