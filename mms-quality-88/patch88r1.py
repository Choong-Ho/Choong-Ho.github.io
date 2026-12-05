from pathlib import Path
import json, zipfile, re, hashlib, difflib
root=Path('/tmp/mms88'); integration=Path('/tmp/integration88')
changed=[]
def edit(rel,old,new):
    p=root/'projects'/rel
    s=p.read_text()
    assert s.count(old)==1,(rel,old[:100],s.count(old))
    p.write_text(s.replace(old,new))
    if rel not in changed:changed.append(rel)

edit('Demo.Web.Controls/CachedTabControl.cs', '''            var offset = _headerScroll.HorizontalOffset;
            if (left < offset)
            {
                _headerScroll.ScrollToHorizontalOffset(left);
            }
            else if (left + tab.ActualWidth > offset + _headerScroll.ViewportWidth)
            {
                _headerScroll.ScrollToHorizontalOffset(left + tab.ActualWidth - _headerScroll.ViewportWidth);
            }''','''            // 66차와 같이 선택 헤더를 뷰포트 중앙에 배치하되 양 끝의 실제 범위를 넘지 않는다.
            var center = left + (tab.ActualWidth - _headerScroll.ViewportWidth) / 2;
            var offset = Math.Max(0, Math.Min(center, _headerScroll.ScrollableWidth));
            _headerScroll.ScrollToHorizontalOffset(offset);''')
edit('Demo.Web.Controls/CachedTabControl.cs', '''            if (e.Action == NotifyCollectionChangedAction.Add)
            {
                Synchronize();''','''            if (e.Action == NotifyCollectionChangedAction.Add)
            {
                _revealSelected = true;
                Synchronize();''')
edit('Demo.Web.Controls/CachedTabControl.cs', '''        private bool _revealSelected;''','''        private bool _revealSelected;
        private double _lastHeaderViewport;''')
edit('Demo.Web.Controls/CachedTabControl.cs', '''            if (!_revealSelected || _headerScroll == null || _headerPanel == null
                || !(SelectedItem is TabItem tab) || _headerScroll.ViewportWidth <= 0 || tab.ActualWidth <= 0)
            {
                return;
            }

            _revealSelected = false;''','''            if (_headerScroll == null || _headerPanel == null
                || !(SelectedItem is TabItem tab) || _headerScroll.ViewportWidth <= 0 || tab.ActualWidth <= 0)
            {
                return;
            }

            var viewport = _headerScroll.ViewportWidth;
            if (!_revealSelected && Math.Abs(viewport - _lastHeaderViewport) < 0.5)
            {
                return;
            }

            _lastHeaderViewport = viewport;
            _revealSelected = false;''')
edit('MmsWebLab/BrowserWindowInput.cs', '''                        const focus = () => {
                            if (root.isConnected && root.__mmsReleaseInput && !root.contains(document.activeElement)) {
                                root.focus({preventScroll:true});
                            }
                        };
                        // 마지막으로 조작한 창만 활성화한다. RepeatButton 해제 뒤 body에 포커스가 남을 수 있다.
                        let active = false;
                        const onPointerDown = e => { active = root.contains(e.target); };
                        const onFocusIn = e => { active = root.contains(e.target); };''','''                        // 문서 전체에서 원본 창 입력 소유권을 하나로 제한한다. 지연된 focus가 다른 창의 입력을 빼앗지 않는다.
                        const isActive = () => document.__mmsActiveOriginalWindow === root;
                        const deactivate = () => {
                            if (isActive()) delete document.__mmsActiveOriginalWindow;
                        };
                        const activate = () => { document.__mmsActiveOriginalWindow = root; };
                        const focus = () => {
                            if (isActive() && root.isConnected && root.__mmsReleaseInput && !root.contains(document.activeElement)) {
                                root.focus({preventScroll:true});
                            }
                        };
                        const onPointerDown = e => { if (root.contains(e.target)) activate(); else deactivate(); };
                        const onFocusIn = e => { if (root.contains(e.target)) activate(); else deactivate(); };
                        const onBlur = () => deactivate();''')
edit('MmsWebLab/BrowserWindowInput.cs', '''if (!root.isConnected || !active || e.isComposing''','''if (!root.isConnected || !isActive() || e.isComposing''')
edit('MmsWebLab/BrowserWindowInput.cs', '''                        const onPointerUp = () => queueMicrotask(focus);''','''                        const onPointerUp = () => { if (isActive()) queueMicrotask(focus); };''')
edit('MmsWebLab/BrowserWindowInput.cs', '''                        root.addEventListener('click', focus, true);
                        root.__mmsReleaseInput = () => {
                            active = false;''','''                        root.addEventListener('click', focus, true);
                        window.addEventListener('blur', onBlur);
                        root.__mmsReleaseInput = () => {
                            deactivate();
                            window.removeEventListener('blur', onBlur);''')
edit('MmsWebLab/BrowserWindowInput.cs', '''                        };
                        focus();
                    })();''','''                        };
                        activate();
                        focus();
                    })();''')
edit('MmsWebLab/DeferredReportSession.cs', '''                    _pending = null;
                    request.Dispose();
                    StartIfNeeded();''','''                    _pending = null;
                    _loading = null;
                    request.Dispose();
                    StartIfNeeded();''')
edit('MmsWebLab/DeferredReportSession.cs', '''            Dispose();
            if (_loading != null)
            {
                await _loading;
            }
            if (_reportClose != null)
            {
                await _reportClose;
            }''','''            try
            {
                Dispose();
            }
            finally
            {
                // 한 종료 경로에서 오류가 발생해도 다른 준비/Report 작업의 종료까지 기다린다.
                await Task.WhenAll(_loading ?? Task.CompletedTask, _reportClose ?? Task.CompletedTask);
            }''')
edit('MmsWebLab/CommonDialogService.cs', '''            _owner.Close();
            UserControl view;
            ChildWindow window;
            try
            {
                view =''','''            UserControl view;
            ChildWindow window;
            try
            {
                _owner.Close();
                view =''')
edit('MmsWebLab/OwnedChildWindow.cs', '''                    detach?.Invoke();
                    window.DataContext = null;
                    window.Content = null;''','''                    try
                    {
                        detach?.Invoke();
                    }
                    finally
                    {
                        ClearWindow(window);
                    }''')
edit('MmsWebLab/OwnedChildWindow.cs', '''                    window.DataContext = null;
                    window.Content = null;''','''                    ClearWindow(window);''')
edit('MmsWebLab/OwnedChildWindow.cs', '''        public void Dispose()
        {''','''        private static void ClearWindow(ChildWindow window)
        {
            try
            {
                window.DataContext = null;
            }
            finally
            {
                window.Content = null;
            }
        }

        public void Dispose()
        {''')
edit('Demo.Web.Imaging/MeasureDataInfo.cs', '''        private readonly ThumbnailImageStore _store;''','''        private ThumbnailImageStore _store;''')
edit('Demo.Web.Imaging/MeasureDataInfo.cs', '''public BitmapSource Placeholder => _store.Placeholder;''','''public BitmapSource Placeholder => _store?.Placeholder;''')
edit('Demo.Web.Imaging/MeasureDataInfo.cs', '''public int ImageSize => _store.Size;''','''public int ImageSize => _store?.Size ?? 0;''')
edit('Demo.Web.Imaging/MeasureDataInfo.cs', '''            add => _store.ModeChanged += value;
            remove => _store.ModeChanged -= value;''','''            add
            {
                if (_store != null)
                {
                    _store.ModeChanged += value;
                }
            }
            remove
            {
                if (_store != null)
                {
                    _store.ModeChanged -= value;
                }
            }''')
edit('Demo.Web.Imaging/MeasureDataInfo.cs', '''        // UI 컨테이너의 늦은 Unloaded는 저장소 Release를 호출할 수 있으므로 저장소 참조는 유지한다.
        // Report/그룹/Command에 대한 참조는 화면 소유자가 종료할 때 끊는다.''','''        // 종료된 Report의 지연된 바인딩이 이미지 저장소와 그룹을 붙잡지 않도록 참조를 끊는다.
        // 이후 Unloaded/조회 호출은 안전하게 무시된다. 저장소는 Report가 독립적으로 drain/해제한다.''')
edit('Demo.Web.Imaging/MeasureDataInfo.cs', '''            DetailInputCommand = null;
            ClearPropertyChangedHandlers();''','''            DetailInputCommand = null;
            _store = null;
            ClearPropertyChangedHandlers();''')
edit('Demo.Web.Imaging/MeasureDataInfo.cs', '''        public void Realize() => _store.Realize();

        public void Release() => _store.Release();

        public Task<BitmapSource> GetImageAsync(int size, CancellationToken token) => _store.GetAsync(Data, size, token);''','''        public void Realize() => _store?.Realize();

        public void Release() => _store?.Release();

        public Task<BitmapSource> GetImageAsync(int size, CancellationToken token) =>
            _store?.GetAsync(Data, size, token) ?? Task.FromResult<BitmapSource>(null);''')
edit('Demo.Web.Imaging/ThumbnailCell.xaml.cs', '''            _loaded = false;
            Release();
        }''','''            _loaded = false;
            Release();
            ClearBrowserIdentity();
        }''')
edit('Demo.Web.Imaging/ThumbnailCell.xaml.cs', '''                    var element = OpenSilver.Interop.GetDiv(this);
                    using var result = OpenSilver.Interop.ExecuteJavaScript("if($0){$0.removeAttribute('data-measurement-id');$0.removeAttribute('aria-label')}", element);''','''                    ClearBrowserIdentity();''')
edit('Demo.Web.Imaging/ThumbnailCell.xaml.cs', '''        private void UpdateBrowserIdentity()
        {''','''        private void ClearBrowserIdentity()
        {
            var element = OpenSilver.Interop.GetDiv(this);
            using var result = OpenSilver.Interop.ExecuteJavaScript("if($0){$0.removeAttribute('data-measurement-id');$0.removeAttribute('aria-label');$0.removeAttribute('role')}", element);
        }

        private void UpdateBrowserIdentity()
        {''')
# Payload bounds are checked before creating BitmapImage. A valid header is not a complete image decoder.
edit('Demo.Web.Imaging/ImagePayload.cs', '''        public const int MaximumBytes = 8 * 1024 * 1024;''','''        public const int MaximumBytes = 8 * 1024 * 1024;
        public const int MaximumDimension = 4096;
        public const long MaximumPixels = 4L * 1024 * 1024;''')
edit('Demo.Web.Imaging/ImagePayload.cs', '''                return true;
            }

            return count >= 57 && bytes[0] == 137 && bytes[1] == 80 && bytes[2] == 78 && bytes[3] == 71 &&
                bytes[4] == 13 && bytes[5] == 10 && bytes[6] == 26 && bytes[7] == 10 &&
                bytes[count - 8] == 73 && bytes[count - 7] == 69 && bytes[count - 6] == 78 && bytes[count - 5] == 68;
        }''','''                return HasJpegFrame(bytes, count);
            }

            return count >= 57 && bytes[0] == 137 && bytes[1] == 80 && bytes[2] == 78 && bytes[3] == 71 &&
                bytes[4] == 13 && bytes[5] == 10 && bytes[6] == 26 && bytes[7] == 10 &&
                ReadUInt32(bytes, 8) == 13 && bytes[12] == 73 && bytes[13] == 72 && bytes[14] == 68 && bytes[15] == 82 &&
                HasBoundedDimensions(ReadUInt32(bytes, 16), ReadUInt32(bytes, 20)) &&
                ReadUInt32(bytes, count - 12) == 0 &&
                bytes[count - 8] == 73 && bytes[count - 7] == 69 && bytes[count - 6] == 78 && bytes[count - 5] == 68;
        }

        private static uint ReadUInt32(byte[] bytes, int index) =>
            ((uint)bytes[index] << 24) | ((uint)bytes[index + 1] << 16) | ((uint)bytes[index + 2] << 8) | bytes[index + 3];

        private static int ReadUInt16(byte[] bytes, int index) => (bytes[index] << 8) | bytes[index + 1];

        private static bool HasBoundedDimensions(uint width, uint height) =>
            width > 0 && height > 0 && width <= MaximumDimension && height <= MaximumDimension &&
            (long)width * height <= MaximumPixels;

        private static bool HasJpegFrame(byte[] bytes, int count)
        {
            // 헤더의 APP/DQT/DHT 등을 건너뛰고 실제 SOF의 크기를 검증한다. 스캔 데이터는 디코더에 맡긴다.
            int offset = 2;
            while (offset < count - 2)
            {
                if (bytes[offset++] != 0xff)
                {
                    return false;
                }

                while (offset < count && bytes[offset] == 0xff)
                {
                    offset++;
                }

                if (offset >= count)
                {
                    return false;
                }

                int marker = bytes[offset++];
                if (marker == 0 || marker == 0xd8 || marker == 0xd9 || marker == 0xda || offset + 2 > count)
                {
                    return false;
                }

                int length = ReadUInt16(bytes, offset);
                if (length < 2 || length > count - offset)
                {
                    return false;
                }

                bool frame = marker >= 0xc0 && marker <= 0xcf &&
                    marker != 0xc4 && marker != 0xc8 && marker != 0xcc;
                if (frame)
                {
                    return length >= 11 && bytes[offset + 7] > 0 &&
                        length == 8 + 3 * bytes[offset + 7] &&
                        HasBoundedDimensions((uint)ReadUInt16(bytes, offset + 5), (uint)ReadUInt16(bytes, offset + 3));
                }

                offset += length;
            }

            return false;
        }''')
edit('MmsWebLab.Browser/wwwroot/index.html','loading-indicator.css?v=87-candidate','loading-indicator.css?v=88-candidate')
edit('MmsWebLab.Browser/wwwroot/index.html','libs/OpenSilver.js?v=87-candidate','libs/OpenSilver.js?v=88-candidate')
edit('MmsWebLab.Browser/wwwroot/index.html','_framework/blazor.webassembly.js?v=87-candidate','_framework/blazor.webassembly.js?v=88-candidate')
p=root/'verification/CoreTests/Program.cs'
s=p.read_text()
old='new byte[] { 255, 216, 1, 2, 255, 217 }'
new='new byte[] { 255, 216, 255, 192, 0, 11, 8, 0, 2, 0, 3, 1, 1, 17, 0, 255, 217 }'
assert s.count(old)==1
s=s.replace(old,new).replace('accepted.Length == 6, "JPEG envelope recognized"','accepted.Length == 17, "JPEG frame envelope recognized"')
needle='        Console.WriteLine("CORE86_PAYLOAD_PASS:'
assert s.count(needle)==1
p.write_text(s.replace(needle,'''        // Header-only probes intentionally test the transport guard, not image decode.
        byte[] oversizedFrame = { 255, 216, 255, 192, 0, 11, 8, 16, 0, 16, 0, 1, 1, 17, 0, 255, 217 };
        using (var input = new MemoryStream(oversizedFrame))
        {
            Assert(await ImagePayload.ReadAsync(input, CancellationToken.None) == null, "JPEG decoded pixel budget");
        }
        using (var input = new MemoryStream(new byte[] { 255, 216, 1, 2, 255, 217 }))
        {
            Assert(await ImagePayload.ReadAsync(input, CancellationToken.None) == null, "JPEG without frame rejected");
        }
        using (var png = PngRasterEncoder.Encode(probePixels, 3, 2))
        {
            var bytes = png.ToArray();
            bytes[16] = 0x7f;
            using var input = new MemoryStream(bytes);
            Assert(await ImagePayload.ReadAsync(input, CancellationToken.None) == null, "PNG decoded dimension budget");
        }
        Console.WriteLine("CORE88_IMAGE_BOUNDS_PASS");
'''+needle))
p=root/'verification/build_candidate.sh';p.write_text(p.read_text().replace('CANDIDATE87_BUILD_PASS','CANDIDATE88_BUILD_PASS'))
# Remap only changed code anchor lines from exact previous source; preserve existing anchor semantics.
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z: data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(root/'projects'/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'87-candidate',b'88-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration87','/tmp/integration88').replace('/tmp/site87','/tmp/site88').replace('INTEGRATED87_PASS','INTEGRATED88_PASS'))
p=integration/'browser.py'
s=p.read_text()
# Extend actual existing original-window scenario with a hold and a release assertion.
anchor="        mark('actual original image ordinary click keyboard, hover button, Escape, close/reopen and input cleanup')"
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'''
        card.wait_for();card.get_by_text('원본',exact=True).click();original.wait_for()
        label.click();image=original.locator('img').first;image.hover()
        nav=image.locator('xpath=../following-sibling::div').filter(visible=True);nav.nth(1).wait_for(state='visible')
        button=nav.last;box=button.bounding_box();assert box
        start_index=int(label.inner_text().split('/')[0])
        page.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2);page.mouse.down();page.wait_for_timeout(1250);page.mouse.up()
        after_index=int(label.inner_text().split('/')[0]);assert after_index-start_index>=2,(start_index,after_index)
        page.wait_for_timeout(400);assert int(label.inner_text().split('/')[0])==after_index
        click('썸네일 보기');page.keyboard.press('ArrowRight');page.wait_for_timeout(200)
        assert int(label.inner_text().split('/')[0])==after_index
        label.click();page.keyboard.press('Escape');original.wait_for(state='detached');loc('현재 Job의 이미지 · 순환 탐색').wait_for(state='hidden')
        assert frame.locator('body').evaluate("()=>!document.__mmsActiveOriginalWindow")
        mark('real original image hold repeats, release stops, outside click deactivates and close removes ownership')
''')
# More than one heavy report at once and a longer close sequence. Preserve original existing test.
anchor="        mark('12 lazy headers, native scroll endpoints, selected report retained and closed')"
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'''
        choose('1000','100000')
        multi=[resources()]
        for cycle in range(3):
            click('Report 추가');click('Report 추가')
            names=frame.get_by_text(re.compile(r'^Report-[0-9]+$')).filter(visible=True)
            names.first.click();wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
            click('전체 선택');wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            names.last.click();wait(r'전체 100,?000 / 선택 0 / 제외 0',True);ready(100000)
            names.first.click();wait(r'전체 100,?000 / 선택 100,?000 / 제외 0',True)
            click('전체 닫기');wait(r'열린 Report 0 / 생성된 세션 0',True);page.wait_for_timeout(300);multi.append(resources())
        (D/'multi-report-lifecycle.json').write_text(json.dumps(multi,indent=2))
        mark('three two-report 100k session retention and close cycles with actual memory measurements')
''')
p.write_text(s)
# Middle tab selection through the existing navigator must center the real tab header, not merely make it visible.
p=integration/'browser.py'
s=p.read_text()
anchor="        page.screenshot(path=str(D/'tab-overflow.png'))"
assert s.count(anchor)==1
s=s.replace(anchor,'''        # Existing navigator selects a non-edge tab while the strip is at its right endpoint.
        combo=frame.get_by_text('Report-17',exact=True).filter(visible=True).first
        combo.scroll_into_view_if_needed()
        box=combo.bounding_box();assert box
        page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
        popup=frame.locator('.opensilver-popup').filter(visible=True)
        # If the first visible title was the header rather than the navigator, use the second.
        if popup.count()==0:
            combo=frame.get_by_text('Report-17',exact=True).filter(visible=True).last
            combo.click()
        popup.get_by_text('Report-12',exact=True).filter(visible=True).last.click()
        wait(r'전체 1,?000 / 선택 0 / 제외 0',True)
        for _ in range(40):
            center=(begin.bounding_box()['x']+end.bounding_box()['x']+end.bounding_box()['width'])/2
            titles=frame.get_by_text('Report-12',exact=True).filter(visible=True)
            positions=[t.bounding_box() for t in titles.all()]
            if any(abs(q['x']+q['width']/2-center)<36 for q in positions if q):break
            page.wait_for_timeout(100)
        else:raise AssertionError(('selected middle tab not centered',positions,center))
        mark('actual navigator selection centers middle tab')
'''+anchor)
p.write_text(s)


# Keep the actual native RepeatButton pressed independently of transient ReactiveCommand execution.
# A native Command binding is deliberately replaced by XAML Click -> InvokeCommandAction.
for direction in ('Previous','Next'):
    rel='MmsWebLab/OriginalImageWindow.xaml'
    p=root/'projects'/rel
    content=p.read_text()
    a=content.index('x:Name="'+direction+'Button"')
    b=content.index('/>',a)
    old=content[a:b+2]
    cmd='                Command="{Binding '+direction+'Command, Mode=OneWay}"\n'
    assert cmd in old
    new=old.replace(cmd,'')
    new=new[:-2]+'''>
                <i:Interaction.Triggers>
                    <i:EventTrigger EventName="Click">
                        <i:InvokeCommandAction Command="{Binding '''+direction+'''Command, Mode=OneWay}"/>
                    </i:EventTrigger>
                </i:Interaction.Triggers>
            </controls:PathRepeatButton>'''
    edit(rel,old,new)
# Restore original 66's synthetic GroupNumber identity without conflating group number and JobID.
edit('Demo.Web.Core/Measurement.cs','        public int Seq => Id;','''        public int GroupNumber => 1 + Id % 3;

        public int Seq => Id;''')
edit('Demo.Web.Core/MeasurementOrder.cs','''        Die,
        CD''','''        Die,
        CD,
        Group''')
edit('Demo.Web.Core/MeasurementOrder.cs','''                case MeasurementSortColumn.CD:
                    comparison = a.CD.CompareTo(b.CD);
                    break;''','''                case MeasurementSortColumn.CD:
                    comparison = a.CD.CompareTo(b.CD);
                    break;
                case MeasurementSortColumn.Group:
                    comparison = a.GroupNumber.CompareTo(b.GroupNumber);
                    break;''')
edit('MmsWebLab/DetailPanelView.xaml','''            <Button Grid.Column="5" Content="CD" FontWeight="SemiBold" Margin="1,0"
                Command="{Binding SortCommand, Mode=OneTime}" CommandParameter="CD"/>''','''            <Button Grid.Column="5" Content="CD" FontWeight="SemiBold" Margin="1,0"
                Command="{Binding SortCommand, Mode=OneTime}" CommandParameter="CD"/>
            <Button Grid.Column="6" Content="Group" FontWeight="SemiBold" Margin="1,0"
                Command="{Binding SortCommand, Mode=OneTime}" CommandParameter="Group"/>''')
p=root/'projects/MmsWebLab/DetailPanelView.xaml'
s0=p.read_text()
a=s0.index('<Grid Margin="6,6,6,2">')
b=s0.index('</Grid.ColumnDefinitions>',a)
s0=s0[:b]+ '    <ColumnDefinition Width="*"/>\n            '+s0[b:]
a=s0.index('<Grid Grid.Column="1" Background="Transparent">')
b=s0.index('</Grid.ColumnDefinitions>',a)
s0=s0[:b]+'    <ColumnDefinition Width="*"/>\n                            '+s0[b:]
old='''                            <TextBlock Grid.Column="4" Text="{Binding CDText, Mode=OneWay}" VerticalAlignment="Center"/>'''
assert s0.count(old)==1
s0=s0.replace(old,old+'''
                            <TextBlock Grid.Column="5" Text="{Binding Data.GroupNumber, Mode=OneWay}" VerticalAlignment="Center"/>''')
p.write_text(s0)
p=root/'verification/CoreTests/Program.cs'
s0=p.read_text()
needle='                MeasurementSortColumn.CD => row.CD,'
assert s0.count(needle)==1
s0=s0.replace(needle,needle+'\n                MeasurementSortColumn.Group => row.GroupNumber,')
s0=s0.replace('five detail sort orders','six detail sort orders').replace('200 ordered selection operations across five columns','240 ordered selection operations across six columns')
p.write_text(s0)
p=root/'projects/MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('88-candidate','88r1-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(p.read_text().replace('CANDIDATE88_BUILD_PASS','CANDIDATE88R1_BUILD_PASS'))
# Refresh live source anchors after additional changes and retain exact code.
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z: data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(root/'projects'/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'88-candidate',b'88r1-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
# Verify group sorting through real UI independently from existing ID-based selection test.
p=integration/'browser.py'
s0=p.read_text()
needle="        mark('actual detail descending identity, native page movement, cached tab scroll and reset')"
assert s0.count(needle)==1
s0=s0.replace(needle,needle+'''
        click('Group');wait('정렬: Group ↑')
        ids=wait_detail(lambda values:len(values)>=3 and all(i%3==0 for i in values))
        click('Group');wait('정렬: Group ↓')
        ids=wait_detail(lambda values:len(values)>=3 and all(i%3==2 for i in values))
        click('Image ID');wait('정렬: Image ID ↑');wait_detail(lambda values:values[0]==0)
        mark('actual Group sort restores original 66 group number and preserves report identity')
''')
# Keep hold assertion; use a longer press and capture the actual index before release.
s0=s0.replace('page.wait_for_timeout(1250);page.mouse.up()','page.wait_for_timeout(1500);page.mouse.up()')
p.write_text(s0)

# Core input zip excludes generated artifacts. Preserve exact source and reproducibility.
for directory,out in [(root,Path('/tmp/mms88.zip')),(integration,Path('/tmp/integration88.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PROJECT_CHANGED',json.dumps(changed),flush=True)
