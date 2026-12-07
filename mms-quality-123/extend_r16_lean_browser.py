from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
old='''        page.screenshot(path=str(D/'custom-group-angle.png'))'''
new='''        chart.scroll_into_view_if_needed();legend.scroll_into_view_if_needed()
        page.screenshot(path=str(D/'custom-group-angle.png'))'''
assert s.count(old)==1;s=s.replace(old,new)
old='''        toggle_group(0);expect_visibility(1);toggle_group(2);expect_visibility(2)
        check_series_overlay(current_points,shown)'''
new='''        toggle_group(0);expect_visibility(1);toggle_group(2);expect_visibility(2)
        # Native CheckBox input must still respond to keyboard after replacing
        # the default heavyweight template. Click gives actual keyboard focus.
        toggle_group(2);expect_visibility(1)
        page.keyboard.press('Space');expect_visibility(2)
        check_series_overlay(current_points,shown)'''
assert s.count(old)==1;s=s.replace(old,new)
compile(s,str(p),'exec');p.write_text(s)
