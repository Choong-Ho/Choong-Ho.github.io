"""Publish the verified r21 runtime under a unique cache namespace. No managed code changes."""
from pathlib import Path
import json,hashlib,shutil,sys,re,gzip,brotli
site=Path(sys.argv[1])
manifest=Path(sys.argv[2])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
inv=lambda:{p.relative_to(site).as_posix():sha(p) for p in site.rglob('*') if p.is_file()}
before=inv();assert before==json.loads(manifest.read_text())
mms=site/'mms'; old=mms/'wasm'; tag='r21-35659b0132b9'
new=mms/('wasm-'+tag)
assert not new.exists()
old.rename(new)
boot=new/'index.html'
text=boot.read_text()
assert text.count('/mms/wasm/')==1 and text.count('122-r9-candidate')==3
text=text.replace('/mms/wasm/','/mms/wasm-'+tag+'/').replace('122-r9-candidate',tag)
# Explicitly report initial loader errors instead of leaving an endless progress indicator.
anchor="            document.body.appendChild(script);"
assert text.count(anchor)==1
text=text.replace(anchor,"""            const fail = () => {
                const indicator = document.querySelector('.loading-indicator-text');
                if (indicator) indicator.textContent = '실행 파일 로드 실패 · 상단 다시 시작 버튼을 눌러 주세요.';
                window.parent.postMessage({type:'mms-lab-load-error'}, location.origin);
            };
            script.addEventListener('error', fail);
            document.body.appendChild(script);""")
anchor="                document.body.appendChild(scriptWebAssembly);"
assert text.count(anchor)==1
text=text.replace(anchor,"                scriptWebAssembly.addEventListener('error', fail);\n"+anchor)
boot.write_text(text)
for suffix,content in [('.br',brotli.compress(boot.read_bytes())),('.gz',gzip.compress(boot.read_bytes(),mtime=0))]:
    Path(str(boot)+suffix).write_bytes(content)
old.mkdir()
# Canonical older iframe address also reaches the isolated release.
(old/'index.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=../wasm-'+tag+'/"><title>MMS WebLab</title><p><a href="../wasm-'+tag+'/">MMS 시연 실행</a></p><script>location.replace("../wasm-'+tag+'/");</script></html>')
js=mms/'assets/portfolio.js'
s=js.read_text();assert s.count("frame.src='./wasm/';")==1
s=s.replace("frame.src='./wasm/';","frame.src='./wasm-"+tag+"/';")
anchor="    } else if (data?.type === 'mms-lab-size'"
assert s.count(anchor)==1
s=s.replace(anchor,"    } else if (data?.type === 'mms-lab-load-error') {\n      byId('wasm-state').textContent='실행 파일 로드 실패 · 다시 시작 필요';\n"+anchor)
# Use a different script URL, even if the previous file is fresh in HTTP cache.
newjs=js.with_name('portfolio-'+tag+'.js')
newjs.write_text(s)
# Keep legacy script URL, allowing previously cached HTML to use either script safely.
js.write_text(s)
html=mms/'index.html';h=html.read_text()
assert h.count('./assets/portfolio.js')==1
html.write_text(h.replace('./assets/portfolio.js','./assets/'+newjs.name))
after=inv()
for p,digest in before.items():
    if p.startswith('mms/wasm/'):
        rel=p.removeprefix('mms/wasm/')
        if rel not in ('index.html','index.html.br','index.html.gz'):
            assert after['mms/'+new.name+'/'+rel]==digest,p
    elif p not in ('mms/index.html','mms/assets/portfolio.js'):
        assert after[p]==digest,p
assert len(after)==len(before)+2
manifest.write_text(json.dumps(after,indent=2)+'\n')
print('CACHE_NAMESPACE_PATCH',json.dumps({'tag':tag,'files':len(after),'original':len(before),'managed_runtime_unchanged':True}))
