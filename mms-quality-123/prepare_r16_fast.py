from pathlib import Path
import sys, zipfile, json, xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[];added=[]
def edit(f,pairs):
    path=root/f;s=path.read_text()
    for a,b in pairs:
        assert s.count(a)==1,(f,a,s.count(a));s=s.replace(a,b,1)
    path.write_text(s);changed.append(f)
    if path.suffix in ('.xaml','.csproj'):ET.fromstring(s)
def add(f,s):
    path=root/f;assert not path.exists();path.write_text(s);added.append(f)

edit('projects/Demo.Web.Foundation/BrowserAccessibility.cs',[
('        private static void OnToggleChanged(object sender, RoutedEventArgs args) => Apply((FrameworkElement)sender);', '''        // 체크 상태 변경은 이미 소유한 DOM의 상태 속성만 갱신한다.
        // 이름, 역할, 일반 컨트롤용 스크립트를 반복 전송하지 않는다.
        private static void OnToggleChanged(object sender, RoutedEventArgs args)
        {
            if (sender is not CheckBox check || !check.IsLoaded ||
                string.IsNullOrWhiteSpace(GetName(check)) || Interop.GetDiv(check) is not object root)
            {
                return;
            }

            Interop.ExecuteJavaScriptVoidAsync(@"
                (() => {
                    const root = $0;
                    if (root?.isConnected && root.getAttribute('data-mms-a11y') === 'control')
                        root.setAttribute('aria-checked', $1);
                })();", root, CheckedState(check));
        }

        private static string CheckedState(CheckBox check) =>
            check.IsChecked == true ? "true" : check.IsChecked == false ? "false" : "mixed";

        // 기존 OpenSilver DOM 생성 큐 및 명명된 컨트롤의 소유 경계를 그대로 따른다.
        private static void ApplyCheckBox(CheckBox check, object root, string name)
        {
            Interop.ExecuteJavaScriptVoidAsync(@"
                (() => {
                    const root = $0, name = $1;
                    if (!root?.isConnected) return;
                    if (!name.trim()) {
                        if (root.getAttribute('data-mms-a11y') !== 'control') return;
                        for (const key of ['aria-label','role','aria-disabled','aria-checked','data-mms-a11y'])
                            root.removeAttribute(key);
                        return;
                    }
                    root.setAttribute('role','checkbox');
                    root.setAttribute('aria-label',name);
                    root.setAttribute('data-mms-a11y','control');
                    root.setAttribute('aria-disabled',$2);
                    root.setAttribute('aria-checked',$3);
                })();", root, name, check.IsEnabled ? "false" : "true", CheckedState(check));
        }'''),
('            string name = GetName(element) ?? string.Empty;\n            // Composite list widgets', '''            string name = GetName(element) ?? string.Empty;
            if (element is CheckBox check)
            {
                ApplyCheckBox(check, root, name);
                return;
            }

            // Composite list widgets'''),
('element is TextBox ? "native-input" : element is CheckBox ? "checkbox" : element is ButtonBase ? "button" : "group";','element is TextBox ? "native-input" : element is ButtonBase ? "button" : "group";'),
('            string disabled = role == "button" || role == "combobox" || role == "checkbox" ? (element.IsEnabled ? "false" : "true") : "";\n            string checkedState = element is CheckBox checkBox ? (checkBox.IsChecked == true ? "true" : checkBox.IsChecked == false ? "false" : "mixed") : "";','            string disabled = role == "button" || role == "combobox" ? (element.IsEnabled ? "false" : "true") : "";'),
('const root = $0, name = $1, role = $2, expanded = $3, disabled = $4, value = $5, checkedState = $6;', 'const root = $0, name = $1, role = $2, expanded = $3, disabled = $4, value = $5;'),
("                    if (checkedState) node.setAttribute('aria-checked', checkedState);\n",""),
('})();", root, name, role, expanded, disabled, value, checkedState);','})();", root, name, role, expanded, disabled, value);')])
# Only change accessibility implementation. Keep native container, original bindings,
# chart, selection, all lifetime contracts and the exact existing browser regression.
assets=site/'mms/assets'
a=json.loads((assets/'architecture.json').read_text())
reviews=json.loads((assets/'code-reviews.json').read_text())
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines()
            hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l]
            assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
file='Demo.Web.Foundation/BrowserAccessibility.cs'
if file in reviews:
    text=reviews[file]['description']+' 명명된 CheckBox의 이름·역할 초기화와 체크 상태만 갱신하는 DOM 경로를 분리하여 중복 스크립트 전송을 줄인다.'
    reviews[file]['description']=text
    if 'review-'+file in a:a['review-'+file]['desc']=text
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2))
    z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R16_FAST_PRODUCT_FILES',sorted(set(changed)),added)
