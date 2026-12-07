"""Patch only the portfolio shell around an already verified r17 runtime.
Run with the root extracted from the exact GitHub artifact. No product input modified.
"""
import hashlib, json, sys, re, zipfile
from pathlib import Path

root=Path(sys.argv[1]); site=root/'site110'; mms=site/'mms'; assets=mms/'assets'
html=mms/'index.html'; arch=assets/'architecture.json'; reviews=assets/'code-reviews.json'
manifest=root/'mms110/site-manifest.json'
sha=lambda b:hashlib.sha256(b).hexdigest()
def inventory():return {p.relative_to(site).as_posix():sha(p.read_bytes()) for p in sorted(site.rglob('*')) if p.is_file()}
before=inventory(); assert before==json.loads(manifest.read_text()),'original site manifest mismatch'
source_before=sha((root/'mms110.zip').read_bytes())
h=html.read_text(); a=json.loads(arch.read_text()); r=json.loads(reviews.read_text())
def replace(old,new):
 global h
 assert h.count(old)==1,(old,h.count(old))
 h=h.replace(old,new)
def refs(pairs):
 result=[]
 for file,anchor in pairs:
  data=(assets/'code/web71'/file).read_text().splitlines()
  hits=[i+1 for i,l in enumerate(data) if anchor in l]
  assert len(hits)==1,(file,anchor,hits)
  result.append({'file':file,'line':hits[0],'anchor':anchor})
 return result
def review(file,title,desc,pairs):
 key='review-'+file
 assert key not in a and file not in r,(file,key)
 a[key]={'title':title,'type':'코드 리뷰','desc':desc,'source':'web','refs':refs(pairs)}
 r[file]={'title':title,'description':desc,'inspect':key}
def extend_review(file,desc,pairs):
 key=r[file]['inspect']; r[file]['description']+=desc; a[key]['desc']=r[file]['description'];a[key]['refs'].extend(refs(pairs))
def route(key,title,desc,pairs):
 assert key not in a
 a[key]={'title':title,'type':'현재 웹 실행 구조','desc':desc,'source':'web','graph':'web-runtime','refs':refs(pairs)}
 return f'<article><button type="button" class="web-code-link" data-inspect="{key}">{title}</button><p>{desc}</p></article>'
# Historical WPF reference figures are intentionally unchanged; make their scope explicit.
replace('<strong>독립 개선판의 범위</strong><p>독립 구현은 동일 맵 모델에 보간 필드와 색상 결과를 보관하며, View는 계측 좌표·비트맵·선택 표시를 담당합니다. WPF에서는 RenderTargetBitmap 자체를 Freeze하고 별도 전체 복사를 없앴습니다. 원본 RBF/PWL이나 프로젝트의 좌표 보정 알고리즘을 재현한 것은 아닙니다.</p>', '<strong>WPF 참고 코드와 웹 실행의 차이</strong><p>두 구현은 수치 보간과 색상·선택 갱신을 분리합니다. 아래 WPF 참고 코드에서는 IDW 및 RenderTargetBitmap의 Freeze를 사용합니다. 웹 시연에서는 교차검증으로 IDW·평면 잔차 IDW·thin-plate spline 후보를 비교하고, .NET WebAssembly에서 수치 준비와 표시를 분리합니다. 원본 ALGLIB RBF/PWL 및 장비 좌표 보정을 동일하게 실행하는 것은 아닙니다.</p>')
replace('<h3>공통 맵 타입과 보간·표시 계층</h3><p>사용처와 연산 비용의 분리</p>','<h3>공통 맵 타입과 보간·표시 계층</h3><p>Windows WPF 참고 코드 · 사용처와 연산 비용의 분리</p>')
replace('MMS의 RBF/PWL 대신 참고 코드에서 IDW를 적용했습니다. 선택 변경 시에는 수치 보간을 다시 실행하지 않습니다.','이 도식은 Windows WPF 참고 코드의 IDW 경로입니다. 웹 시연의 교차검증 기반 보간은 실제 웹 구현 경로에서 별도로 확인할 수 있습니다. 선택 변경은 수치 보간을 다시 실행하지 않습니다.')
replace('Microsoft.Xaml.Behaviors.Wpf 1.1.3 · 업무 처리와 화면 표현 분리','Windows WPF 참고 코드 · Microsoft.Xaml.Behaviors.Wpf 1.1.3')
replace('원본 해당 화면의 DevExpress EventToCommand를 Microsoft InvokeCommandAction으로 대체한 독립 구현입니다.','WPF 참고 코드의 명령 연결 경로입니다.')
replace('공통 컨트롤은 RoutedEvent와 입력 동작을 제공하고 ViewModel은 ReactiveCommand를 통해 처리합니다. 원본 해당 화면은 DevExpress EventToCommand를 사용했고, 독립 시연에서는 기존 프로젝트에 사용되던 Microsoft.Xaml.Behaviors.Wpf 1.1.3으로 대체했습니다. 검색, 지연 생성, Report 열기는 View 코드비하인드에 업무 처리를 두지 않습니다.','공통 컨트롤은 RoutedEvent와 입력 동작을 제공하고 ViewModel은 ReactiveCommand로 처리합니다. 원본 화면의 DevExpress EventToCommand를 WPF 참고 코드에서 Microsoft InvokeCommandAction으로 대체했습니다. 웹 시연은 별도의 OpenSilver 실행 코드로 같은 책임 분리를 구현합니다.')
replace('미리보기와 분석 화면 모두 동일한 WaferMapViewModel 타입과 보간·색상 캐시를 사용합니다. 메타데이터 단계에는 맵을 만들지 않으며 최초 표시 시 생성합니다. 웹 Lab에서 색상 범위를 변경해도 보간 횟수는 늘지 않는지 확인할 수 있습니다.','WPF 참고 코드와 웹 시연은 각각 공통 WaferMapViewModel과 보간·색상 캐시를 사용합니다. 웹 시연은 가시 미리보기의 계산을 비동기로 준비하며 색상 범위 변경에는 완성된 수치 필드를 재사용합니다. 웹 Lab의 보간·색상 카운터로 비용 경계를 확인할 수 있습니다.')
spatial='Demo.Web.Visualization/SpatialGroupSeriesIndex.cs'; raster='Demo.Web.Visualization/ChartSelectionRaster.cs'; accessibility='Demo.Web.Foundation/BrowserAccessibility.cs'; panel='MmsWebLab/ChartPanelView.xaml.cs'; xaml='MmsWebLab/ChartPanelView.xaml'; plot='Demo.Web.Visualization/DistributionPlot.cs'; field='Demo.Web.Core/SpatialFieldInterpolator.cs'; cdu='Demo.Web.Core/CduField.cs'
review(spatial,'공간 좌표 투영·가중 추세·수명','거리 축은 웨이퍼 반경 비율 R, 각도는 +Y 기준 +X 방향의 도 단위다. 중심각을 미정의로 처리하고 실제 물리 치수나 순환 회귀를 가정하지 않는다. 원시 계측 ID와 CD는 기존 인덱스에서 공유하고 동일 X의 계측 수를 가중한 QR 회귀와 원시 분산으로 R²를 계산한다. 비동기 준비 취소 및 모드 해제 시 투영의 배열과 원본 참조를 해제한다.',[(spatial,'public static WaferPolar FromPosition('),(spatial,'public static async Task<SpatialGroupSeriesIndex> BuildAsync('),(spatial,'internal void Release()'),(spatial,'private IEnumerable<int> BuildSteps()'),(spatial,'private static SpatialTrend Fit('),(spatial,'public int[] Hit('),(plot,'private async Task PrepareSpatialModeAsync')])
review(raster,'선택 강조의 증분·밀집 래스터','선택 ID의 개수와 서로 다른 점유 중심의 개수를 분리한다. 작은 변경에서는 5×5 주변 참조 수를 직접 증감하고, 많은 점유 중심에서는 기존 버퍼를 수평·수직 sliding window로 재사용한다. 집중 그룹은 sparse Dictionary와 dense 배열의 비용에 따라 표현을 선택하되 업무 선택은 Report가 소유한다. 16384 및 32B 기준은 비용 휴리스틱이며 결과 정확성의 조건은 아니다.',[(raster,'public static void Paint('),(raster,'public static void Rebuild('),(raster,'internal const int DenseThreshold'),(raster,'public FocusedPixelCounts('),(raster,'public void Change('),(raster,'public void Render(')])
review(accessibility,'OpenSilver 접근성 어댑터와 DOM 수명','관리 컨트롤의 접근성 이름·상태를 해당 컨트롤의 실제 DOM에 연결한다. 체크 상태 변경은 전체 초기화 대신 aria-checked만 갱신한다. ComboBox는 자신의 생성 컨테이너와 팝업이 열린 기간의 참조만 관찰하고 닫기·이름 해제·Unloaded에서 정리한다. 업무 선택이나 키보드 입력을 JS에서 재구현하지 않는다.',[(accessibility,'private static void OnNameChanged('),(accessibility,'private static void OnToggleChanged('),(accessibility,'private static void ApplyCheckBox('),(accessibility,'private static void UpdateOptions('),(accessibility,'private static void OnComboUnloaded('),(accessibility,'private static void Apply(FrameworkElement')])
review(xaml,'차트 표시·입력·범례의 XAML 계약','공통 PointerGestureBehavior로 실제 차트 표면의 입력을 연결한다. 표시 그룹과 추세 선택은 Plot에 양방향 바인딩하고, 축·범례·표시 요약은 같은 Plot 상태에서 얻는다. 경량 CheckBox 템플릿과 직접 항목 컨테이너를 결합하며 업무 데이터 선택과 범례 표시 선택을 분리한다.',[(xaml,'<ControlTemplate TargetType="CheckBox">'),(xaml,'SelectedItem="{Binding Plot.FocusSeries, Mode=TwoWay}"'),(xaml,'<a11y:PointerGestureBehavior />'),(xaml,'<local:SeriesLegendItemsControl ItemsSource='),(xaml,'Text="{Binding Plot.SeriesVisibilitySummary, Mode=OneWay}"')])
extend_review(panel,' 범례는 같은 파일의 SeriesLegendItemsControl에서 native CheckBox를 직접 컨테이너로 생성하고 Plot 표시 상태에 양방향 연결하며 재사용 시 이름·바인딩·Content를 해제한다.',[(panel,'public sealed class SeriesLegendItemsControl'),(panel,'protected override void PrepareContainerForItemOverride('),(panel,'protected override void ClearContainerForItemOverride(')])
extend_review(field,' 4ms 예산은 단계별 양보 판단 기준이며 LU 분해 자체를 분할하거나 최대 지연을 보장하지 않는다.',[(field,'public static async Task<SpatialFieldInterpolator> CreateAsync('),(field,'if (budget.ElapsedMilliseconds >= 4)')])
# Use the exact actual entry points for the Web-specific route, not WPF reference files.
preview=a['web78-preview']; preview['desc']='가상화 컨테이너에서 맵을 빌리고 취소 가능한 수치 필드 준비를 요청한다. 관측점과 LOO 교차검증을 이용하여 모델을 선택하고 색상 변경은 기존 필드를 재사용한다.'
preview['refs'].extend(refs([(cdu,'await SpatialFieldInterpolator.CreateAsync(samples, token)'),(field,'public static async Task<SpatialFieldInterpolator> CreateAsync('),(field,'private IEnumerable<int> PrepareRbf('),(cdu,'public void ColorizeTo(')]))
replace('가상화 컨테이너 적용 시 맵을 빌리고 취소 가능한 계산을 요청한다. 수치 필드와 색상 렌더링을 분리한다.',preview['desc'])
chart=route('web123-chart','CD 차트와 공간 분석','원시 계측 ID를 유지한 채 순번·거리·각도 투영을 준비한다. 표시 그룹과 업무 선택을 분리하고, 선택 강조는 동일한 참조 개수로 갱신한다.',[(plot,'private async Task PrepareSpatialModeAsync'),(spatial,'public static WaferPolar FromPosition('),(spatial,'private static SpatialTrend Fit('),(plot,'private void ApplyGroupVisibility'),(raster,'public static void Rebuild('),(xaml,'<local:SeriesLegendItemsControl ItemsSource=')])
ax=route('web123-accessibility','공통 컨트롤과 접근성','XAML과 C#의 컨트롤·입력 계약을 유지하고, OpenSilver의 실제 DOM에는 이름과 체크 상태만 연결한다. 항목 재사용 및 팝업 종료 시 이전 연결을 정리한다.',[(panel,'public sealed class SeriesLegendItemsControl'),(panel,'protected override void ClearContainerForItemOverride('),(accessibility,'private static void ApplyCheckBox('),(accessibility,'private static void OnToggleChanged('),(accessibility,'private static void OnComboUnloaded(')])
replace('</p></article></div></section></section><', '</p></article>'+chart+ax+'</div></section></section><')
# Every Web code review must resolve to an actual current source anchor.
for key,item in a.items():
 if item.get('source')!='web':continue
 for ref in item.get('refs',[]):
  f=assets/'code/web71'/ref['file'];assert f.is_file(),(key,ref)
  lines=f.read_text().splitlines();assert 1<=ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1],(key,ref)
for file,item in r.items():
 assert item['inspect'] in a and (assets/'code/web71'/file).is_file(),file
 assert item['description']==a[item['inspect']]['desc'],file
for key in re.findall(r'data-inspect="([^"]+)"',h):assert key in a,key
html.write_text(h);arch.write_text(json.dumps(a,ensure_ascii=False,separators=(',',':'))+'\n');reviews.write_text(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n')
after=inventory(); changed=sorted(k for k in before if before[k]!=after[k]);assert set(before)==set(after)
assert changed==['mms/assets/architecture.json','mms/assets/code-reviews.json','mms/index.html'],changed
assert sha((root/'mms110.zip').read_bytes())==source_before
manifest.write_text(json.dumps(after,indent=2,ensure_ascii=False)+'\n')
(root/'portfolio-review-audit.json').write_text(json.dumps({'changed':changed,'site_files':len(after),'source_zip_sha256':source_before,'reviews':len(r),'web_refs':sum(len(v.get('refs',[])) for v in a.values() if v.get('source')=='web'),'old_site':{k:before[k] for k in changed},'new_site':{k:after[k] for k in changed}},indent=2,ensure_ascii=False))
print((root/'portfolio-review-audit.json').read_text())
