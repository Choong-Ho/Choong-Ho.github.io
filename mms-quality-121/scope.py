from pathlib import Path
import json,re,time
from playwright.sync_api import sync_playwright
D=Path('/tmp/mms121-scope');D.mkdir(exist_ok=True)
result={'checks':[],'errors':[],'snapshots':{},'complete':False}
guid=r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}'
try:
 with sync_playwright() as p:
  b=p.chromium.launch()
  page=b.new_page(viewport={'width':1440,'height':1100})
  page.on('pageerror',lambda e:result['errors'].append(str(e)))
  page.on('console',lambda m:result['errors'].append(m.text) if m.type=='error' else None)
  page.goto('http://127.0.0.1:8766/mms/#lab-page',wait_until='domcontentloaded')
  page.get_by_text('실행 중 · 분석 준비 완료',exact=True).wait_for(timeout=120000)
  f=page.frame_locator('#wasm-host iframe')
  def loc(s):return f.get_by_text(s,exact=True).filter(visible=True).first
  def click(s):loc(s).click()
  def observe(name):
   return f.locator('body').evaluate("""async(e,name)=>{const ex=await getDotnetRuntime(0).getAssemblyExports('MmsWebLab.Browser.dll');return ex.MmsWebLab.Browser.RuntimeDiagnostics[name]()}""",name)
  def snap(key,expected,tree_has=None):
   metrics=f.get_by_text(re.compile(r'^탭 수명 \| 열린'),exact=False).filter(visible=True).first
   tree=f.get_by_text(re.compile(r'^Workspace \| AnalysisWorkspaceViewModel \| GUID='),exact=False).filter(visible=True).first
   for _ in range(200):
    m=metrics.inner_text()
    t=tree.inner_text()
    nums=[int(x) for x in re.findall(r'\b\d+\b',m)]
    if nums==expected and (tree_has is None or tree_has in t):
     result['snapshots'][key]={'metrics':m,'objects':t,'values':nums}
     return t
    page.wait_for_timeout(100)
   raise AssertionError((key,nums,expected,m,t))
  def ids(t,label):
   line=next(x for x in t.splitlines() if label in x)
   pairs=re.findall(r'(?:Parent)?GUID=('+guid+r')',line)
   assert pairs,line
   return pairs
  def identity(t):
   ws=ids(t,'Workspace |')[0]
   rep=ids(t,'소유 Report | ReportSession')
   assert rep[1]==ws
   nodes=[]
   for label in ['Wafer 모듈','Die 모듈','Chart 모듈','Detail 모듈','Thumbnail 모듈']:
    n=ids(t,label);assert n[1]==rep[0],(label,n,rep)
    nodes.append(n[0])
   thumb=nodes[-1]
   groups=[x for x in t.splitlines() if '└─ Job ' in x]
   assert groups
   for g in groups:
    a=re.findall(r'(?:Parent)?GUID=('+guid+r')',g)
    assert a[1]==thumb,g
    nodes.append(a[0])
   assert len(set(nodes+[rep[0],ws]))==len(nodes)+2
   return rep[0],nodes
  click('분석 Report')
  observe('BeginLifetimeObservation')
  click('객체 관계 및 수명 보기')
  click('전체 GUID 보기')
  snap('empty',[0,0,0,0,0,0,0,0,0,0,0,0,0])
  click('Report 추가');click('Report 추가')
  snap('lazy',[2,2,0,0,0,0,0,0,0,0,0,0,0],'헤더만 등록됨')
  result['checks'].append('two headers, zero sessions/views/reports/subscriptions')
  click('Report-1')
  loc('분석 갱신 완료').wait_for(timeout=90000)
  # Subscription counts are actual, not assumed fixed. Read and compare across sessions.
  metrics=f.get_by_text(re.compile(r'^탭 수명 \| 열린'),exact=False).filter(visible=True).first
  for _ in range(200):
   vals=[int(x) for x in re.findall(r'\b\d+\b',metrics.inner_text())]
   if len(vals)==13 and vals[-2]==1 and vals[-1]>0:break
   page.wait_for_timeout(100)
  else:raise AssertionError(vals)
  subs=vals[-1]
  t1=snap('first',[2,2,0,1,1,0,0,0,1,1,0,1,subs],'Thumbnail 모듈')
  id1,n1=identity(t1)
  result['checks'].append('actual Report/module/Job identity and scope')
  click('Report-2')
  loc('분석 갱신 완료').wait_for(timeout=90000)
  t2=snap('second',[2,2,0,2,2,0,0,0,2,2,0,2,subs*2],'Thumbnail 모듈')
  # The tree includes both roots; only selected root has expanded module rows.
  rep2=ids(t2.split('탭 Report-2')[1],'소유 Report | ReportSession')
  assert id1!=rep2[0]
  assert ids(t2,'Wafer 모듈')[1]==rep2[0]
  result['checks'].append('second report independent scope')
  click('Report-1')
  t3=snap('return',[2,2,0,2,2,1,0,0,2,2,0,2,subs*2],'Thumbnail 모듈')
  assert identity(t3)==(id1,n1)
  click('재사용')
  snap('reuse',[2,2,0,2,2,2,0,0,2,2,0,2,subs*2])
  result['checks'].append('revisit/reopen keeps GUID, two sessions and two cached views')
  page.screenshot(path=str(D/'scope1440-full.png'),full_page=True)
  click('짧은 GUID 보기')
  compact=snap('compact',[2,2,0,2,2,2,0,0,2,2,0,2,subs*2])
  assert id1[:8] in compact and id1 not in compact
  assert not re.search(guid,compact)
  result['checks'].append('compact GUID prefix matches full actual identity')
  page.screenshot(path=str(D/'scope1440.png'),full_page=True)
  page.set_viewport_size({'width':1050,'height':1000})
  page.wait_for_timeout(500)
  page.screenshot(path=str(D/'scope1050.png'),full_page=True)
  click('전체 GUID 보기')
  click('선택 탭 닫기')
  t4=snap('close1',[1,2,1,1,2,2,1,0,1,2,1,1,subs],'탭 Report-2')
  assert id1 not in t4
  click('전체 닫기')
  snap('closed',[0,2,2,0,2,2,2,0,0,2,2,0,0],'등록된 분석 탭 없음')
  result['checks'].append('two successful closes, no tab/cache/report/bus ownership remains')
  click('객체 관계 및 수명 숨기기')
  assert not f.get_by_text(re.compile(r'^탭 수명 \| 열린')).filter(visible=True).count()
  click('객체 관계 및 수명 보기')
  click('전체 GUID 보기')
  snap('reopen-inspector',[0,2,2,0,2,2,2,0,0,2,2,0,0])
  # Independent existing weak-reference observation: no retained live report/session.
  page.wait_for_timeout(500)
  raw=observe('LifetimeSnapshot')
  result['lifetime']=raw
  for kind,created,alive in (s.split(':') for s in raw.split(';') if s):
   assert int(alive)==0,(kind,created,alive)
  result['checks'].append('closed inspector does not retain tracked sessions')
  assert not result['errors'],result['errors']
  result['complete']=True
  b.close()
finally:
 (D/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
 print('SCOPE121',json.dumps(result,ensure_ascii=False),flush=True)
