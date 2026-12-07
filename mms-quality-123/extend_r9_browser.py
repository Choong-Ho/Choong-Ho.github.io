from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b,1)
edit("        observation('BeginLifetimeObservation')", "        observation('BeginLifetimeObservation')\n        observation('BeginVisualObservation')")
edit("        mark('actual histogram matches raw CD bins, selection, Ctrl toggle, exclusion, restoration and region selection')", """        mark('actual histogram matches raw CD bins, selection, Ctrl toggle, exclusion, restoration and region selection')
        # A native size change invalidates a captured coordinate system. The stale release must not select.
        click('전체 선택');wait(r'전체 640 / 선택 0 / 제외 0',True)
        chart.scroll_into_view_if_needed();before_box=chart.bounding_box();assert before_box
        page.mouse.move(before_box['x']+2,before_box['y']+2);page.mouse.down()
        try:
            page.mouse.move(before_box['x']+before_box['width']-2,before_box['y']+before_box['height']-2,steps=6)
            page.set_viewport_size({'width':1200,'height':1100})
            for _ in range(40):
                current_box=chart.bounding_box()
                if current_box and abs(current_box['width']-before_box['width'])>10:break
                page.wait_for_timeout(100)
            else:raise AssertionError(('chart did not resize',before_box,current_box))
            page.wait_for_timeout(250)
        finally:page.mouse.up()
        wait(r'전체 640 / 선택 0 / 제외 0',True)
        page.set_viewport_size({'width':1440,'height':1100})
        chart.scroll_into_view_if_needed();box=chart.bounding_box();assert box
        page.mouse.move(box['x']+2,box['y']+2);page.mouse.down();page.mouse.move(box['x']+box['width']-2,box['y']+box['height']-2,steps=6);page.mouse.up()
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        mark('captured chart gesture cancels on coordinate resize and fresh gesture succeeds')
""")
edit("        mark('four independent native map camera modes and zoom/reset status')", """        mark('four independent native map camera modes and zoom/reset status')
        surface=frame.locator('[aria-label="맵 분석 영역"]').filter(visible=True).first
        assert frame.locator('[aria-label="맵 분석 영역"]').filter(visible=True).count()==4
        surface.scroll_into_view_if_needed();bounds=surface.bounding_box();assert bounds
        def drag_map():
            page.mouse.move(bounds['x']+2,bounds['y']+2);page.mouse.down()
            page.mouse.move(bounds['x']+bounds['width']-2,bounds['y']+bounds['height']-2,steps=8);page.mouse.up()
        drag_map();wait(r'전체 640 / 선택 320 / 제외 0',True)
        page.keyboard.down('Control')
        try:drag_map()
        finally:page.keyboard.up('Control')
        wait(r'전체 640 / 선택 0 / 제외 0',True)
        click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)
        mark('shared gesture behavior selects actual wafer lot membership and Ctrl toggles without cross-lot selection')
        click('객체 관계 및 수명 보기');wait('전체 GUID 보기')
        click('전체 GUID 보기');wait('짧은 GUID 보기')
        click('현재 계수 갱신');click('짧은 GUID 보기');wait('전체 GUID 보기')
        click('객체 관계 및 수명 숨기기');wait('객체 관계 및 수명 보기')
        mark('View-only XAML inspector actions preserve state and explicit observation boundaries')
""")
edit("        observation('EndLifetimeObservation')", """        observation('EndLifetimeObservation')
        visual=None
        for _ in range(20):
            raw=observation('VisualSnapshot')
            visual={kind:{'created':int(created),'alive':int(alive)} for kind,created,alive in (part.split(':') for part in raw.split(';') if part)}
            if visual.get('PointerGestureBehavior',{}).get('created',0)>0 and visual['PointerGestureBehavior']['alive']==0:break
            page.wait_for_timeout(100)
        else:raise AssertionError(('pointer behavior lifetime',visual))
        (D/'pointer-behavior-lifetime.json').write_text(json.dumps(visual,indent=2))
        observation('EndVisualObservation')
        mark('actual shared pointer behavior instances are reclaimed after repeated Report close')""")
compile(s,str(p),'exec');p.write_text(s)
