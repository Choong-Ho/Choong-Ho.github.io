from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
marker="        mark('actual raw CD statistics and independent trend rendering preserve measurement selection')"
assert s.count(marker)==1
s=s.replace(marker,marker+'''
        # Independent oracle for the exact CDU-1 synthetic dataset (640 IDs, seed 38721).
        # It checks every real bar against raw-value membership, not the chart's reported counts.
        import math
        raw_cd={}
        for id in range(640):
            noise=((id+38721)*2654435761)&0xffffffff;noise^=noise>>16
            die=(id//2)%20
            raw_cd[id]=29.5+math.hypot(die%5-2,die//5-1.5)*.8+(noise/0xffffffff-.5)*2.5
        def histogram_oracle(excluded=()):
            rows={k:v for k,v in raw_cd.items() if k not in excluded};lo=min(rows.values());hi=max(rows.values())
            n=math.ceil(math.sqrt(len(rows)));edges=[lo+(hi-lo)*i/n if i<n else hi for i in range(n+1)]
            ids=[[k for k,v in rows.items() if edges[i]<=v and (v<edges[i+1] or i==n-1 and v<=edges[i+1])] for i in range(n)]
            peak=max(map(len,ids));axis=max(4,(peak+3)//4*4)
            rects=[(36+869*i//n+1,36+869*(i+1)//n-1,205-math.ceil(180*len(v)/axis),205) for i,v in enumerate(ids)]
            return ids,rects
        chart=frame.locator('[aria-label="CD 분석 영역"]').filter(visible=True).first
        def actual_histogram_rects():
            return chart.evaluate("""async e=>{const out={base:[],selected:[]};for(const img of e.querySelectorAll('img')){if(img.naturalWidth!==920||img.naturalHeight!==230)continue;await img.decode();const c=document.createElement('canvas');c.width=920;c.height=230;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);const p=ctx.getImageData(0,0,920,230).data;for(const [name,r,g,b] of [['base',104,126,104],['selected',124,58,237]]){const hit=(x,y)=>{const i=(y*920+x)*4;return p[i]===r&&p[i+1]===g&&p[i+2]===b&&p[i+3]===255;};for(let x=0;x<920;){if(!hit(x,204)){x++;continue;}const l=x;while(x<920&&hit(x,204))x++;let t=204;while(t>0&&hit(l,t-1))t--;out[name].push([l,x,t,205]);}}}return out;}""")
        def expect_histogram(rects,selected):
            expected=[list(r) for r in rects if r[2]<205]
            for _ in range(60):
                actual=actual_histogram_rects()
                if actual['base']==expected and actual['selected']==selected:return actual
                page.wait_for_timeout(100)
            raise AssertionError(('histogram raster differs from raw membership',expected,selected,actual))
        choose('Point','Histogram')
        ids,rects=histogram_oracle();full=[list(r) for r in rects if r[2]<205]
        expect_histogram(rects,full)
        assert '26개 구간' in chart_text('차트 X축')
        slot=next(i for i,v in enumerate(ids) if len(v)>5)
        l,r,t,bottom=rects[slot];chart.scroll_into_view_if_needed();box=chart.bounding_box()
        def click_plot(x,y):page.mouse.click(box['x']+x*box['width']/920,box['y']+y*box['height']/230)
        click_plot((l+r)/2,(t+bottom)/2)
        wait(r'전체 640 / 선택 '+str(len(ids[slot]))+r' / 제외 0',True)
        expect_histogram(rects,[list(rects[slot])])
        page.screenshot(path=str(D/'histogram-selected.png'))
        page.keyboard.down('Control');click_plot((l+r)/2,(t+bottom)/2);page.keyboard.up('Control')
        wait(r'전체 640 / 선택 0 / 제외 0',True);expect_histogram(rects,[])
        click_plot((l+r)/2,(t+bottom)/2);wait(r'전체 640 / 선택 '+str(len(ids[slot]))+r' / 제외 0',True)
        choose('Histogram','Point');wait(r'전체 640 / 선택 '+str(len(ids[slot]))+r' / 제외 0',True)
        choose('Point','Histogram');expect_histogram(rects,[list(rects[slot])])
        click('제외');wait('계측 데이터 제외');click('확인');ready(640-len(ids[slot]))
        wait(r'전체 640 / 선택 0 / 제외 '+str(len(ids[slot])),True)
        _,filtered_rects=histogram_oracle(set(ids[slot]));expect_histogram(filtered_rects,[])
        click('복원');ready(640);expect_histogram(rects,[])
        chart.scroll_into_view_if_needed();box=chart.bounding_box()
        page.mouse.move(box['x']+2,box['y']+2);page.mouse.down();page.mouse.move(box['x']+box['width']-2,box['y']+box['height']-2,steps=8);page.mouse.up()
        wait(r'전체 640 / 선택 640 / 제외 0',True);expect_histogram(rects,full)
        (D/'histogram-raw-membership.json').write_text(json.dumps({'frequencies':list(map(len,ids)),'selectedBin':slot,'selectedIds':ids[slot],'base':full,'afterExclusion':filtered_rects},indent=2))
        choose('Histogram','Point');wait(r'전체 640 / 선택 640 / 제외 0',True)
        mark('actual histogram matches raw CD bins, selection, Ctrl toggle, exclusion, restoration and region selection')
''')
marker="        mark('actual WPF-inspired overlay navigation endpoints')"
assert s.count(marker)==1
s=s.replace(marker,marker+'''
        # Keep the whole group visible to distinguish navigation cursor from selected IDs.
        click('분석 선택으로 썸네일 좁히기')
        group.scroll_into_view_if_needed()
        image2=group.locator('img[alt="M-2"]').first;image2.click()
        wait(r'전체 640 / 선택 1 / 제외 0',True)
        def outline(id):
            return group.locator('[aria-label="M-'+str(id)+'"]').first.evaluate("""e=>[...e.querySelectorAll('*')].some(n=>{const s=getComputedStyle(n);return s.borderTopColor==='rgb(12, 116, 197)'&&parseFloat(s.borderTopWidth)>=1.5;})""")
        assert outline(2)
        page.keyboard.press('Control+ArrowRight')
        for _ in range(40):
            if outline(4) and not outline(2):break
            page.wait_for_timeout(100)
        else:raise AssertionError('navigation cursor did not move independently of selection')
        wait(r'전체 640 / 선택 1 / 제외 0',True)
        page.screenshot(path=str(D/'thumbnail-keyboard-outline.png'))
        page.keyboard.press('Escape');wait(r'전체 640 / 선택 0 / 제외 0',True)
        click('분석 선택으로 썸네일 좁히기')
        mark('thumbnail keyboard navigation cursor has independent actual visual outline')
''')
compile(s,str(p),'exec');p.write_text(s)
