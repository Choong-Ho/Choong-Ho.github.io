import pathlib, zipfile, json, sys, hashlib, xml.etree.ElementTree as ET
base,root,site,overlay=map(pathlib.Path,sys.argv[1:5]); root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None; z.extractall(root)
p=root/'projects'; changed=[]
def edit(rel, replacements):
    f=p/rel; s=f.read_text()
    for a,b in replacements:
        assert s.count(a)==1,(rel,a,s.count(a));s=s.replace(a,b,1)
    f.write_text(s);changed.append(rel)
    if f.suffix=='.xaml':ET.fromstring(s)
edit('MmsWebLab/BrowserWindowInput.cs',[
('private readonly object _element;','private readonly string _registrationId = Guid.NewGuid().ToString("N");'),
('_element = Interop.GetDiv(surface);','var element = Interop.GetDiv(surface);'),
('const root = $0, callback = $1;','const root = $0, callback = $1, registrationId = $2;'),
('const handler = entries.get(owner);','const handler = entries.get(owner)?.handler;'),
('add(target, handler) {\n                                    entries.set(target, handler);','add(target, handler, id, previousTabIndex) {\n                                    entries.set(target, {handler, id, previousTabIndex});'),
('remove(target) {\n                                    entries.delete(target);\n                                    if (owner === target) setOwner(null, false);','''remove(id) {
                                    // 등록 ID로 해제한다. 이미 DOM에서 분리된 창도 Map에서 제거할 수 있다.
                                    let target = null, registration = null;
                                    for (const [element, entry] of entries) {
                                        if (entry.id === id) { target = element; registration = entry; break; }
                                    }
                                    if (!registration) return;
                                    entries.delete(target);
                                    if (owner === target) setOwner(null, false);
                                    target.removeAttribute('data-mms-original-window');
                                    if (registration.previousTabIndex === null) target.removeAttribute('tabindex');
                                    else target.setAttribute('tabindex', registration.previousTabIndex);'''),
('''                        root.__mmsReleaseInput = () => {
                            router.remove(root);
                            root.removeAttribute('data-mms-original-window');
                            if (previousTabIndex === null) root.removeAttribute('tabindex');
                            else root.setAttribute('tabindex', previousTabIndex);
                            delete root.__mmsReleaseInput;
                        };
                        router.add(root, callback);''','                        router.add(root, callback, registrationId, previousTabIndex);'),
('", _element, _callback);','", element, _callback, _registrationId);'),
('using var result = Interop.ExecuteJavaScript("if($0.__mmsReleaseInput)$0.__mmsReleaseInput()", _element);','// DOM 연결 상태와 무관하게 문서의 등록을 제거한 뒤 C# callback을 해제한다.\n                using var result = Interop.ExecuteJavaScript("document.__mmsWindowRouter?.remove($0)", _registrationId);')])
edit('MmsWebLab/OriginalImageWindow.xaml.cs', [('        private void OnContentUnloaded(object sender, RoutedEventArgs e) => DetachInput();','''        protected override void OnClosing(System.ComponentModel.CancelEventArgs e)
        {
            base.OnClosing(e);
            // 닫기가 취소되지 않은 경우 DOM 분리 전에 입력 소유권을 해제한다.
            if (!e.Cancel) DetachInput();
        }

        private void OnContentUnloaded(object sender, RoutedEventArgs e) => DetachInput();''')])
edit('Demo.Web.Imaging/ThumbnailCell.xaml',[('Height="164"','Height="172"'),('Margin="2,0,0,0" />','VerticalAlignment="Center" />')])
f=p/'MmsWebLab/PreviewWorkspaceView.xaml';s=f.read_text(); start=s.index('            <Button\n                Content="이전 페이지"');end=s.index('        </WrapPanel>',start);nav=s[start:end];s=s[:start]+s[end:];pos=s.index('        <controls:ImageListBox');s=s[:pos]+'        <WrapPanel Orientation="Horizontal" Margin="0,0,0,5">\n'+nav+'        </WrapPanel>\n'+s[pos:];s=s.replace('ItemHeight="230"','ItemHeight="244"').replace('<RowDefinition Height="40"/>','<RowDefinition Height="36"/>').replace('<RowDefinition Height="Auto"/>','<RowDefinition Height="36"/>');ET.fromstring(s);f.write_text(s);changed.append('MmsWebLab/PreviewWorkspaceView.xaml')
# Bundle only exact independent inputs, retaining each original relative path.
with zipfile.ZipFile(base) as z, zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as o:
    for n in z.namelist():
        if not n.endswith('/'):o.write(root/n,n)
# Preserve actual published editorial assets; correct code references to changed line positions.
assets=site/'mms/assets'; a=json.loads((assets/'architecture.json').read_text())
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines(); hits=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/code-reviews.json','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:
        if (site/n).exists():z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2))
print('R2_PRODUCT_FILES',changed,flush=True)
