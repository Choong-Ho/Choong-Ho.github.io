from pathlib import Path
import sys
p=Path(sys.argv[1])
s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b,1)
edit("errors=[]; passed=[]","errors=[]; passed=[]; phase_logs=[]")
edit("    page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)","    page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)\n    page.on('console',lambda m:phase_logs.append(m.text) if 'MMS_CHART_' in m.text else None)")
edit("            toggle.scroll_into_view_if_needed();toggle.click()",'''            toggle.scroll_into_view_if_needed()
            assert toggle.get_attribute('role')=='checkbox'
            before=toggle.get_attribute('aria-checked')
            assert before in ('true','false'),before
            toggle.click()
            from playwright.sync_api import expect
            expect(toggle).to_have_attribute('aria-checked','false' if before=='true' else 'true')''')
edit("        page.keyboard.press('Space');expect_visibility(2)","        page.keyboard.press('Space');expect_visibility(2)\n        from playwright.sync_api import expect\n        expect(frame.locator('[aria-label=\"그룹 표시 '+names[2]+'\"]').filter(visible=True).first).to_have_attribute('aria-checked','true')")
edit("            if cycle==3:\n                # A request can be superseded without touching the Report selection.",'''            if cycle==3:
                frame.locator('body').evaluate("""async ()=>{const e=await getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');e.MmsWebLab.Browser.RuntimeDiagnostics.TraceChartModeTransitions(true)}""")
                try:
                    choose('Point','GroupLine')
                    wait('표시 그룹 36 / 36 · Report 선택과 독립')
                    from playwright.sync_api import expect
                    toggles=frame.locator('[aria-label="다중 시리즈 범례"] [role="checkbox"]')
                    expect(toggles).to_have_count(36)
                    expect(frame.locator('[aria-label="다중 시리즈 범례"] [role="checkbox"][aria-checked="true"]')).to_have_count(36)
                    wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
                    layout=toggles.evaluate_all("(items)=>({count:items.length,descendants:items.reduce((n,x)=>n+x.querySelectorAll('*').length,0)})")
                    choose('GroupLine','Point')
                    assert any('MMS_CHART_MODE GroupLine ' in x for x in phase_logs),phase_logs
                    assert any('MMS_CHART_LEGEND_NOTIFY GroupLine ' in x for x in phase_logs),phase_logs
                    (D/'chart-mode-phase-timing.json').write_text(json.dumps({'logs':phase_logs,'legendDom':layout},indent=2))
                finally:
                    frame.locator('body').evaluate("""async ()=>{const e=await getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');e.MmsWebLab.Browser.RuntimeDiagnostics.TraceChartModeTransitions(false)}""")
                # A request can be superseded without touching the Report selection.''')
edit("        assert visual.get('SpatialGroupSeriesIndex',{}).get('created',0)>0 and visual['SpatialGroupSeriesIndex']['alive']==0,visual","        assert visual.get('SpatialGroupSeriesIndex',{}).get('created',0)>0 and visual['SpatialGroupSeriesIndex']['alive']==0,visual\n        assert visual.get('SeriesLegendCheckBox',{}).get('created',0)>0 and visual['SeriesLegendCheckBox']['alive']==0,visual")
p.write_text(s)
