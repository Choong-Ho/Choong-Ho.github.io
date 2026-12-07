from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
a="        mark('shared gesture behavior selects actual wafer lot membership and Ctrl toggles without cross-lot selection')"
assert s.count(a)==1
s=s.replace(a,'''        mark('shared gesture behavior selects actual wafer lot membership and Ctrl toggles without cross-lot selection')
        die_filter=frame.locator('[aria-label="Die 필터"]').filter(visible=True).first
        assert '전체 Die' in die_filter.inner_text(),die_filter.inner_text()
        # The center of synthetic Die 7 has x=0, y=-0.5*(2/6.8).
        surface.scroll_into_view_if_needed();bounds=surface.bounding_box();assert bounds
        page.wait_for_timeout(450)
        surface.dblclick(position={'x':bounds['width']/2,'y':bounds['height']*(1-.5*(2/6.8))/2})
        die_filter.get_by_text('Die 8',exact=True).wait_for(timeout=10000)
        ready(32)
        click('필터 초기화');ready(640)
        assert '전체 Die' in die_filter.inner_text()
        # Image mode Ctrl+drag is a region gesture, not the original-image click shortcut.
        choose('Heat','Image');wait('분석 갱신 완료')
        if not loc(r'전체 640 / 선택 0 / 제외 0',True).count():
            if not loc(r'전체 640 / 선택 640 / 제외 0',True).count():click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)
            click('전체 선택');wait(r'전체 640 / 선택 0 / 제외 0',True)
        surface.scroll_into_view_if_needed();bounds=surface.bounding_box();assert bounds
        page.keyboard.down('Control')
        try:drag_map()
        finally:page.keyboard.up('Control')
        wait(r'전체 640 / 선택 320 / 제외 0',True)
        assert not frame.get_by_text('현재 Job의 이미지 · 순환 탐색',exact=True).filter(visible=True).count()
        assert '전체 Die' in die_filter.inner_text()
        # A completed Ctrl+click in a populated die still opens the original-image window.
        surface.scroll_into_view_if_needed();bounds=surface.bounding_box();assert bounds
        page.keyboard.down('Control')
        try:surface.click(position={'x':bounds['width']/2,'y':bounds['height']*(1-.5*(2/6.8))/2})
        finally:page.keyboard.up('Control')
        wait('현재 Job의 이미지 · 순환 탐색')
        page.keyboard.press('Escape');loc('현재 Job의 이미지 · 순환 탐색').wait_for(state='hidden')
        choose('Image','Heat');wait('분석 갱신 완료')
        if not loc(r'전체 640 / 선택 640 / 제외 0',True).count():click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)
        mark('completed double click focuses the correct die; Ctrl region and Ctrl image click remain distinct')''')
# Anchor geometry of Die 7 (zero-based 7): x=(7%5-2)*cell=0; y=(7/5-1.5)*cell=-0.5*cell.
compile(s,str(p),'exec');p.write_text(s)
