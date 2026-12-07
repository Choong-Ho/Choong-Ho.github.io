from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
marker="        mark('group focus exact visible colors and original ID selection; raw quadratic and cubic trend toggles')"
assert s.count(marker)==1
s=s.replace(marker,marker+'''
        # Focus is retained by composite group key after a partial exclusion.
        choose('Point','GroupLine')
        choose('모든 그룹',focus_name)
        drag_series();wait(r'전체 640 / 선택 '+str(len(focus_rect))+r' / 제외 0',True)
        click('제외');wait('계측 데이터 제외');click('확인');ready(640-len(focus_rect))
        partial_groups,partial_max,partial_points=series_oracle(focus_rect)
        wait(f'그룹 내 계측 순서 · 1 ~ {partial_max:,}')
        focus_control=frame.locator('[aria-label="표시 그룹"]').filter(visible=True).first
        focus_control.get_by_text(focus_name,exact=True).wait_for(timeout=15000)
        partial_pixels=check_series_overlay(partial_points,set())
        assert partial_pixels['colors'][0]>10 and all(n==0 for n in partial_pixels['colors'][1:]),partial_pixels
        click('전체 선택');wait(r'전체 '+str(640-len(focus_rect))+r' / 선택 '+str(640-len(focus_rect))+r' / 제외 '+str(len(focus_rect)),True)
        check_series_overlay(partial_points,focus_ids-focus_rect)
        click('전체 선택');wait(r'전체 '+str(640-len(focus_rect))+r' / 선택 0 / 제외 '+str(len(focus_rect)),True)
        click('복원');ready(640);focus_control.get_by_text(focus_name,exact=True).wait_for(timeout=15000)
        check_series_overlay(points,set())
        # Removing every member of the focused key must fall back to all groups,
        # without stale slot indices. Restoring the group does not invent a new focus.
        chart.scroll_into_view_if_needed();bb=chart.bounding_box();assert bb
        page.mouse.move(bb['x']+bb['width']*2/920,bb['y']+bb['height']*2/230);page.mouse.down()
        page.mouse.move(bb['x']+bb['width']*917/920,bb['y']+bb['height']*227/230,steps=8);page.mouse.up()
        wait(r'전체 640 / 선택 '+str(len(focus_ids))+r' / 제외 0',True)
        check_groups(sg,focus_ids);check_series_overlay(points,focus_ids)
        click('제외');wait('계측 데이터 제외');click('확인');ready(640-len(focus_ids))
        focus_control.get_by_text('모든 그룹',exact=True).wait_for(timeout=15000)
        removed_groups,removed_max,removed_points=series_oracle(focus_ids)
        check_groups(removed_groups,set());check_series_overlay(removed_points,set())
        click('복원');ready(640);focus_control.get_by_text('모든 그룹',exact=True).wait_for(timeout=15000)
        click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)
        check_series_overlay(points,set(raw_cd));check_groups(sg,set(raw_cd))
        choose('GroupLine','Point')
        mark('focused partial and complete group exclusion, key retention/fallback and restored exact selection')
''')
compile(s,str(p),'exec');p.write_text(s)
