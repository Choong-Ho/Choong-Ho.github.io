from pathlib import Path
import sys, zipfile, json, hashlib, re, html, xml.etree.ElementTree as ET
root, integration = map(Path, sys.argv[1:3])
def edit(path, old, new):
    p=root/'projects'/path
    s=p.read_text()
    assert s.count(old)==1,(path,old,s.count(old))
    p.write_text(s.replace(old,new))
def replace(s,old,new):
    assert s.count(old)==1,(old[:180],s.count(old))
    return s.replace(old,new)

# Do not reactivate or retry a closed coordinator.
edit('MmsWebLab/ReportMapCoordinator.cs','''        public void SetActive(bool active)
        {
            _active = active;''','''        public void SetActive(bool active)
        {
            if (_disposed || _active == active)
            {
                return;
            }

            _active = active;''')
edit('MmsWebLab/ReportMapCoordinator.cs','''            if (_failed)
            {
                _failed = false;''','''            if (!_disposed && _failed)
            {
                _failed = false;''')
edit('MmsWebLab/ReportSession.cs','''        internal void SetActive(bool active)
        {
            _maps.SetActive(active);''','''        internal void SetActive(bool active)
        {
            if (_closed || IsDisposed)
            {
                return;
            }

            _maps.SetActive(active);''')
# Keep the existing whole-report CSV snapshot contract. Release completed task
# references, avoid a synchronous completion overwriting the cleared task, handle empty rows.
edit('MmsWebLab/BrowserReportExportService.cs','''            return _pendingTask = ExportCoreAsync(state, request);''','''            var task = ExportCoreAsync(state, request);
            _pendingTask = task.IsCompleted ? null : task;
            return task;''')
edit('MmsWebLab/BrowserReportExportService.cs','''                token.ThrowIfCancellationRequested();
                OpenSilver.Interop.ExecuteJavaScriptVoid($"(() => {{const u=URL.createObjectURL''','''                token.ThrowIfCancellationRequested();
                if (chunk.Length != 0)
                {
                    string part = JsonSerializer.Serialize(chunk.ToString());
                    OpenSilver.Interop.ExecuteJavaScriptVoid($"window.{key}.push({part});");
                }

                OpenSilver.Interop.ExecuteJavaScriptVoid($"(() => {{const u=URL.createObjectURL''')
edit('MmsWebLab/BrowserReportExportService.cs','''                    _pending = null;
                    request.Dispose();''','''                    _pending = null;
                    _pendingTask = null;
                    request.Dispose();''')
edit('MmsWebLab/BrowserReportExportService.cs','''            Dispose();
            if (_pendingTask != null)
            {
                await _pendingTask;
            }''','''            var task = _pendingTask;
            Dispose();
            if (task != null)
            {
                await task;
            }''')
p=root/'projects/MmsWebLab.Browser/wwwroot/index.html'
p.write_text(p.read_text().replace('89-candidate','90-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE89_BUILD_PASS','CANDIDATE90_BUILD_PASS'))

overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:
    assert z.testzip() is None
    data={n:z.read(n) for n in z.namelist()}
s=data['mms/index.html'].decode()
a=json.loads(data['mms/assets/architecture.json'])
# Retire the obsolete WPF project/download destination. Its two examples are
# already independently reachable in the preserved historical solution explorer.
old_start=s.index('<section class="editorial" data-page="desktop" hidden="" id="desktop">')
old_end=s.index('</section>',old_start)+len('</section>')
old_desktop=s[old_start:old_end]
for file in ['Demo.Desktop/MainWindow.xaml','Demo.Desktop/ViewModels/AnalysisWorkspaceViewModel.cs']:
    assert 'data-source="./assets/code/wpf62/'+file+'"' in old_desktop
    assert any(any(r['file']==file for r in v['refs']) for v in a.values())
s=s[:old_start]+s[old_end:]
s=replace(s,' · <a data-nav="desktop" href="#desktop">독립 WPF 설계 참고 코드</a>','')
catalog='<details id="web-source-list"><summary>실제 웹 시연 소스 탐색</summary><div id="web-code-files"></div></details>'
download='<p class="case-text-links"><a href="./downloads/MMS_CSharp_XAML_WebLab.zip">현재 웹 시연 소스 및 빌드 입력</a></p>'
s=replace(s,catalog,'')
s=replace(s,download,'')
# Actual web project references are derived from the source csproj; WPF is labeled explicitly.
roles={
'MmsWebLab.Browser':'브라우저 호스트 · WASM 시작 · 진단',
'MmsWebLab':'업무 조립 · 검색/Report · 모듈 간 메시지',
'Demo.Web.Visualization':'맵 · 차트 · 색상·렌더링',
'Demo.Web.Imaging':'계측 이미지 · 가상화 목록 · 공유 요청과 캐시',
'Demo.Web.Search':'공통 검색 UserControl · 조회 계약',
'Demo.Web.Controls':'탭 · 가상화 패널 · 반복 버튼',
'Demo.Web.Foundation':'ViewModel · Command · 바인딩 · 공통 계약',
'Demo.Web.Core':'계측 데이터 · 인덱스 · 보간 · 탭 및 캐시 수명'}
parts=['<h3>현재 웹 실행 구조 · OpenSilver / .NET WebAssembly</h3>',
'<p>아래 참조 관계는 현재 실행에 사용한 실제 프로젝트 파일을 기준으로 합니다. 각 프로젝트 이름을 선택하면 빌드 입력의 프로젝트 파일을 확인할 수 있습니다.</p>',
'<div class="table-scroll"><table><thead><tr><th>프로젝트</th><th>책임</th><th>직접 참조</th></tr></thead><tbody>']
projects=root/'projects'
for name,role in roles.items():
    f=projects/name/(name+'.csproj')
    tree=ET.parse(f)
    refs=[Path(el.attrib['Include'].replace('\\','/')).stem for el in tree.iter() if el.tag.split('}')[-1]=='ProjectReference']
    assert all(r in roles for r in refs),(name,refs)
    key='web90-assembly-'+name.replace('.','-')
    lines=f.read_text().splitlines()
    anchors=[]
    for i,line in enumerate(lines,1):
        if '<ProjectReference ' in line:anchors.append({'file':f.relative_to(projects).as_posix(),'line':i,'anchor':line.strip()})
    if not anchors:
        i=next(i for i,line in enumerate(lines,1) if '<Project ' in line)
        anchors=[{'file':f.relative_to(projects).as_posix(),'line':i,'anchor':lines[i-1].strip()}]
    a[key]={'source':'web','title':name,'type':'현재 웹 프로젝트','desc':role+' · 직접 참조: '+(', '.join(refs) or '없음'),'refs':anchors}
    parts.append('<tr><td><button type="button" class="web-code-link" data-inspect="'+key+'">'+html.escape(name)+'</button></td><td>'+html.escape(role)+'</td><td>'+html.escape(', '.join(refs) or '없음')+'</td></tr>')
parts.extend(['</tbody></table></div>',download,catalog,
'<h3 id="wpf-reference">Windows WPF 설계 참고 · 독립 예제</h3>',
'<p>기존 MMS의 설계 의도를 설명하기 위해 작성한 독립 Windows WPF(.NET Framework 4.7.2) 참고 코드입니다. 현재 OpenSilver 웹 실행 프로젝트와는 별개이며, 회사 원본이나 Windows용 실행·다운로드 패키지는 제공하지 않습니다. Windows 빌드·실행을 검증한 것으로 표시하지 않습니다.</p>'])
intro='아래는 독립 시연 솔루션의 실제 프로젝트 참조 관계입니다. 원본 회사 프로젝트를 그대로 공개한 구조가 아닙니다.'
s=replace(s,intro,'현재 웹 실행 구조와 기존 WPF 독립 설계 참고를 구분해 표시합니다. 회사 원본 프로젝트를 그대로 공개한 구조가 아닙니다.')
pos=s.index('id="assemblies"')
# Existing assembly graph starts after the two introductory paragraphs.
i=s.index('</p>',s.index('현재 웹 실행 구조와 기존 WPF 독립 설계 참고를 구분해 표시합니다.',pos))+len('</p>')
s=s[:i]+''.join(parts)+s[i:]
s=replace(s,'원본 설계 참고 코드와 구분되는 현재 실행 코드입니다.','Windows WPF 독립 설계 참고 코드와 구분되는 현재 실행 코드입니다.')
data['mms/index.html']=s.encode()
js=data['mms/assets/portfolio.js'].decode()
js=replace(js,'''    const id = ['preview','lab'].includes(request) ? 'lab-page' : document.querySelector''','''    const anchor = request === 'desktop' ? 'wpf-reference' : ['wpf-reference','web-source-list'].includes(request) ? request : null;
    const id = anchor ? 'assemblies' : ['preview','lab'].includes(request) ? 'lab-page' : document.querySelector''')
js=replace(js,'''    if (location.hash !== '#'+id) history.replaceState(null,'','#'+id);
    window.scrollTo(0,0);
    if (id==='lab-page') startLab();''','''    const hash = '#'+(anchor || id);
    if (location.hash !== hash) history.replaceState(null,'',hash);
    window.scrollTo(0,0);
    if (anchor) {
      const target=byId(anchor);
      if (anchor==='web-source-list') target.open=true;
      target.scrollIntoView({block:'start'});
    }
    if (id==='lab-page') startLab();''')
js=replace(js,'''const catalog=byId('web-source-list');catalog.open=true;catalog.scrollIntoView({block:'start'});''','''navigate('web-source-list');''')
data['mms/assets/portfolio.js']=js.encode()
# Update changed web source anchors; preserve original WPF anchors unchanged.
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(projects/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
# Validate the *whole* inspector including the 315 historical WPF entries, not only new web refs.
p=integration/'stage.py'
s=p.read_text()
s=replace(s,"'MMS_CSharp_XAML_WebLab_71.zip'))","'MMS_CSharp_XAML_WebLab_71.zip','*WPF*.zip','*wpf*.zip'))")
s=replace(s,"assert not list(site.rglob('MMS_WPF_Technical_Lab_62.zip'))","""assert sorted(p.relative_to(site/'mms').as_posix() for p in (site/'mms').rglob('*.zip'))==['downloads/MMS_CSharp_XAML_WebLab.zip']
assert (site/'mms/downloads/MMS_CSharp_XAML_WebLab.zip').read_bytes()==source_zip.read_bytes()
public_html=(site/'mms/index.html').read_text()
assert 'data-nav="desktop"' not in public_html and 'id="desktop"' not in public_html and 'href="#desktop"' not in public_html
assert public_html.count('href="./downloads/MMS_CSharp_XAML_WebLab.zip"')==1
assert all((site/'mms'/path).is_file() for path in re.findall(r'data-source="(\\./assets/code/[^"]+)"',public_html))
assert set(re.findall(r'data-inspect="([^"]+)"',public_html)) <= set(json.loads((site/'mms/assets/architecture.json').read_text()))""")
s=replace(s,"    if info.get('source')!='web':continue\n    for ref in info['refs']:\n        lines=(mirror/ref['file']).read_text().splitlines()","    code_root=mirror if info.get('source')=='web' else site/'mms/assets/code/wpf62'\n    for ref in info['refs']:\n        lines=(code_root/ref['file']).read_text().splitlines()")
p.write_text(s)
p=integration/'browser.py'
s=p.read_text().replace('/tmp/integration89','/tmp/integration90').replace('async name=>{const runtime=','async (element,name)=>{const runtime=').replace('INTEGRATED89_PASS','INTEGRATED90_PASS')
# Before launching the runtime: verify legacy deep link, web code view with no WASM boot, and exact downloadable bytes.
s=replace(s,"        mark('main navigation and bilingual link')","""        mark('main navigation and bilingual link')
        page.goto('http://127.0.0.1:8766/mms/#desktop',wait_until='domcontentloaded')
        page.locator('#wpf-reference').wait_for(state='visible')
        assert page.locator('#desktop').count()==0 and page.locator('#wasm-host iframe').count()==0
        assert page.locator('a[href="#desktop"]').count()==0
        assert page.locator('[data-nav="desktop"]').count()==0
        page.locator('[data-inspect="web90-assembly-MmsWebLab"]').click()
        page.locator('#inspectEditor .CodeMirror').wait_for()
        assert '현재 웹 실행' in page.locator('#inspectSourceLabel').inner_text()
        assert 'MmsWebLab.csproj' in page.locator('#inspectRefs').inner_text()
        page.locator('#inspectClose').click()
        page.locator('[data-inspect="file-201"]').click()
        page.locator('#inspectEditor .CodeMirror').wait_for()
        assert 'Windows WPF' in page.locator('#inspectSourceLabel').inner_text()
        page.locator('#inspectClose').click()
        page.goto('http://127.0.0.1:8766/mms/#web-source-list',wait_until='domcontentloaded')
        files=page.locator('#web-code-files .code-file');files.first.wait_for();assert files.count()==140
        assert page.locator('#wasm-host iframe').count()==0
        assert page.request.get('http://127.0.0.1:8766/mms/downloads/MMS_WPF_Technical_Lab_62.zip').status==404
        response=page.request.get('http://127.0.0.1:8766/mms/downloads/MMS_CSharp_XAML_WebLab.zip')
        assert response.ok and hashlib.sha256(response.body()).hexdigest()==hashlib.sha256(Path('/tmp/mms90.zip').read_bytes()).hexdigest()
        mark('obsolete WPF download destination retired; legacy deep link, WPF reference, actual web project and exact ZIP preserved without runtime boot')""")
# HTTP 404 check via Playwright API does not produce browser console errors.
s=replace(s,"        final_lifetime=lifetime()","        final_lifetime=lifetime()\n        assert final_lifetime and all(x['alive']==0 for x in final_lifetime.values()),final_lifetime")
p.write_text(s)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration89','/tmp/integration90').replace('/tmp/site89','/tmp/site90').replace('HTTP89_INTEGRATED_PASS','HTTP90_INTEGRATED_PASS'))
for directory,out in [(root,Path('/tmp/mms90.zip')),(integration,Path('/tmp/integration90.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH90_PASS',len(a),len(roles),flush=True)
