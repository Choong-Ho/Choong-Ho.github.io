from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
marker="        mark('actual Distance and Angle geometry, axis alignment, raw trends, focused hit and exclusion restore')"
assert s.count(marker)==1
s=s.replace(marker,marker+'''
        # A display combination is not a Report selection or a data filter.
        choose('Point','GroupLine')
        sg,maximum,points=series_oracle()
        names=[f"Job {g['key'][0]} / G {g['key'][1]}" for g in sg]
        visibility=frame.locator('[aria-label="표시 그룹 현황"]').filter(visible=True).first
        def expect_visibility(n):
            for _ in range(60):
                if visibility.inner_text().strip()==f'표시 그룹 {n} / 6 · Report 선택과 독립':return
                page.wait_for_timeout(100)
            raise AssertionError(('visible group count',n,visibility.inner_text()))
        def toggle_group(i):
            toggle=frame.locator('[aria-label="그룹 표시 '+names[i]+'"]').filter(visible=True).first
            toggle.scroll_into_view_if_needed();toggle.click()
        expect_visibility(6)
        for i in [1,3,4,5]:
            toggle_group(i);expect_visibility(6-[1,3,4,5].index(i)-1)
        shown=set(sg[0]['ids'])|set(sg[2]['ids'])
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        actual=check_series_overlay(points,shown)
        assert all((n>0)==(i in (0,2)) for i,n in enumerate(actual['colors'])),actual['colors']
        check_groups(sg,set(raw_cd))
        focus_control.get_by_text('사용자 조합',exact=True).wait_for(timeout=15000)
        for current,target in [('GroupLine','Distance'),('Distance','Angle')]:
            choose(current,target);wait_spatial(target);expect_visibility(2)
            current_points=spatial_points(target)
            check_series_overlay(current_points,shown)
            drag_spatial(2,917);wait(r'전체 640 / 선택 '+str(len(shown))+r' / 제외 0',True)
            check_groups(sg,shown);check_series_overlay(current_points,shown)
            click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)
        page.screenshot(path=str(D/'custom-group-angle.png'))
        # Explicit empty projection retains the Report selection and rejects chart input.
        toggle_group(0);expect_visibility(1)
        toggle_group(2);expect_visibility(0)
        check_series_overlay(current_points,set());wait(r'전체 640 / 선택 640 / 제외 0',True)
        drag_spatial(2,917);wait(r'전체 640 / 선택 640 / 제외 0',True)
        toggle_group(0);expect_visibility(1);toggle_group(2);expect_visibility(2)
        check_series_overlay(current_points,shown)
        choose('사용자 조합','모든 그룹');expect_visibility(6)
        check_series_overlay(current_points,set(raw_cd))
        choose('Angle','GroupLine');check_series_overlay(points,set(raw_cd))
        choose('GroupLine','Point')
        # Collect after mode exit while the same Report remains open.
        def spatial_lifetime():
            raw=observation('VisualSnapshot')
            return {kind:{'created':int(created),'alive':int(alive)} for kind,created,alive in (part.split(':') for part in raw.split(';') if part)}
        for _ in range(30):
            spatial_alive=spatial_lifetime().get('SpatialGroupSeriesIndex',{})
            if spatial_alive.get('created',0)>0 and spatial_alive['alive']==0:break
            page.wait_for_timeout(100)
        else:raise AssertionError(('spatial lifetime in open Report',spatial_alive))
        (D/'spatial-open-report-lifetime.json').write_text(json.dumps(spatial_alive,indent=2))
        mark('custom two-group visibility across ordinal distance angle, empty projection and actual open Report spatial release')
''')
# Ensure visual lifetime also after the 100k preparation supersession.
s=s.replace("        (D/'pointer-behavior-lifetime.json').write_text(json.dumps(visual,indent=2))", "        assert visual.get('SpatialGroupSeriesIndex',{}).get('created',0)>0 and visual['SpatialGroupSeriesIndex']['alive']==0,visual\n        (D/'pointer-behavior-lifetime.json').write_text(json.dumps(visual,indent=2))")
compile(s,str(p),'exec');p.write_text(s)
