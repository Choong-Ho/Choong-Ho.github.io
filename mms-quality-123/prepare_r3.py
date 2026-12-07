from pathlib import Path
import sys, zipfile, hashlib, json, re, xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None; z.extractall(root)
p=root/'projects';changed=[]
def edit(rel,replacements):
    f=p/rel; s=f.read_text()
    for a,b in replacements:
        assert s.count(a)==1,(rel,a,s.count(a));s=s.replace(a,b,1)
    f.write_text(s);changed.append(rel)
    if f.suffix=='.xaml':ET.fromstring(s)
edit('Demo.Web.Controls/PagedListBox.cs',[
    ('public sealed class PagedListBox : ListBox','public class PagedListBox : ListBox'),
    ('        #region Constructors','''        #region DependencyProperties
        public static readonly DependencyProperty CanPreviousPageProperty = DependencyProperty.Register(
            nameof(CanPreviousPage), typeof(bool), typeof(PagedListBox), new PropertyMetadata(false));

        public bool CanPreviousPage
        {
            get => (bool)GetValue(CanPreviousPageProperty);
            private set => SetValue(CanPreviousPageProperty, value);
        }

        public static readonly DependencyProperty CanNextPageProperty = DependencyProperty.Register(
            nameof(CanNextPage), typeof(bool), typeof(PagedListBox), new PropertyMetadata(false));

        public bool CanNextPage
        {
            get => (bool)GetValue(CanNextPageProperty);
            private set => SetValue(CanNextPageProperty, value);
        }
        #endregion
        #region Properties
        // 수평 썸네일은 자신의 탐색 템플릿을 사용하므로 수직 페이지 이벤트에 연결하지 않는다.
        private bool UsesVerticalPaging => ScrollViewer.GetVerticalScrollBarVisibility(this) != ScrollBarVisibility.Disabled;
        #endregion
        #region Constructors'''),
    ('public void PreviousPage() => GetViewer()?.PageUp();','''public void PreviousPage()
        {
            if (CanPreviousPage) GetViewer()?.PageUp();
        }'''),
    ('public void NextPage() => GetViewer()?.PageDown();','''public void NextPage()
        {
            if (CanNextPage) GetViewer()?.PageDown();
        }'''),
    ('if (!_loaded || _viewer != null)','if (!_loaded || _viewer != null || !UsesVerticalPaging)'),
    ('                _viewer.ScrollChanged += OnScrollChanged;','                _viewer.ScrollChanged += OnScrollChanged;\n                UpdatePageAvailability();'),
    ('                _viewer = null;\n            }\n        }','''                _viewer = null;
            }
            UpdatePageAvailability();
        }

        private void UpdatePageAvailability()
        {
            var viewer = _viewer;
            // 실제 스크롤 extent와 offset이 유일한 상태 근거다. ViewModel에 복사하지 않는다.
            bool previous = viewer != null && viewer.ViewportHeight > 0 && viewer.VerticalOffset > 0.01;
            bool next = viewer != null && viewer.ViewportHeight > 0 && viewer.VerticalOffset + 0.01 < viewer.ScrollableHeight;
            if (CanPreviousPage != previous) CanPreviousPage = previous;
            if (CanNextPage != next) CanNextPage = next;
        }'''),
    ('            _restorePending = true;','            if (!UsesVerticalPaging) return;\n            _restorePending = true;'),
    ('                _offset = _viewer.VerticalOffset;\n            }','                _offset = _viewer.VerticalOffset;\n            }\n            UpdatePageAvailability();'),
    ('            viewer.ScrollToVerticalOffset(Math.Min(_offset, viewer.ScrollableHeight));','            viewer.ScrollToVerticalOffset(Math.Min(_offset, viewer.ScrollableHeight));\n            UpdatePageAvailability();')])
edit('Demo.Web.Controls/ImageListBox.cs',[
    ('using System.Windows.Controls;\n',''),('using System.Windows.Media;\n',''),('public class ImageListBox : ListBox','public class ImageListBox : PagedListBox'),
    ('''        #region Constructors
        public ImageListBox()
        {
            DefaultStyleKey = typeof(ListBox);
        }

        #endregion
''',''),
    ('''        // View 내 탐색은 컨트롤의 기능이다. ViewModel의 상태나 명령을 추가하지 않는다.
        public void PageUp() => FindPanel(this)?.PageUp();

        public void PageDown() => FindPanel(this)?.PageDown();

        private static VirtualizingWrapPanel FindPanel(DependencyObject root)
        {
            if (root is VirtualizingWrapPanel panel)
            {
                return panel;
            }

            int count = VisualTreeHelper.GetChildrenCount(root);
            for (int i = 0; i < count; i++)
            {
                var found = FindPanel(VisualTreeHelper.GetChild(root, i));
                if (found != null)
                {
                    return found;
                }
            }

            return null;
        }

''','')])
edit('MmsWebLab/PreviewWorkspaceView.xaml',[
    ('Margin="8,0" IsEnabled="{Binding HasItems, ElementName=PreviewList, Mode=OneWay}"','Margin="0,0,6,0" a11y:BrowserAccessibility.Name="CDU 이전 페이지" IsEnabled="{Binding CanPreviousPage, ElementName=PreviewList, Mode=OneWay}"'),
    ('Content="다음 페이지" IsEnabled="{Binding HasItems, ElementName=PreviewList, Mode=OneWay}"','Content="다음 페이지" a11y:BrowserAccessibility.Name="CDU 다음 페이지" IsEnabled="{Binding CanNextPage, ElementName=PreviewList, Mode=OneWay}"'),
    ('TargetObject="{Binding ElementName=PreviewList}" MethodName="PageUp"','TargetObject="{Binding ElementName=PreviewList, Mode=OneWay}" MethodName="PreviousPage"'),
    ('TargetObject="{Binding ElementName=PreviewList}" MethodName="PageDown"','TargetObject="{Binding ElementName=PreviewList, Mode=OneWay}" MethodName="NextPage"')])
edit('MmsWebLab/PreviewWorkspaceView.xaml.cs',[
    ('nameof(ImageListBox.PageUp), typeof(ImageListBox)','nameof(PagedListBox.PreviousPage), typeof(PagedListBox)'),
    ('nameof(ImageListBox.PageDown), typeof(ImageListBox)','nameof(PagedListBox.NextPage), typeof(PagedListBox)')])
edit('MmsWebLab/DetailPanelView.xaml',[
    ('Content="이전 페이지" MinWidth="84"','Content="이전 페이지" MinWidth="84" a11y:BrowserAccessibility.Name="계측 목록 이전 페이지" IsEnabled="{Binding CanPreviousPage, ElementName=Details, Mode=OneWay}"'),
    ('Content="다음 페이지" MinWidth="84"','Content="다음 페이지" MinWidth="84" a11y:BrowserAccessibility.Name="계측 목록 다음 페이지" IsEnabled="{Binding CanNextPage, ElementName=Details, Mode=OneWay}"'),
    ('TargetObject="{Binding ElementName=Details}" MethodName="PreviousPage"','TargetObject="{Binding ElementName=Details, Mode=OneWay}" MethodName="PreviousPage"'),
    ('TargetObject="{Binding ElementName=Details}" MethodName="NextPage"','TargetObject="{Binding ElementName=Details, Mode=OneWay}" MethodName="NextPage"')])
edit('Demo.Web.Search/StandardDataFinderView.xaml',[
    ('TargetObject="{Binding ElementName=OptionsList}"','TargetObject="{Binding ElementName=OptionsList, Mode=OneWay}"')])
edit('MmsWebLab/AnalysisWorkspaceViewModel.cs',[
    ('        public int[] Counts','        public bool HasReports => Workspace.Items.Count != 0;\n\n        public int[] Counts'),
    ('CreateCommand(() => MoveTab(-1));','CreateCommand(() => MoveTab(-1), ObserveAvailability(nameof(ReportStatus), () => CanMoveTab(-1)));'),
    ('CreateCommand(() => MoveTab(1));','CreateCommand(() => MoveTab(1), ObserveAvailability(nameof(ReportStatus), () => CanMoveTab(1)));'),
    ('CreateCommand(Reopen);','CreateCommand(Reopen, ObserveAvailability(nameof(ReportStatus), () => Workspace.Selected != null));'),
    ('CreateAsyncCommand(() => RunAsync(() => Workspace.Selected == null ? Task.CompletedTask : Workspace.CloseAsync(Workspace.Selected.Key)));','CreateAsyncCommand(() => RunAsync(() => Workspace.Selected == null ? Task.CompletedTask : Workspace.CloseAsync(Workspace.Selected.Key)),\n            ObserveAvailability(nameof(ReportStatus), () => Workspace.Selected is { IsPinned: false }));'),
    ('CreateAsyncCommand(() => RunAsync(() => Workspace.Selected == null ? Task.CompletedTask : Workspace.CloseOthersAsync(Workspace.Selected.Key)));','CreateAsyncCommand(() => RunAsync(() => Workspace.Selected == null ? Task.CompletedTask : Workspace.CloseOthersAsync(Workspace.Selected.Key)),\n            ObserveAvailability(nameof(ReportStatus), () => Workspace.Selected != null && Workspace.Items.Any(entry => !entry.IsPinned && !ReferenceEquals(entry, Workspace.Selected))));'),
    ('CreateAsyncCommand(() => RunAsync(Workspace.CloseAllAsync));','CreateAsyncCommand(() => RunAsync(Workspace.CloseAllAsync),\n            ObserveAvailability(nameof(ReportStatus), () => Workspace.Items.Any(entry => !entry.IsPinned)));'),
    ('            () => OnPropertyChanged(nameof(ReportStatus)),','            () => OnPropertyChanged(nameof(ReportStatus)),\n            () => OnPropertyChanged(nameof(HasReports)),'),
    ('        private void MoveTab(int offset)','''        private bool CanMoveTab(int offset)
        {
            var selected = Workspace.Selected;
            if (selected == null) return false;
            int target = Workspace.Items.IndexOf(selected) + offset;
            return target >= 0 && target < Workspace.Items.Count;
        }

        private void MoveTab(int offset)'''),
    ('                Workspace.Move(selected.Key, target);','                Workspace.Move(selected.Key, target);\n                NotifyReportPresentation();')])
edit('MmsWebLab/MainPage.xaml',[
    ('Width="166" MaxDropDownHeight="180" a11y:BrowserAccessibility.Name="Report 탭 이동"','Width="166" MaxDropDownHeight="180" IsEnabled="{Binding HasReports, Mode=OneWay}" a11y:BrowserAccessibility.Name="Report 탭 이동"'),
    *[(f'Content="{label}" Command=',f'Content="{label}" a11y:BrowserAccessibility.Name="{label}" Command=') for label in ('재사용','선택 탭 닫기','다른 탭 닫기','전체 닫기')]])
edit('Demo.Web.Foundation/LifetimeViewModel.cs',[
    ('using System.Reactive;','using System.Reactive;\nusing System.ComponentModel;\nusing System.Reactive.Linq;'),
    ('        private void EnsureActive()','''        // 기존 상태 통지를 Command 실행 가능 조건으로 사용한다.
        // 중복 상태 저장 없이 조건 변경만 통지하며 구독 수명은 등록한 Command에 속한다.
        protected IObservable<bool> ObserveAvailability(string propertyName, Func<bool> predicate) =>
            Observable.FromEventPattern<PropertyChangedEventHandler, PropertyChangedEventArgs>(
                handler => PropertyChanged += handler, handler => PropertyChanged -= handler)
                .Where(change => change.EventArgs.PropertyName == propertyName)
                .Select(_ => predicate())
                .StartWith(predicate())
                .DistinctUntilChanged();

        private void EnsureActive()''')])
edit('MmsWebLab/ReportSession.cs',[
    ('CreateCommand(ConfirmExclude);','CreateCommand(ConfirmExclude, ObserveAvailability(nameof(Status), () => !_closed && _state.SelectionCount > 0));'),
    ('CreateCommand(_state.Restore);','CreateCommand(_state.Restore, ObserveAvailability(nameof(Status), () => !_closed && _state.ExclusionCount > 0));'),
    ('CreateCommand(ResetFilter);','CreateCommand(ResetFilter, ObserveAvailability(nameof(Status), () => !_closed && (_state.Lot.HasValue || _state.Die.HasValue)));')])
edit('MmsWebLab/ReportView.xaml',[
    ('Content="필터 초기화"','Content="필터 초기화" a11y:BrowserAccessibility.Name="필터 초기화"'),
    ('Content="제외" Command=','Content="제외" a11y:BrowserAccessibility.Name="제외" Command='),
    ('Content="복원"','Content="복원" a11y:BrowserAccessibility.Name="복원"')])
# Preserve exact source paths, mirrors and review anchors.
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines();hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
for file,title,desc,anchor in [
    ('Demo.Web.Controls/PagedListBox.cs','목록 탐색과 View 상태','실제 ScrollViewer의 extent·offset을 이용해 이동 가능 여부를 제공한다. 상세 목록과 CDU 미리보기가 같은 스크롤 제어를 계승하고, 수평 썸네일은 수직 페이지 이벤트에 연결하지 않는다. ViewModel의 별도 페이지 상태와 반복적인 시각 트리 탐색을 제거했다.','private void UpdatePageAvailability()'),
    ('MmsWebLab/AnalysisWorkspaceViewModel.cs','Report 동작과 Command 실행 조건','실제 Workspace의 선택·탭 순서·종료 가능 여부로 ReactiveCommand의 CanExecute를 계산한다. 상태 통지를 재사용하고 기존 Command 소유권에 구독을 연결한다. 빈 상태에서 무의미한 닫기·재사용·순서 이동을 제공하지 않는다.','private bool CanMoveTab(int offset)')]:
    lines=(p/file).read_text().splitlines();line=next(i+1 for i,l in enumerate(lines) if anchor in l)
    key='review-'+file
    reviews[file]={'title':title,'description':desc,'inspect':key}
    a[key]={'title':title,'type':'코드 리뷰','desc':desc,'source':'web','refs':[{'file':file,'line':line,'anchor':anchor}]}
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:
        z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2))
    z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R3_PRODUCT_FILES',changed,flush=True)
