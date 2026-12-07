from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
marker="        mark('actual grouped ordinal series colors, legend, raw ID region, exact overlay, toggle, exclusion and restore')"
assert s.count(marker)==1
s=s.replace(marker,marker+'''
        choose('Point','GroupLine')
        sg,maximum,points=series_oracle()
        chart.scroll_into_view_if_needed();box=chart.bounding_box();assert box
        ordinal_axis=frame.locator('[aria-label="그룹 순번 눈금"]').filter(visible=True).first
        for i in range(min(maximum,5)):
            ordinal=round(i*(maximum-1)/max(1,min(maximum,5)-1))+1
            label=ordinal_axis.get_by_text(f"{ordinal:,}",exact=True).filter(visible=True).first
            label.wait_for(timeout=15000);bb=label.bounding_box();assert bb
            pixel=round(36+(ordinal-1)/max(1,maximum-1)*865)
            assert abs(bb['x']+bb['width']/2-(box['x']+pixel*box['width']/920))<=4,(ordinal,bb,box)
        assert frame.locator('[aria-label="차트 추세 통계"]').filter(visible=True).count()==0
        frame.get_by_text("그룹별 원시 CD 통계 · 범례 순서",exact=True).wait_for(timeout=15000)
        before=awaitable_image=None
        def base_image():
            return chart.evaluate("""async e=>{const out=[];for(const img of e.querySelectorAll('img')){if(img.naturalWidth!==920||img.naturalHeight!==230)continue;await img.decode();const c=document.createElement('canvas');c.width=920;c.height=230;c.getContext('2d').drawImage(img,0,0);out.push(c.toDataURL());}return out;}""")
        before=base_image()
        click('선형 추세선')
        trend_text=frame.locator('[aria-label="그룹 추세 통계"]').filter(visible=True).first
        trend_text.wait_for(timeout=15000)
        expected=[]
        for g in sg:
            vals=[raw_cd[i] for i in g['ids']];center=(len(vals)-1)/2;mean=sum(vals)/len(vals)
            xx=sum((i-center)**2 for i in range(len(vals)))
            xy=sum((i-center)*(v-mean) for i,v in enumerate(vals))
            yy=sum((v-mean)**2 for v in vals)
            slope=xy/xx if xx else 0;rsq=xy*xy/(xx*yy) if xx and yy else 0
            expected.append(f"Job {g['key'][0]} / G {g['key'][1]} · ΔCD/계측 1,000건 {1000*slope:.4f} · R² {rsq:.4f}")
        actual=' '.join(trend_text.inner_text().split())
        assert actual==' '.join(expected),(actual,expected)
        for _ in range(50):
            after=base_image()
            if after!=before:break
            page.wait_for_timeout(100)
        else:raise AssertionError('group trend did not change actual raster')
        check_series_overlay(points,set(raw_cd));check_groups(sg,set(raw_cd))
        page.screenshot(path=str(D/'group-trends-axis.png'))
        click('선형 추세선')
        for _ in range(50):
            if base_image()==before:break
            page.wait_for_timeout(100)
        else:raise AssertionError('disabling trend did not restore base raster')
        assert frame.locator('[aria-label="그룹 추세 통계"]').filter(visible=True).count()==0
        choose('GroupLine','Point')
        frame.locator('[aria-label="차트 추세 통계"]').filter(visible=True).first.wait_for(timeout=15000)
        mark('actual ordinal tick positions, group trend raw oracle, raster toggle and global trend isolation')
''')
compile(s,str(p),'exec');p.write_text(s)
