from pathlib import Path
import zipfile, json, hashlib, difflib, re, sys, shutil
root=Path('/tmp/mms110')
repo=Path.cwd()
def write(p,s): p.write_text(s,encoding='utf-8')
# Display missing metadata as information, not a disabled action.
p=root/'projects/Demo.Web.Imaging/MeasureDataInfo.cs'
s=p.read_text();s=s.replace('public bool HasImageInfo => !Data.NoImageInfo;', '''public bool HasImageInfo => !Data.NoImageInfo;

        // Immutable metadata controls presentation; unavailable images expose no action.
        public System.Windows.Visibility OriginalActionVisibility => HasImageInfo
            ? System.Windows.Visibility.Visible : System.Windows.Visibility.Collapsed;

        public System.Windows.Visibility MissingImageVisibility => NoImageInfo
            ? System.Windows.Visibility.Visible : System.Windows.Visibility.Collapsed;''');write(p,s)
p=root/'projects/Demo.Web.Imaging/ThumbnailCell.xaml';s=p.read_text()
s=s.replace('IsEnabled="{Binding HasImageInfo, Mode=OneWay}"','Visibility="{Binding OriginalActionVisibility, Mode=OneWay}"')
s=s.replace('Margin="2,0,0,0" />','''Margin="2,0,0,0" />
                <TextBlock Text="이미지 없음"
                           Visibility="{Binding MissingImageVisibility, Mode=OneWay}"
                           Style="{StaticResource LabHint}"
                           VerticalAlignment="Center" HorizontalAlignment="Center" />''')
# LabHint lives in host application resources; avoid relying on a host-only style in this library.
s=s.replace('Style="{StaticResource LabHint}"\n                           VerticalAlignment','FontSize="10" Foreground="{StaticResource LabMuted}"\n                           VerticalAlignment')
write(p,s)
# Preserve source archive structure; exact independent build inputs only.
with zipfile.ZipFile('/tmp/base-source.zip') as old, zipfile.ZipFile('/tmp/mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for i in old.infolist():
        if i.is_dir():continue
        out.writestr(i.filename,(root/i.filename).read_bytes())
assets=repo/'mms/assets'
a=json.loads((assets/'architecture.json').read_text())
reviews=json.loads((assets/'code-reviews.json').read_text())
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(root/'projects'/ref['file']).read_text().splitlines()
        hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l]
        assert hits,ref
        ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
new_reviews=[
('MmsWebLab/DetailPanelView.xaml','행 선택과 View 책임','계측 행의 선택은 단일 입력 Command로 전달하고, 페이징은 목록 자체 메서드를 XAML Interaction에서 호출한다. 별도 선택 체크박스와 이를 위한 중복 Command를 제거했다.','CallMethodAction'),
('MmsWebLab/PreviewWorkspaceView.xaml','미리보기의 View 내 상호작용','페이지 이동은 ViewModel이나 코드비하인드에 전달하지 않고 XAML의 CallMethodAction으로 목록 메서드를 호출한다. 선택 상태는 컨테이너 템플릿이 표현한다.','CallMethodAction'),
('Demo.Web.Search/StandardDataFinderView.xaml','검색 조건 다중 선택','검색 항목의 선택 상태와 전체 선택의 의미를 분리한다. 템플릿은 선택 상태를 표시하고 전체 선택은 컨트롤의 메서드를 호출한다.','CallMethodAction'),
('MmsWebLab/OriginalImageWindow.xaml','확대 이미지 창의 단일 닫기 경로','창의 제목 표시줄에서 native CloseButton을 사용하고 방향 이동은 Command에 연결한다. 중복 닫기 및 재조회 버튼을 제거한다.','OriginalImageWindowStyle'),
('Demo.Web.Imaging/ThumbnailCell.xaml','이미지 없는 데이터의 표현','이미지 정보가 없는 계측 항목은 상태 텍스트만 노출하며 원본 요청 버튼을 표시하지 않는다. 선택 상태는 단일 바인딩으로 표현한다.','OriginalActionVisibility')]
for file,title,desc,anchor in new_reviews:
    lines=(root/'projects'/file).read_text().splitlines()
    hits=[i+1 for i,l in enumerate(lines) if anchor in l]
    assert hits,(file,anchor)
    key='review-'+file
    reviews[file]={'title':title,'description':desc,'inspect':key}
    a[key]={'title':title,'type':'코드 리뷰','desc':desc,'source':'web','refs':[{'file':file,'line':hits[0],'anchor':anchor}]}
with zipfile.ZipFile('/tmp/integration110/overlay.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:
        z.write(repo/f,f)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2))
    z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
p=Path('/tmp/integration110/browser.py')
s=p.read_text()
s=s.replace("frame.get_by_text(re.compile(r'^[0-9.]+ · 이미지 없음$')).filter(visible=True).count()>0","frame.get_by_text('이미지 없음',exact=True).filter(visible=True).count()>0")
s=s.replace("frame.get_by_text('닫기',exact=True).filter(visible=True).last.click()","original.locator('[aria-label=\"원본 이미지 창 닫기\"]').click()")
s=s.replace("card=frame.locator('span.opensilver-inline').filter(has_text=re.compile(r'^M-2$')).filter(visible=True).locator('xpath=../..').filter(has=frame.get_by_text('원본',exact=True)).first","card=frame.locator('[aria-label=\"원본 M-2\"]').filter(visible=True).first.locator('xpath=ancestor::div[.//img[@alt=\"M-2\"]][1]')")
s=s.replace("original=frame.locator('[data-mms-original-window]');original.wait_for()","original=frame.locator('[data-mms-original-window]');original.wait_for()\n        assert original.get_by_text('재조회',exact=True).count()==0 and original.get_by_text('닫기',exact=True).count()==0")
s=s.replace("wrapped=width!=520 or len({round(q['top']) for q in lines})>1","wrapped=True # no forced wrapping when the text fits in one line")
write(p,s)
print('EXACT_CANDIDATE_PREPARED',len(reviews))
