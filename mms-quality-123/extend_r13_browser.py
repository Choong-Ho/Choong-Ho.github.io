from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
marker="        mark('actual ordinal tick positions, group trend raw oracle, raster toggle and global trend isolation')"
assert s.count(marker)==1
s=s.replace(marker,marker+'''
        # Focus is a projection, not a filter or another Report selection owner.
        choose('Point','GroupLine')
        sg,maximum,points=series_oracle()
        first_group=sg[0]
        focus_name=f"Job {first_group['key'][0]} / G {first_group['key'][1]}"
        focus_ids=set(first_group['ids'])
        focus_rect={i for i in focus_ids if i in selected_series}
        choose('모든 그룹',focus_name)
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        focused_pixels=check_series_overlay(points,focus_ids)
        assert focused_pixels['colors'][0]>10 and all(n==0 for n in focused_pixels['colors'][1:]),focused_pixels
        check_groups(sg,set(raw_cd))
        # Changing the display leaves all selected IDs intact. Switching back restores every overlay.
        choose(focus_name,'모든 그룹')
        check_series_overlay(points,set(raw_cd))
        choose('모든 그룹',focus_name)
        drag_series()
        wait(r'전체 640 / 선택 '+str(len(focus_rect))+r' / 제외 0',True)
        check_groups(sg,focus_rect);check_series_overlay(points,focus_rect)
        page.keyboard.down('Control')
        try:drag_series()
        finally:page.keyboard.up('Control')
        wait(r'전체 640 / 선택 0 / 제외 0',True)
        check_series_overlay(points,set())
        click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)
        check_series_overlay(points,focus_ids)
        # The group checkbox's actual content changes with degree. Fit a separate
        # orthogonal oracle from the raw CD values and compare the displayed R².
        vals=[raw_cd[i] for i in first_group['ids']]
        ts=[2*i/(len(vals)-1)-1 for i in range(len(vals))]
        mean=sum(vals)/len(vals)
        yy=sum((v-mean)**2 for v in vals)
        s2=sum(t*t for t in ts);s4=sum(t**4 for t in ts)
        basis=[[t for t in ts],[t*t-s2/len(ts) for t in ts],[t**3-s4/s2*t for t in ts]]
        def expected_poly_r2(degree):
            explained=sum(sum(b*(v-mean) for b,v in zip(col,vals))**2/sum(b*b for b in col) for col in basis[:degree])
            return explained/yy
        focused_base=base_image()
        choose('선형','2차')
        click('그룹별 2차 추세선')
        trend_text.wait_for(timeout=15000)
        for _ in range(50):
            actual=' '.join(trend_text.inner_text().split())
            if actual==f"{focus_name} · 2차 추세 · R² {expected_poly_r2(2):.4f}":break
            page.wait_for_timeout(100)
        else:raise AssertionError(('quadratic trend',actual))
        for _ in range(50):
            quadratic_image=base_image()
            if quadratic_image!=focused_base:break
            page.wait_for_timeout(100)
        else:raise AssertionError('quadratic raster unchanged')
        choose('2차','3차')
        for _ in range(50):
            actual=' '.join(trend_text.inner_text().split())
            if actual==f"{focus_name} · 3차 추세 · R² {expected_poly_r2(3):.4f}":break
            page.wait_for_timeout(100)
        else:raise AssertionError(('cubic trend',actual))
        for _ in range(50):
            if base_image()!=quadratic_image:break
            page.wait_for_timeout(100)
        else:raise AssertionError('cubic raster unchanged')
        check_series_overlay(points,focus_ids);check_groups(sg,set(raw_cd))
        page.screenshot(path=str(D/'group-focused-cubic.png'))
        click('그룹별 3차 추세선')
        choose('3차','선형')
        choose(focus_name,'모든 그룹')
        check_series_overlay(points,set(raw_cd))
        choose('GroupLine','Point')
        mark('group focus exact visible colors and original ID selection; raw quadratic and cubic trend toggles')
''')
# Measure active live managed memory at the same report-cycle boundaries as existing close tests.
old='''        report_samples=[resources()]
        for cycle in range(4):'''
new='''        report_samples=[resources()]
        active_report_samples=[]
        for cycle in range(4):
            cycle_start=__import__('time').perf_counter()'''
assert s.count(old)==1;s=s.replace(old,new)
old='''            click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            if cycle==3:'''
new='''            ready_ms=1000*(__import__('time').perf_counter()-cycle_start)
            active_empty=resources()
            selection_start=__import__('time').perf_counter()
            click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            select_ms=1000*(__import__('time').perf_counter()-selection_start)
            active_selected=resources()
            active_report_samples.append({'cycle':cycle,'ready_ms':ready_ms,'select_ms':select_ms,'active_empty':active_empty,'active_selected':active_selected})
            if cycle==3:'''
assert s.count(old)==1;s=s.replace(old,new)
old="        (D/'report-lifecycle-metrics.json').write_text(json.dumps(report_samples,indent=2))"
new="""        (D/'active-report-metrics.json').write_text(json.dumps(active_report_samples,indent=2))
        print('ACTIVE_REPORT_METRICS',json.dumps(active_report_samples),flush=True)
"""+old
assert s.count(old)==1;s=s.replace(old,new)
compile(s,str(p),'exec');p.write_text(s)
