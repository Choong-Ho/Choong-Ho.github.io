from pathlib import Path
import sys, zipfile, json, subprocess, hashlib
base,root,site,overlay=map(Path,sys.argv[1:5])
root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None
    z.extractall(root)
subprocess.run([sys.executable,str(Path(__file__).with_name('prepare_r17_rbf_probe.py')),str(root)],check=True)
p=root/'projects'
assert hashlib.sha256((p/'Demo.Web.Core/SpatialFieldInterpolator.cs').read_bytes()).hexdigest()=='52f71369935ed1e682970d7bf3ee3e97d701ef166a58bf77a0d81bddf9380b3d'
assert hashlib.sha256((p/'Demo.Web.Core/CduField.cs').read_bytes()).hexdigest()=='cea10d8e4f8d5e72bb916313646f0627f70b71c6edb5af4fb8e574f02c8f7b4e'
assets=site/'mms/assets'
a=json.loads((assets/'architecture.json').read_text())
reviews=json.loads((assets/'code-reviews.json').read_text())
for k,v in a.items():
    if v.get('source')=='web':
        for ref in v['refs']:
            if ref['file']=='Demo.Web.Core/SpatialFieldInterpolator.cs' and ref['anchor']=='private bool TryFitRbf':
                ref['anchor']='private IEnumerable<int> PrepareRbf('
            if ref['file']=='Demo.Web.Core/CduField.cs' and ref['anchor']=='new SpatialFieldInterpolator(samples, token)':
                ref['anchor']='await SpatialFieldInterpolator.CreateAsync(samples, token)'
            lines=(p/ref['file']).read_text().splitlines()
            hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l]
            assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
for file,extra in [('Demo.Web.Core/SpatialFieldInterpolator.cs',' 동일한 수치 준비 절차를 동기 및 비동기에서 공유한다. 역행렬 전체 대신 8열 단위 LU 풀이와 재사용 버퍼로 조건수 및 LOO 대각을 계산한다. 비동기 준비는 단계 경계에서 취소와 시간 예산을 확인하며 완성된 모델만 게시한다.'),('Demo.Web.Core/CduField.cs',' 공간 보간 모델 준비에도 비동기 취소와 UI 양보를 적용한다. LU 분해 자체는 분할하지 않는다.')]:
    reviews[file]['description']+=extra
    a['review-'+file]['desc']=reviews[file]['description']
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
    for n in ['verification/CoreTests/LegacySpatialFieldInterpolator.cs','verification/CoreTests/RbfPreparationTests.cs']:
        assert n not in old.namelist()
        out.writestr(n,(root/n).read_bytes())
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2))
    z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R17_PRODUCT_READY')
