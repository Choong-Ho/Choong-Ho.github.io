from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
marker="        mark('actual composite group statistics, axis alignment, mean/range pixels and Report selection/exclusion/restoration')"
assert s.count(marker)==1
s=s.replace(marker,marker+'''
        # A separate ordinal for each composite Job/Group, with the same global CD scale.
        def series_oracle(excluded=()):
            groups=group_oracle(excluded);maximum=max((len(g['ids']) for g in groups),default=0)
            points={}
            for g in groups:
                for ordinal,member in enumerate(g['ids']):
                    points[member]=(round(36+ordinal/max(1,maximum-1)*865),max(0,min(229,round(25+(36-raw_cd[member])*22.5))))
            return groups,maximum,points
        choose('Point','GroupLine')
        sg,maximum,points=series_oracle()
        wait(f'그룹 내 계측 순서 · 1 ~ {maximum:,}')
        legend=frame.locator('[aria-label="다중 시리즈 범례"]').filter(visible=True).first
        for g in sg:
            legend.get_by_text(f"Job {g['key'][0]} / G {g['key'][1]}",exact=True).wait_for(timeout=15000)
        check_groups(sg,set(raw_cd))
        palette=[(29,78,216),(15,118,110),(180,83,9),(185,28,28),(67,56,202),(4,120,87),(3,105,161),(162,28,175),(154,52,18),(77,124,15),(190,24,93),(51,65,85),(37,99,235),(13,148,136),(146,64,14),(153,27,27),(99,102,241),(21,128,61),(8,145,178),(134,25,143),(194,65,12),(54,83,20),(157,23,77),(71,85,105),(30,64,175),(17,94,89),(202,138,4),(220,38,38),(55,48,163),(22,101,52),(21,94,117),(192,38,211),(124,45,18),(101,163,13),(219,39,119),(100,116,139)]
        expected_colors=[palette[(3*(g['key'][0]-1)+g['key'][1]-1)%len(palette)] for g in sg]
        def series_pixels():
            return chart.evaluate("""async (e,colors)=>{const out={colors:colors.map(()=>0),selected:[]};for(const img of e.querySelectorAll('img')){if(img.naturalWidth!==920||img.naturalHeight!==230)continue;await img.decode();const c=document.createElement('canvas');c.width=920;c.height=230;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);const p=ctx.getImageData(0,0,920,230).data;for(let i=0;i<p.length;i+=4){if(p[i+3]!==255)continue;for(let k=0;k<colors.length;k++){const color=colors[k];if(p[i]===color[0]&&p[i+1]===color[1]&&p[i+2]===color[2])out.colors[k]++;}if(p[i]===124&&p[i+1]===58&&p[i+2]===237)out.selected.push(i/4);}}return out;}""",expected_colors)
        def expected_series_overlay(points,selected):
            return sorted({y*920+x for member in selected for px,py in [points[member]] for y in range(max(0,py-2),min(229,py+2)+1) for x in range(max(0,px-2),min(919,px+2)+1)})
        def check_series_overlay(points,selected):
            expected=expected_series_overlay(points,selected)
            for _ in range(50):
                actual=series_pixels()
                if actual['selected']==expected:return actual
                page.wait_for_timeout(100)
            raise AssertionError(('group series selected pixel mismatch',len(expected),len(actual['selected'])))
        actual_series=check_series_overlay(points,set(raw_cd))
        assert all(n>10 for n in actual_series['colors']),actual_series['colors']
        chart.scroll_into_view_if_needed();box=chart.bounding_box();assert box
        # Choose X bounds halfway between occupied columns, so rounding actual mouse coordinates
        # cannot change membership at the region edges.
        xx=sorted({x for x,y in points.values()});left=(xx[19]+xx[20])/2;right=(xx[59]+xx[60])/2
        selected_series={member for member,(x,y) in points.items() if left<=x<=right and 3<=y<=227}
        assert 0<len(selected_series)<640
        def drag_series():
            chart.scroll_into_view_if_needed();bb=chart.bounding_box();assert bb
            page.mouse.move(bb['x']+left*bb['width']/920,bb['y']+3*bb['height']/230);page.mouse.down()
            page.mouse.move(bb['x']+right*bb['width']/920,bb['y']+227*bb['height']/230,steps=8);page.mouse.up()
        drag_series();wait(r'전체 640 / 선택 '+str(len(selected_series))+r' / 제외 0',True)
        check_groups(sg,selected_series);check_series_overlay(points,selected_series)
        page.screenshot(path=str(D/'group-series-selected.png'))
        choose('GroupLine','GroupMean');check_groups(sg,selected_series)
        choose('GroupMean','GroupLine');check_series_overlay(points,selected_series)
        page.keyboard.down('Control')
        try:drag_series()
        finally:page.keyboard.up('Control')
        wait(r'전체 640 / 선택 0 / 제외 0',True);check_groups(sg,set());check_series_overlay(points,set())
        drag_series();wait(r'전체 640 / 선택 '+str(len(selected_series))+r' / 제외 0',True)
        click('제외');wait('계측 데이터 제외');click('확인');ready(640-len(selected_series))
        filtered_series,filtered_max,filtered_points=series_oracle(selected_series)
        wait(f'그룹 내 계측 순서 · 1 ~ {filtered_max:,}');check_groups(filtered_series,set());check_series_overlay(filtered_points,set())
        click('복원');ready(640);wait(f'그룹 내 계측 순서 · 1 ~ {maximum:,}');check_groups(sg,set())
        click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True);check_series_overlay(points,set(raw_cd))
        (D/'group-series-analysis.json').write_text(json.dumps({'maxOrdinal':maximum,'groupCount':len(sg),'colors':actual_series['colors'],'selectedIds':sorted(selected_series),'selectedPixelCount':len(expected_series_overlay(points,selected_series)),'afterExclusionMaxOrdinal':filtered_max},ensure_ascii=False,indent=2))
        choose('GroupLine','Point');wait(r'전체 640 / 선택 640 / 제외 0',True)
        mark('actual grouped ordinal series colors, legend, raw ID region, exact overlay, toggle, exclusion and restore')
''')
compile(s,str(p),'exec');p.write_text(s)
