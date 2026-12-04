"""Finalize an actually tested published artifact, preserving original portfolio scripts."""
from pathlib import Path
import hashlib,re,zipfile,json,shutil,sys
root=Path(sys.argv[1]).resolve()
site=root/'staged_site'; p=site/'mms/index.html'; html=p.read_text(encoding='utf-8')
sha=lambda b:hashlib.sha256(b).hexdigest()
scripts=lambda h: ''.join(re.findall(r'<script\b[^>]*>.*?</script>',h,re.S)).encode()
assert sha(scripts(html))=='b81453ef340921e3ec82d680a9c4805cd0a550d223d65e12c1b3906ce3c77501'
result=json.loads((root/'diagnostics/result.json').read_text())
assert not result['errors'] and len(result['passed_stages'])>=10
for name in ('Core','Foundation','Controls','Search','Imaging','Visualization'):
 assert list((site/'mms/wasm/_framework').glob(f'Demo.Web.{name}.*.wasm')),name
sources=site/'mms/downloads/MMS_CSharp_XAML_WebLab_69.zip'; sources.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(sources,'w',zipfile.ZIP_DEFLATED) as z:
 for directory in ('overlay','shared','generated_host'):
  for f in sorted((root/directory).rglob('*')):
   if f.is_file() and (directory!='generated_host' or f.suffix=='.csproj'):
    rel=f.relative_to(root); z.write(f, str(rel) if directory!='generated_host' else 'verified_project_configuration/'+str(f.relative_to(root/'generated_host')))
 for name in ('build.py','global.json','server.py','acceptance.py','split_projects.py','patch_input_bridge.py'):
  z.write(root/name,name)
 # The build template uses a candidate status before runtime verification, never a verified claim before execution.
 template=re.sub(r'<p><a href="\./wasm/" target="_blank" rel="noopener">C# · XAML WebAssembly 시연 열기 \(빌드 후보\)</a> — 실제 브라우저 동작 검증 후 공개\.</p>','<!-- WASM_BUILD_STATUS -->',html,count=1)
 assert template.count('<!-- WASM_BUILD_STATUS -->')==1
 z.writestr('MMS_Engineering_Portfolio_69_candidate.html',template)
 z.writestr('README.md','''# MMS 69 웹 독립 시연 소스\n\n66 공개 포트폴리오의 62차 독립 WPF 소스를 기준으로 한 브라우저 호환 구현. 실제 회사 코드 및 데이터는 포함하지 않습니다.\n.NET SDK 10.0.404 / OpenSilver 3.3.3 / ReactiveUI 20.1.63. Core, Foundation, Controls, Search, Imaging, Visualization, App 7개 기능 프로젝트 및 Browser host.\n새 폴더에서 `dotnet workload install wasm-tools`, `python -m pip install brotli Pillow playwright`, `python build.py`, `python server.py 8765` 순으로 실행. 브라우저에서 http://127.0.0.1:8765/mms/wasm/ 접속. `playwright install chromium`, `python acceptance.py`로 실제 테스트.\nverified_project_configuration은 실제 CI 빌드 프로젝트 설정입니다. 생성기에서 해당 설정과 각 소스 입력을 조합합니다. Windows WPF 빌드와 성능 동등성은 별도 검증 사항입니다.\n입력 브리지 호환 패치: OpenSilver 3.3.3 InputManager의 ProcessInput/ProcessPointerInput은 void입니다. 동기 호출을 그대로 유지하면서 그 두 콜백의 불필요한 반환 직렬화만 제거하고 실제 예외를 숨기지 않습니다.\n''')
old=html
html=html.replace('C# · XAML WebAssembly 이식판 (68차 검증 후보)','C# · XAML WebAssembly 이식판 (69차 실행 검증)')
html=html.replace('공통 C# 모델·탭 관리·CDU 계산을 62차와 공유하고 OpenSilver용 XAML 화면을 추가했습니다. 실제 빌드 및 브라우저 실행 전에는 공개 실행 링크를 활성화하지 않습니다. 아래 기존 웹 시연은 JavaScript 구현입니다.','66차의 독립 C#·XAML 설계 및 기능을 브라우저 호환 구조로 이식했습니다. 실제 .NET WebAssembly 빌드, ReactiveUI, 7개 기능 어셈블리 및 Chromium 주요 기능 회귀를 확인했습니다. 아래 기존 시연은 JavaScript 구현이며 Windows WPF 실행과 전체 성능 동등성은 별도 검증 대상입니다.')
html=html.replace('<span>68차 웹 소스는 별도 소스 패키지로 제공</span>','<a href="./downloads/MMS_CSharp_XAML_WebLab_69.zip" download>69차 C# · XAML 웹 프로젝트 소스 ZIP</a>')
html=html.replace('C# · XAML WebAssembly 시연 열기 (빌드 후보)</a> — 실제 브라우저 동작 검증 후 공개.','C# · XAML WebAssembly 실제 시연 열기</a> — 실제 빌드 및 주요 기능 검증 통과.')
html=html.replace('68차 웹 이식판은 별도 프로젝트입니다.','69차 웹 이식판은 별도 프로젝트입니다.')
assert html!=old and '실제 시연 열기' in html and '69차 C# · XAML 웹 프로젝트 소스 ZIP' in html
assert scripts(html)==scripts(old)
assert re.findall(r'data:application/zip;base64,([^"\']+)',html)==re.findall(r'data:application/zip;base64,([^"\']+)',old)
p.write_text(html,encoding='utf-8')
manifest={str(f.relative_to(site)):sha(f.read_bytes()) for f in sorted(site.rglob('*')) if f.is_file() and f.name!='build-manifest.json'}
(site/'build-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print('FINALIZE_OK',len(manifest),sha(p.read_bytes()),sha(sources.read_bytes()),flush=True)
