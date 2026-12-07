from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
marker="        mark('focused partial and complete group exclusion, key retention/fallback and restored exact selection')"
assert s.count(marker)==1
s=s.replace(marker,marker+'''
        # Independent wafer coordinates: same synthetic site on the wafer map,
        # not die-local coordinates or the ordinal raster.
        import math
        def spatial_x(member,mode):
            lot=member%2;die=member//2%20
            sites=1+(die+lot*3)%6
            site=member//40%sites
            grid=(site*5+die*3+lot)%16
            cell=2/6.8
            x=(die%5-2)*cell+((grid%4+.5)/4-.5)*cell*.84
            y=(die//5-1.5)*cell+((grid//4+.5)/4-.5)*cell*.70
            radius=math.hypot(x,y)
            if mode=='Distance':return radius
            angle=math.degrees(math.acos(max(-1,min(1,y/radius))))
            return 360-angle if x<0 else angle
        spatial_titles={'Distance':'웨이퍼 중심 거리 · 반경 비율 (R)','Angle':'웨이퍼 각도 · +Y 기준, +X 방향 증가 (°)'}
        def spatial_points(mode,excluded=()):
            limit=1 if mode=='Distance' else 360
            return {member:(round(36+spatial_x(member,mode)/limit*865),max(0,min(229,round(25+(36-cd)*22.5)))) for member,cd in raw_cd.items() if member not in excluded}
        def wait_spatial(mode):
            wait(spatial_titles[mode]);frame.locator('[aria-label="공간 분석 준비 상태"]').filter(visible=True).wait_for(state='hidden',timeout=90000)
        def spatial_ticks(mode):
            axis=frame.locator('[aria-label="공간 분석 눈금"]').filter(visible=True).first
            chart.scroll_into_view_if_needed();bb=chart.bounding_box();assert bb
            labels=['0','0.25','0.5','0.75','1'] if mode=='Distance' else ['0°','90°','180°','270°','360°']
            for i,label in enumerate(labels):
                tick=axis.get_by_text(label,exact=True).filter(visible=True).first
                tick.wait_for(timeout=15000);tb=tick.bounding_box();assert tb
                pixel=round(36+865*i/4)
                assert abs(tb['x']+tb['width']/2-(bb['x']+pixel*bb['width']/920))<=4,(mode,label,tb,bb)
        def drag_spatial(left,right):
            chart.scroll_into_view_if_needed();bb=chart.bounding_box();assert bb
            page.mouse.move(bb['x']+left*bb['width']/920,bb['y']+3*bb['height']/230);page.mouse.down()
            page.mouse.move(bb['x']+right*bb['width']/920,bb['y']+227*bb['height']/230,steps=8);page.mouse.up()
        choose('Point','Distance');wait_spatial('Distance');spatial_ticks('Distance')
        distance_points=spatial_points('Distance')
        check_series_overlay(distance_points,set(raw_cd));check_groups(sg,set(raw_cd))
        assert all(n>10 for n in series_pixels()['colors']),series_pixels()['colors']
        # Focus affects only the display and input, not the current Report selection.
        choose('모든 그룹',focus_name);check_series_overlay(distance_points,focus_ids)
        assert all(n==0 for n in series_pixels()['colors'][1:])
        check_groups(sg,set(raw_cd))
        # Weighted raw regression is independently calculated over all original
        # members, including repeated physical X positions.
        spatial_base=base_image();click('그룹별 선형 추세선')
        spatial_vals=[raw_cd[i] for i in first_group['ids']]
        spatial_xs=[spatial_x(i,'Distance') for i in first_group['ids']]
        sxm=sum(spatial_xs)/len(spatial_xs);sym=sum(spatial_vals)/len(spatial_vals)
        sxx=sum((x-sxm)**2 for x in spatial_xs);syy=sum((v-sym)**2 for v in spatial_vals)
        sxy=sum((x-sxm)*(v-sym) for x,v in zip(spatial_xs,spatial_vals))
        expected_trend=f"{focus_name} · ΔCD/R {sxy/sxx:.4f} · R² {sxy*sxy/(sxx*syy):.4f}"
        for _ in range(50):
            actual=' '.join(trend_text.inner_text().split())
            if actual==expected_trend and base_image()!=spatial_base:break
            page.wait_for_timeout(100)
        else:raise AssertionError(('distance raw trend',actual,expected_trend))
        choose('선형','2차')
        wait(r'2차 추세 · R²',True)
        check_series_overlay(distance_points,focus_ids)
        page.screenshot(path=str(D/'spatial-distance.png'))
        click('그룹별 2차 추세선');choose('2차','선형')
        xs=sorted({distance_points[i][0] for i in focus_ids})
        assert len(xs)>6
        dl=(xs[1]+xs[2])/2;dr=(xs[-3]+xs[-2])/2
        spatial_selected={i for i in focus_ids if dl<=distance_points[i][0]<=dr}
        assert 0<len(spatial_selected)<len(focus_ids)
        drag_spatial(dl,dr)
        wait(r'전체 640 / 선택 '+str(len(spatial_selected))+r' / 제외 0',True)
        check_groups(sg,spatial_selected);check_series_overlay(distance_points,spatial_selected)
        page.keyboard.down('Control')
        try:drag_spatial(dl,dr)
        finally:page.keyboard.up('Control')
        wait(r'전체 640 / 선택 0 / 제외 0',True);check_series_overlay(distance_points,set())
        # Cross-mode switch keeps a selected subset and exact focused overlay.
        drag_spatial(dl,dr);wait(r'전체 640 / 선택 '+str(len(spatial_selected))+r' / 제외 0',True)
        choose('Distance','Angle');wait_spatial('Angle');spatial_ticks('Angle')
        angle_points=spatial_points('Angle')
        check_series_overlay(angle_points,spatial_selected);check_groups(sg,spatial_selected)
        focus_control.get_by_text(focus_name,exact=True).wait_for(timeout=15000)
        # Scope replacement must cancel the old spatial request and reproject
        # the new scope while retaining the existing focus key.
        click('제외');wait('계측 데이터 제외');click('확인');ready(640-len(spatial_selected));wait_spatial('Angle')
        reduced_points=spatial_points('Angle',spatial_selected)
        reduced_groups=group_oracle(spatial_selected)
        focus_control.get_by_text(focus_name,exact=True).wait_for(timeout=15000)
        check_series_overlay(reduced_points,set());check_groups(reduced_groups,set())
        click('전체 선택');wait(r'전체 640 / 선택 '+str(640-len(spatial_selected))+r' / 제외 '+str(len(spatial_selected)),True)
        check_series_overlay(reduced_points,focus_ids-spatial_selected)
        click('전체 선택');wait(r'전체 640 / 선택 0 / 제외 '+str(len(spatial_selected)),True)
        click('복원');ready(640);wait_spatial('Angle');check_series_overlay(angle_points,set())
        focus_control.get_by_text(focus_name,exact=True).wait_for(timeout=15000)
        choose(focus_name,'모든 그룹')
        click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)
        check_series_overlay(angle_points,set(raw_cd));check_groups(sg,set(raw_cd))
        # Exact overlapping hit on a visible physical pixel. Select every ID at
        # that pixel (including repeated sites); don't collapse it to one row.
        from collections import defaultdict
        overlaps=defaultdict(set)
        for member,xy in angle_points.items():overlaps[xy].add(member)
        xy,members=max(overlaps.items(),key=lambda item:len(item[1]))
        assert len(members)>1
        chart.scroll_into_view_if_needed();bb=chart.bounding_box();assert bb
        page.mouse.click(bb['x']+xy[0]*bb['width']/920,bb['y']+xy[1]*bb['height']/230)
        wait(r'전체 640 / 선택 '+str(len(members))+r' / 제외 0',True)
        check_series_overlay(angle_points,members);check_groups(sg,members)
        page.screenshot(path=str(D/'spatial-angle-selected.png'))
        choose('Angle','GroupLine');check_series_overlay(points,members)
        choose('GroupLine','Point')
        # Return to the existing regression's exact selected state.
        drag_spatial(2,917);wait(r'전체 640 / 선택 640 / 제외 0',True)
        mark('actual Distance and Angle geometry, axis alignment, raw trends, focused hit and exclusion restore')
''')
# Add spatial mode switching and release in the existing 100k report loop.
# Use the same user interactions and selected IDs, not a separate synthetic UI.
marker2="            active_selected=resources()"
assert s.count(marker2)==1
s=s.replace(marker2,marker2+'''
            if cycle==3:
                # A request can be superseded without touching the Report selection.
                choose('Point','Distance');choose('Distance','Angle')
                wait_spatial('Angle');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
                choose('Angle','Point');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
                mark('100k spatial request supersession and selection preservation')
''')
compile(s,str(p),'exec');p.write_text(s)
