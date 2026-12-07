from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
marker="        mark('actual histogram matches raw CD bins, selection, Ctrl toggle, exclusion, restoration and region selection')"
assert s.count(marker)==1
s=s.replace(marker,marker+'''
        # Composite Job/Group is a true analysis projection, not a filter or a second selection owner.
        def group_oracle(excluded=()):
            groups={}
            for member_id,value in raw_cd.items():
                if member_id in excluded:continue
                key=(1+(member_id%2)*6+(member_id//640)%6,1+member_id%3)
                groups.setdefault(key,[]).append((member_id,value))
            result=[]
            for key,members in sorted(groups.items()):
                values=[v for _,v in members];mean=sum(values)/len(values)
                result.append({'key':key,'ids':[i for i,_ in members],'mean':mean,'sigma':3*math.sqrt(sum((v-mean)**2 for v in values)/len(values)), 'min':min(values),'max':max(values)})
            return result
        group_text=frame.locator('[aria-label="그룹 계측 통계"]').filter(visible=True).first
        def check_groups(expected,selected):
            expected_text=[]
            for i,g in enumerate(expected):
                n=len(g['ids']);job,group=g['key']
                expected_text.append(f"{i+1:02d} Job {job} / G {group} · n={n:,} · μ {g['mean']:.3f} · 3σ {g['sigma']:.3f} · {g['min']:.3f} ~ {g['max']:.3f} · 선택 {len(set(g['ids']) & selected):,}")
            target=' '.join(expected_text)
            for _ in range(50):
                actual=' '.join(group_text.inner_text().split())
                if actual==target:return actual
                page.wait_for_timeout(100)
            raise AssertionError(('group raw statistics',target,actual))
        choose('Point','GroupMean')
        expected_groups=group_oracle()
        assert len(expected_groups)==6
        check_groups(expected_groups,set(raw_cd))
        # Verify actual axis label centers against the same slot boundaries as the raster.
        axes=frame.locator('[aria-label="그룹 축 번호"]').filter(visible=True).first
        chart.scroll_into_view_if_needed();box=chart.bounding_box();assert box
        for i,g in enumerate(expected_groups):
            label=axes.get_by_text(f'{i+1:02d}',exact=True).filter(visible=True).first
            label.wait_for();bb=label.bounding_box();assert bb
            left=36+869*i//len(expected_groups);right=36+869*(i+1)//len(expected_groups)
            assert abs(bb['x']+bb['width']/2-(box['x']+(left+right)/2*box['width']/920))<=3,(i,bb,box)
        # Inspect actual base plot means and range bars; verify selection band separately.
        def group_pixels():
            return chart.evaluate("""async e=>{const out={mean:[],ranges:[],selected:[]};for(const img of e.querySelectorAll('img')){if(img.naturalWidth!==920||img.naturalHeight!==230)continue;await img.decode();const c=document.createElement('canvas');c.width=920;c.height=230;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);const data=ctx.getImageData(0,0,920,230).data;for(let x=0;x<920;x++){for(let y=0;y<230;y++){const q=(y*920+x)*4;if(data[q+3]!==255)continue;if(data[q]===104&&data[q+1]===126&&data[q+2]===104)out.mean.push([x,y]);else if(data[q]===40&&data[q+1]===93&&data[q+2]===137)out.ranges.push([x,y]);else if(y===218&&data[q]===124&&data[q+1]===58&&data[q+2]===237)out.selected.push(x);}}}return out;}""")
        def expected_band(groups,selected):
            band=[]
            for i,g in enumerate(groups):
                count=len(set(g['ids'])&selected)
                if not count:continue
                left=36+869*i//len(groups)+1;right=36+869*(i+1)//len(groups)-1
                band.extend(range(left,left+max(1,math.ceil((right-left)*count/len(g['ids'])))))
            return band
        def check_group_raster(groups,selected):
            band=expected_band(groups,selected)
            for _ in range(50):
                pixels=group_pixels()
                if pixels['selected']==band:break
                page.wait_for_timeout(100)
            else:raise AssertionError(('actual selected band',pixels['selected'],band))
            mean_pixels=set(map(tuple,pixels['mean']));range_pixels=set(map(tuple,pixels['ranges']))
            for i,g in enumerate(groups):
                x=(36+869*i//len(groups)+36+869*(i+1)//len(groups))//2
                y=lambda value:max(0,min(229,round(25+(36-value)*22.5)))
                assert (x,y(g['mean'])) in mean_pixels,(i,g)
                # When a narrow range overlaps a mean glyph, either actual color is valid.
                assert (x,y(g['min'])) in range_pixels|mean_pixels and (x,y(g['max'])) in range_pixels|mean_pixels,(i,g)
        check_group_raster(expected_groups,set(raw_cd))
        def click_group(slot,groups):
            chart.scroll_into_view_if_needed();bb=chart.bounding_box();assert bb
            x=(36+869*slot//len(groups)+36+869*(slot+1)//len(groups))//2
            page.mouse.click(bb['x']+x*bb['width']/920,bb['y']+100*bb['height']/230)
        group_selection=set(expected_groups[0]['ids'])
        click_group(0,expected_groups);wait(r'전체 640 / 선택 '+str(len(group_selection))+r' / 제외 0',True)
        check_groups(expected_groups,group_selection);check_group_raster(expected_groups,group_selection)
        page.screenshot(path=str(D/'group-comparison.png'))
        page.keyboard.down('Control')
        try:click_group(0,expected_groups)
        finally:page.keyboard.up('Control')
        wait(r'전체 640 / 선택 0 / 제외 0',True);check_groups(expected_groups,set());check_group_raster(expected_groups,set())
        click_group(0,expected_groups);wait(r'전체 640 / 선택 '+str(len(group_selection))+r' / 제외 0',True)
        choose('GroupMean','Histogram');wait(r'전체 640 / 선택 '+str(len(group_selection))+r' / 제외 0',True)
        choose('Histogram','GroupMean');check_group_raster(expected_groups,group_selection)
        click('제외');wait('계측 데이터 제외');click('확인');ready(640-len(group_selection))
        filtered_groups=group_oracle(group_selection);check_groups(filtered_groups,set());check_group_raster(filtered_groups,set())
        click('복원');ready(640);check_groups(expected_groups,set())
        chart.scroll_into_view_if_needed();box=chart.bounding_box();assert box
        page.mouse.move(box['x']+2,box['y']+2);page.mouse.down();page.mouse.move(box['x']+box['width']-2,box['y']+box['height']-2,steps=8);page.mouse.up()
        wait(r'전체 640 / 선택 640 / 제외 0',True);check_group_raster(expected_groups,set(raw_cd))
        (D/'group-analysis.json').write_text(json.dumps({'groups':expected_groups,'actual':check_groups(expected_groups,set(raw_cd)),'axisCount':len(expected_groups)},ensure_ascii=False,indent=2))
        choose('GroupMean','Point');wait(r'전체 640 / 선택 640 / 제외 0',True)
        mark('actual composite group statistics, axis alignment, mean/range pixels and Report selection/exclusion/restoration')
''')
compile(s,str(p),'exec');p.write_text(s)
