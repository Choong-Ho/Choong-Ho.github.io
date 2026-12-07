"""Extend design reviews of the exact accepted r19 Web implementation, without changing runtime or source."""
from pathlib import Path
import hashlib,json,sys,re,zipfile,io
root=Path(sys.argv[1]);site=root/'site110';mms=site/'mms';assets=mms/'assets';manifest=root/'mms110/site-manifest.json'
sha=lambda b:hashlib.sha256(b).hexdigest()
inv=lambda:{p.relative_to(site).as_posix():sha(p.read_bytes()) for p in site.rglob('*') if p.is_file()}
old=inv();assert old==json.loads(manifest.read_text());src=(root/'mms110.zip').read_bytes()
a=json.loads((assets/'architecture.json').read_text());r=json.loads((assets/'code-reviews.json').read_text());h=(mms/'index.html').read_text()
with zipfile.ZipFile(io.BytesIO(src)) as z:
 for p in (assets/'code/web71').rglob('*'):
  if p.is_file():assert z.read('projects/'+p.relative_to(assets/'code/web71').as_posix())==p.read_bytes(),p

def refs(pairs):
 out=[]
 for f,anchor in pairs:
  ls=(assets/'code/web71'/f).read_text().splitlines();hits=[i+1 for i,l in enumerate(ls) if anchor in l]
  assert len(hits)==1,(f,anchor,hits)
  out.append({'file':f,'line':hits[0],'anchor':anchor})
 return out
added=[]
def review(f,title,desc,anchors,related=()):
 k='review-'+f;assert f not in r and k not in a
 a[k]={'title':title,'type':'구현 코드 리뷰','desc':desc,'source':'web','refs':refs([(f,x) for x in anchors]+list(related))}
 r[f]={'title':title,'description':desc,'inspect':k};added.append(f)
state='Demo.Web.Core/AnalysisState.cs';delta='Demo.Web.Core/SelectionDelta.cs';ids='Demo.Web.Core/MeasurementIdSet.cs';mapvm='Demo.Web.Visualization/WaferMapViewModel.cs';raster='Demo.Web.Visualization/MapSelectionRaster.cs';coord='MmsWebLab/ReportMapCoordinator.cs';provider='Demo.Web.Imaging/MeasureDataProvider.cs';wrap='Demo.Web.Controls/VirtualizingWrapPanel.cs';life='Demo.Web.Core/TabLifetime.cs';tabs='MmsWebLab/CachedReportTabControl.cs';original='MmsWebLab/OriginalImageService.cs';plot='Demo.Web.Visualization/DistributionPlot.cs'
review(state,'Report 선택 권위와 변경 트랜잭션','선택·제외 ID 및 Die별 개수를 Report 상태가 소유한다. 범위 선택과 명시적 전체 해제를 구분하며, 전체 해제에서도 정확한 제거 ID를 통지한다. 통지 중 재진입한 변경은 FIFO로 처리하고 각 구독자 오류를 수집하여 다른 구독자에게도 변경을 전달한다. UI 모듈은 이 상태의 투영을 소비한다.', ['private void SelectCore(', 'private void ClearSelection(', 'private void ExcludeSelectedCore(', 'public void ExecuteChange(', 'private void NotifyChange('],[(delta,'public bool ClearedAllSelection'),(coord,'public void ApplyChange(')])
review(delta,'변경분 저장과 전체 해제 힌트','작은 변경은 ID 목록, 큰 변경은 고정 ID 범위의 비트 집합으로 저장한다. 전환 기준은 배열 공간의 손익분기점을 고려한 휴리스틱이다. 전체 해제 힌트는 제거 목록을 대체하지 않으며 부분 해제에는 적용하지 않는다. 변경분 순서는 업무 계약이 아니고 서로 다른 트랜잭션의 저장소는 독립적이다.', ['public IReadOnlyCollection<int> Removed', 'public bool ClearedAllSelection', 'private sealed class IdChanges', 'if (_capacity > 0 && _small.Count >= Math.Max'],[(state,'private void ClearSelection(')])
review(ids,'고정 ID 범위의 비트 집합','ID 범위 검사 후 필요한 최초 추가 때 ulong 배열을 할당한다. Contains와 Add/Remove는 비트 연산으로 수행하고 전체 해제는 배열 초기화로 처리한다. 열거는 실제 설정된 비트를 순회하며, 스냅샷은 배열을 복제해 원래 상태 변경과 분리한다. 일반 외부 집합 비교의 HashSet 할당은 선택 hot path와 구별한다.', ['public bool Contains(', 'internal bool Add(', 'internal void Clear()', 'internal MeasurementIdSet Snapshot()', 'int bit = BitOperations.TrailingZeroCount(word);'])
review(mapvm,'공통 맵의 수치·색상·선택 갱신 경계','미리보기와 분석이 같은 맵 모델을 사용하되 미리보기는 업무 선택을 처리하지 않는다. 보간 준비와 색상/선택 래스터 갱신을 분리한다. 선택 ID를 샘플 및 영역 참조 개수에 반영하고, 명시적 대량 전체 해제에서는 기존 전체 초기화 경로를 사용한다. 1024건 기준은 비용 휴리스틱이며 제거 ID의 정확성과는 무관하다. 비활성 화면은 표시 갱신을 지연한다.', ['public async Task BuildPreviewAsync(', 'private async Task BuildFieldAsync(', 'private void RebuildSelectionIndex(', 'public void ApplySelection(', 'if (delta.ClearedAllSelection && delta.Added.Count == 0 && delta.Removed.Count >= 1024)', 'private void DrawSelectionLayer()'],[(raster,'public void Clear(int[] pixels)')])
review(raster,'겹치는 선택 강조의 픽셀 참조 수','기본 이미지와 분리된 선택 래스터에서 링과 영역 경계의 겹침을 픽셀별 ushort 참조 수로 관리한다. 0과 양수 사이의 전환에서만 보라색 픽셀을 변경하므로 겹친 다른 선택 표시를 지우지 않는다. 범위를 벗어난 참조 수는 오류로 처리하고 전체 해제에서는 참조 배열과 픽셀을 함께 초기화한다.', ['public void Clear(int[] pixels)', 'public bool Ring(', 'public bool Border(', 'private bool Change(', 'if ((oldCount == 0) == (count == 0))'])
review(coord,'Report 범위 갱신과 시각화 조정','네 맵과 차트의 소유 상태를 업무 범위별 키로 구분한다. 필터·제외는 준비 작업을 무효화하고, 준비된 화면의 선택만 바뀌면 변경분을 전달한다. 계산 후 취소 여부와 종료 상태를 검사하고 현재 선택을 반영한다. 부분 게시에 실패하면 dirty 상태로 남겨 명시적 재시도에서 권위 상태로 복구한다. View 또는 창의 생성 책임은 갖지 않는다.', ['public void ApplyChange(', 'private async Task PrepareAndCommitAsync(', 'token.ThrowIfCancellationRequested();','var selected = _state.SelectedIds;','public void SelectRegion('],[(mapvm,'public void ApplySelection('),(plot,'public void ApplySelection(')])
review(provider,'10만 행과 실제 화면 래퍼의 수명 분리','원시 계측 데이터와 표시용 MeasureDataInfo를 분리하여 실제 접근된 항목만 생성하고 약한 참조 인덱스에서 재사용한다. 작은 선택 변경은 ID별로 실제 존재하는 래퍼만 갱신하고, 큰 변경·제외는 실체화된 항목을 현재 권위 상태로 동기화한다. 종료 이후 지연 바인딩은 새 래퍼를 만들지 않으며 기존 항목 연결과 저장소 참조를 정리한다.', ['public MeasureDataInfo Get(', 'public void ApplySelection(', 'private void SynchronizeItem(', 'public void Release()'])
review(wrap,'폭 변경과 재활용을 결합한 미리보기 가상화','유한한 표시 폭과 카드 크기로 열 개수·전체 높이·현재 표시 범위를 계산한다. 폭 변경 시 첫 표시 항목의 인덱스를 기준으로 위치를 보정하고 가시 범위 앞뒤 한 행만 추가 생성한다. 범위를 벗어난 컨테이너는 재활용 생성기가 있으면 Recycle하고, 없으면 Remove한다. 이는 UI 컨테이너 가상화이며 모든 데이터나 수치 계산을 없애는 기능은 아니다.', ['protected override Size MeasureOverride(', 'int anchor = (int)(offset / cardHeight) * _columns;', 'int first = Math.Max(0, (int)(offset / cardHeight) - 1) * columns;', 'private void RecycleOutsideRange(', 'protected override Size ArrangeOverride(', 'public void SetVerticalOffset('])
review(life,'탭 작업 등록·취소·해제의 소유 경계','소유 자원과 비동기 작업을 탭 수명에 등록한다. 동기 완료 또는 재진입에도 누락되지 않도록 실행 전에 작업을 추적하고, 종료는 동일한 Task를 반환한다. 종료 시 새 등록을 막고 협력적 취소 후 추적 작업을 기다린 뒤 자원을 역순 해제한다. 정상 취소와 실제 작업 실패를 구분하고 오류를 모아서 반환한다.', ['public void Own(', 'public Task Run(', 'public Task<TResult> Run<TResult>(', 'public Task CloseAsync()', 'private async Task FinishAsync(', 'while (_resources.Count > 0)'])
review(tabs,'공통 탭 컨트롤과 실제 Report View 팩터리','CachedTabControl을 상속한 업무용 어댑터는 등록된 세션 타입과 ViewType 계약으로 실제 View를 생성한다. 미실체화 Report와 생성된 Report를 구분하며 다른 타입은 즉시 오류로 처리한다. 공통 컨트롤의 탭 보존·선택·수명 계약과 업무 View 생성 책임을 분리한다.', ['public sealed class CachedReportTabControl : CachedTabControl','protected override FrameworkElement CreateView(', 'DeferredReportSession deferred when deferred.ViewType == typeof(DeferredReportView)', 'ReportSession report when report.ViewType == typeof(ReportView)'])
review(original,'원본 이미지 창의 소유권과 공유 저장소','Report의 이미지 저장소를 빌리되 창과 창 전용 VM은 별도 소유자가 관리한다. 새 창을 열기 전 이전 창을 닫고, 생성 실패 시 이미 만들어진 VM을 해제한다. 정상 창 소유권 등록 후 초기화하며, 서비스 종료는 공통 창 소유자에게 위임한다. 공유 이미지 저장소 자체의 수명과 구별한다.', ['private readonly OwnedChildWindow _owner', 'public void Show(', '_owner.Close();', '_owner.Show(window, model, window.DetachInput);', 'public void Dispose()'])
route=a['web78-selection'];desc='Report가 계측 ID 선택을 소유하고 정확한 변경분을 전달한다. 맵·차트·목록은 같은 Report의 상태를 투영하며, 명시적 대량 전체 해제에서는 파생 선택을 일괄 초기화한다.'
assert h.count(route['desc'])==1
h=h.replace(route['desc'],desc);route['desc']=desc
route['refs'].extend(refs([(state,'private void ClearSelection('),(delta,'public bool ClearedAllSelection'),(coord,'public void ApplyChange('),(provider,'public void ApplySelection('),(mapvm,'private void RebuildSelectionIndex('),(plot,'if (delta.ClearedAllSelection && delta.Added.Count == 0 &&')]))
for k,v in a.items():
 if v.get('source')=='web':
  for ref in v['refs']:
   lines=(assets/'code/web71'/ref['file']).read_text().splitlines();assert 1<=ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1],(k,ref)
for f,v in r.items():assert (assets/'code/web71'/f).is_file() and a[v['inspect']]['desc']==v['description'],f
for k in re.findall(r'data-inspect="([^"]+)"',h):assert k in a,k
(mms/'index.html').write_text(h);(assets/'architecture.json').write_text(json.dumps(a,ensure_ascii=False,separators=(',',':'))+'\n');(assets/'code-reviews.json').write_text(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n')
new=inv();assert old.keys()==new.keys();changed=sorted(k for k in old if old[k]!=new[k]);assert changed==['mms/assets/architecture.json','mms/assets/code-reviews.json','mms/index.html'];assert (root/'mms110.zip').read_bytes()==src
manifest.write_text(json.dumps(new,ensure_ascii=False,indent=2)+'\n');report={'changed':changed,'source_sha256':sha(src),'site_files':len(new),'reviews':len(r),'new_reviews':added,'web_refs':sum(len(v.get('refs',[])) for v in a.values() if v.get('source')=='web'),'after':{k:new[k] for k in changed}}
(root/'review-r20-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False))
