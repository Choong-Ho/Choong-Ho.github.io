"""Correct concrete r20 readability regression. Input and output are independent demo only."""
from pathlib import Path
import sys,zipfile,hashlib,json,io,re
base,root,site,overlay=map(Path,sys.argv[1:5])
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None
    z.extractall(root)
    names=[n for n in z.namelist() if not n.endswith('/')]
assert len(names)==196
name='projects/Demo.Web.Visualization/DistributionPlot.cs'
p=root/name
old=p.read_text();new=old

def replace(a,b):
    global new
    assert new.count(a)==1,a
    new=new.replace(a,b)
replace('''                text.Append($"{slot + 1:D2}  Job {group.Key.Job} / G {group.Key.Group}  ·  n={group.Count:N0}  ·  μ {group.Mean:F3}  ·  3σ {group.ThreeSigma:F3}  ·  {group.Minimum:F3} ~ {group.Maximum:F3}  ·  선택 {_groupSelectedCounts[slot]:N0}");''','''                text.Append($"{slot + 1:D2}  Job {group.Key.Job} / G {group.Key.Group}  ·  n={group.Count:N0}")
                    .Append($"  ·  μ {group.Mean:F3}  ·  3σ {group.ThreeSigma:F3}")
                    .Append($"  ·  {group.Minimum:F3} ~ {group.Maximum:F3}  ·  선택 {_groupSelectedCounts[slot]:N0}");''')
start=old.index('        public string XAxisTitle =>');end=old.index('        private string SpatialModeHint',start)
replace(old[start:end],'''        public string XAxisTitle
        {
            get
            {
                if (IsSpatialSeries)
                {
                    return _displayMode == "Distance"
                        ? "웨이퍼 중심 거리 · 반경 비율 (R)"
                        : "웨이퍼 각도 · +Y 기준, +X 방향 증가 (°)";
                }

                if (IsGroupSeries)
                {
                    int maximumCount = _index.GroupSeries.MaximumCount;
                    return maximumCount == 0
                        ? "그룹 내 계측 순서 · 계측값 없음"
                        : $"그룹 내 계측 순서 · 1 ~ {maximumCount:N0}";
                }

                if (!IsHistogram)
                {
                    return "계측 순서 →";
                }

                var histogram = _index.Histogram;
                return histogram.Count == 0
                    ? "CD · 계측값 없음"
                    : $"CD {histogram.Min:F3} ~ {histogram.Max:F3} · {histogram.BinCount}개 구간";
            }
        }

        public string ModeHint
        {
            get
            {
                if (IsSpatialSeries)
                {
                    return SpatialModeHint;
                }

                if (IsGroupSeries)
                {
                    return "Job / Group별 독립 순번 · 색상 실선: X 구간 원시 평균 · 점선: 선택한 추세 · 회녹색 점: 원시 계측 · " +
                        "그룹 집중 표시는 차트와 차트 입력만 제한하며 Report 선택 및 통계는 유지.";
                }

                if (IsGroupComparison)
                {
                    return "Job / Group별 원시 CD 평균(점)과 최소~최대(수직선). " +
                        "하단 보라색: 선택 비율. 그룹 열 클릭·영역·Ctrl 선택.";
                }

                if (IsHistogram)
                {
                    return "동일 폭 CD 구간의 빈도 · 보라색: 선택 건수 · 막대 / 영역 / Ctrl 선택";
                }

                return "선·계단·막대: X 구간의 원시 CD 평균 · 점과 영역 선택: 원래 계측 ID 기준 · 갈색: 선형 추세";
            }
        }

''')
replace('''                Console.WriteLine(FormattableString.Invariant($"MMS_CHART_MODE {value} {System.Diagnostics.Stopwatch.GetElapsedTime(begin, renderStart).TotalMilliseconds:F3} {System.Diagnostics.Stopwatch.GetElapsedTime(renderStart, renderEnd).TotalMilliseconds:F3} {System.Diagnostics.Stopwatch.GetElapsedTime(renderEnd, selectionEnd).TotalMilliseconds:F3} {elapsed:F3}"));''','''                double stateMs = System.Diagnostics.Stopwatch.GetElapsedTime(begin, renderStart).TotalMilliseconds;
                double renderMs = System.Diagnostics.Stopwatch.GetElapsedTime(renderStart, renderEnd).TotalMilliseconds;
                double selectionMs = System.Diagnostics.Stopwatch.GetElapsedTime(renderEnd, selectionEnd).TotalMilliseconds;
                Console.WriteLine(FormattableString.Invariant(
                    $"MMS_CHART_MODE {value} {stateMs:F3} {renderMs:F3} {selectionMs:F3} {elapsed:F3}"));''')
assert all(len(l)<=220 for l in new.splitlines())
p.write_text(new)
a=site/'mms/assets';arch=json.loads((a/'architecture.json').read_text());count=0
for k,v in arch.items():
    if v.get('source')!='web':continue
    for r in v['refs']:
        f=r['file'];before=(a/'code/web71'/f).read_text().splitlines()
        assert r['anchor'] in before[r['line']-1],r
        after=(root/'projects'/f).read_text().splitlines()
        if f==name.removeprefix('projects/'):
            hits=[i+1 for i,l in enumerate(after) if r['anchor'] in l]
            assert len(hits)==1,(k,r,hits)
            r['line']=hits[0]
        assert r['anchor'] in after[r['line']-1],r
        count+=1
assert count==403
with zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as z:
    for n in names:z.writestr(n,(root/n).read_bytes())
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json','mms/assets/code-reviews.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(arch,ensure_ascii=False,indent=2))
report={'changed':[name],'references':count,'before_over_220':sum(len(l)>220 for l in old.splitlines()),'after_over_220':sum(len(l)>220 for l in new.splitlines())}
(root.parent/'quality-r21-audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
