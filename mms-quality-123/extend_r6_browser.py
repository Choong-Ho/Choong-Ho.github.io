from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
marker="        mark('native chart modes change actual raster and retain selection')"
assert s.count(marker)==1
s=s.replace(marker,marker+'''
        # Read the real numerical outputs and actual renderer, not a mock chart.
        def chart_text(name):
            return frame.locator('[aria-label="'+name+'"]').filter(visible=True).first.inner_text()
        stats=chart_text('차트 계측 통계')
        quartiles=chart_text('차트 사분위수')
        trend=chart_text('차트 추세 통계')
        assert re.search(r'n=640 · μ [0-9.]+ · 3σ [0-9.]+ · 최소 [0-9.]+ · 최대 [0-9.]+',stats),stats
        q=re.search(r'Q1 ([0-9.]+) · 중앙값 ([0-9.]+) · Q3 ([0-9.]+)',quartiles)
        assert q and float(q[1])<=float(q[2])<=float(q[3]),quartiles
        assert re.search(r'R² [0-9.]+',trend),trend
        def count_trend_pixels():
            return frame.locator('body').evaluate("""async ()=>{let count=0;for(const img of document.images){if(img.naturalWidth!==920||img.naturalHeight!==230||!img.src.startsWith('data:image/png'))continue;await img.decode();const c=document.createElement('canvas');c.width=920;c.height=230;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);const p=ctx.getImageData(0,0,920,230).data;for(let i=0;i<p.length;i+=4)if(p[i]===180&&p[i+1]===83&&p[i+2]===9&&p[i+3]===255)count++;}return count;}""")
        assert count_trend_pixels()==0
        click('선형 추세선')
        for _ in range(40):
            if count_trend_pixels()>500:break
            page.wait_for_timeout(100)
        else:raise AssertionError('trend pixels not published')
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        loc('선형 추세선').scroll_into_view_if_needed()
        page.screenshot(path=str(D/'chart-raw-trend.png'))
        click('선형 추세선')
        for _ in range(40):
            if count_trend_pixels()==0:break
            page.wait_for_timeout(100)
        else:raise AssertionError('trend pixels still present')
        assert chart_text('차트 계측 통계')==stats and chart_text('차트 사분위수')==quartiles
        (D/'chart-raw-statistics.json').write_text(json.dumps({'statistics':stats,'quartiles':quartiles,'trend':trend},ensure_ascii=False,indent=2))
        mark('actual raw CD statistics and independent trend rendering preserve measurement selection')
''')
compile(s,str(p),'exec');p.write_text(s)
