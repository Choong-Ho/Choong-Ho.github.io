from pathlib import Path
import sys,zipfile,json,xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[]
def edit(rel,replacements):
    f=p/rel;s=f.read_text()
    for a,b in replacements:
        assert s.count(a)==1,(rel,a,s.count(a));s=s.replace(a,b,1)
    f.write_text(s);changed.append(rel)
    if f.suffix=='.xaml':ET.fromstring(s)
edit('MmsWebLab/MapOptionsDialogViewModel.cs',[(
'''        public bool Confirmed
        {
            get;
            private set;
        }''',
'''        // Capture accepted values before closing: detaching the View can update TwoWay bindings.
        public (string Mode, int Digits, int Resolution, double Minimum, double Maximum)? ConfirmedOptions
        {
            get;
            private set;
        }'''),('            Confirmed = true;', '            ConfirmedOptions = (Mode, Digits, Resolution, Minimum, Maximum);')])
edit('MmsWebLab/ReportSession.cs',[(
'''                if (!model.Confirmed || _closed)
                {
                    return;
                }

                string mode = model.Mode;
                int digits = model.Digits;
                int resolution = model.Resolution;
                double minimum = model.Minimum;
                double maximum = model.Maximum;
                ResourceCleanup.RunAll(
                    () => _maps.ApplyPresentation(map => map.ApplyOptions(mode, digits, resolution, minimum, maximum)),''',
'''                if (_closed || model.ConfirmedOptions is not { } result)
                {
                    return;
                }

                ResourceCleanup.RunAll(
                    () => _maps.ApplyPresentation(map => map.ApplyOptions(result.Mode, result.Digits, result.Resolution, result.Minimum, result.Maximum)),''')])
edit('MmsWebLab/ReportView.xaml', [('맵·차트 선택으로 썸네일 좁히기','분석 선택으로 썸네일 좁히기'),('휠로 확대·축소','Ctrl+휠로 확대·축소'),('맵·차트 선택이 없으면 현재 필터의 썸네일을 표시합니다.','맵·차트·상세 목록에서 선택한 항목이 없으면 현재 필터의 썸네일을 표시합니다.')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
f='MmsWebLab/MapOptionsDialogViewModel.cs';k='review-'+f
text='범위 입력이 변경될 때만 검증하고 오류 표시와 CanExecute가 같은 결과를 사용한다. 확인 시 값 튜플로 확정 결과를 보존하므로 View 분리 중 TwoWay 선택값이 초기화되어도 Report에 전달되는 설정은 바뀌지 않는다. 취소 시에는 확정 결과를 만들지 않는다.'
reviews[f]['description']=text;a[k]['desc']=text;a[k]['refs'].append({'file':f,'line':1,'anchor':'ConfirmedOptions = (Mode,'})
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines();hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2));z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R4_FIX_PRODUCT_FILES',changed,flush=True)
