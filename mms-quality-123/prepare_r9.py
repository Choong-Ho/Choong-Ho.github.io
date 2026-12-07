from pathlib import Path
import sys, zipfile, json, xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[];added=[]
def edit(rel, replacements):
    f=p/rel;s=f.read_text()
    for a,b in replacements:
        assert s.count(a)==1,(rel,a,s.count(a));s=s.replace(a,b,1)
    f.write_text(s);changed.append(rel)
    if f.suffix in ('.xaml','.csproj'):ET.fromstring(s)
rel='Demo.Web.Foundation/PointerGestureBehavior.cs'
(p/rel).write_text('''using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interactivity;
using System.Windows.Media;
using IndependentDemo.Core;

namespace MmsWebLab
{
    public enum PointerGestureStart { Ignore, Handled, Capture }

    // The host interprets coordinates and modifiers. The behavior alone owns mouse capture.
    public interface IPointerGestureTarget
    {
        PointerGestureStart BeginGesture(Point position, ModifierKeys modifiers, int clickCount);
        void MoveGesture(Point position);
        void CompleteGesture(Point position);
        void CancelGesture();
    }

    public interface IPointerWheelTarget
    {
        bool WheelGesture(Point position, ModifierKeys modifiers, int delta);
    }

    public sealed class PointerGestureBehavior : Behavior<FrameworkElement>
    {
        private IPointerGestureTarget _active;
        private bool _listening;

        public PointerGestureBehavior() => VisualLifetimeProbe.Track("PointerGestureBehavior", this);

        protected override void OnAttached()
        {
            base.OnAttached();
            AssociatedObject.Loaded += OnLoaded;
            AssociatedObject.Unloaded += OnUnloaded;
            if (AssociatedObject.IsLoaded) StartListening();
        }

        protected override void OnDetaching()
        {
            StopListening();
            AssociatedObject.Loaded -= OnLoaded;
            AssociatedObject.Unloaded -= OnUnloaded;
            base.OnDetaching();
        }

        private void OnLoaded(object sender, RoutedEventArgs e) => StartListening();
        private void OnUnloaded(object sender, RoutedEventArgs e) => StopListening();

        private void StartListening()
        {
            if (_listening) return;
            _listening = true;
            AssociatedObject.MouseLeftButtonDown += OnPress;
            AssociatedObject.MouseMove += OnMove;
            AssociatedObject.MouseLeftButtonUp += OnRelease;
            AssociatedObject.LostMouseCapture += OnCaptureLost;
            AssociatedObject.SizeChanged += OnSizeChanged;
            AssociatedObject.MouseWheel += OnWheel;
        }

        private void StopListening()
        {
            if (!_listening) return;
            _listening = false;
            var element = AssociatedObject;
            // Unsubscribe first: ReleaseMouseCapture can synchronously raise LostMouseCapture.
            element.MouseLeftButtonDown -= OnPress;
            element.MouseMove -= OnMove;
            element.MouseLeftButtonUp -= OnRelease;
            element.LostMouseCapture -= OnCaptureLost;
            element.SizeChanged -= OnSizeChanged;
            element.MouseWheel -= OnWheel;
            CancelCore(true);
        }

        private T FindHost<T>() where T : class
        {
            // Do not retain a View after a cached tab unloads. Resolve only on a new input.
            DependencyObject current = AssociatedObject;
            while (current != null)
            {
                if (current is T host) return host;
                current = VisualTreeHelper.GetParent(current);
            }
            return null;
        }

        private void OnPress(object sender, MouseButtonEventArgs e)
        {
            CancelCore(true);
            var host = FindHost<IPointerGestureTarget>();
            if (host == null) return;
            var disposition = host.BeginGesture(e.GetPosition(AssociatedObject), Keyboard.Modifiers, e.ClickCount);
            if (disposition == PointerGestureStart.Ignore) return;
            e.Handled = true;
            if (disposition != PointerGestureStart.Capture) return;
            if (AssociatedObject.CaptureMouse()) _active = host;
            else host.CancelGesture();
        }

        private void OnMove(object sender, MouseEventArgs e) => _active?.MoveGesture(e.GetPosition(AssociatedObject));

        private void OnRelease(object sender, MouseButtonEventArgs e)
        {
            var host = _active;
            if (host == null) return;
            var end = e.GetPosition(AssociatedObject);
            e.Handled = true;
            // Drop ownership before release/command execution. Reentrant updates cannot commit twice.
            CancelCore(true);
            host.CompleteGesture(end);
        }

        private void OnCaptureLost(object sender, MouseEventArgs e) => CancelCore(false);
        private void OnSizeChanged(object sender, SizeChangedEventArgs e) => CancelCore(true);
        private void OnWheel(object sender, MouseWheelEventArgs e)
        {
            if (FindHost<IPointerWheelTarget>()?.WheelGesture(e.GetPosition(AssociatedObject), Keyboard.Modifiers, e.Delta) == true)
                e.Handled = true;
        }

        private void CancelCore(bool release)
        {
            var host = _active;
            _active = null;
            if (host == null) return;
            try { if (release) AssociatedObject.ReleaseMouseCapture(); }
            finally { host.CancelGesture(); }
        }

        // Model replacement, camera reset and View unload share the same cancel path.
        public static void Cancel(FrameworkElement element)
        {
            if (element == null) return;
            foreach (var behavior in Interaction.GetBehaviors(element))
                if (behavior is PointerGestureBehavior gesture) gesture.CancelCore(true);
        }

        public static void ShowRegion(Border region, Point start, Point end)
        {
            Canvas.SetLeft(region, Math.Min(start.X, end.X));
            Canvas.SetTop(region, Math.Min(start.Y, end.Y));
            region.Width = Math.Abs(end.X - start.X);
            region.Height = Math.Abs(end.Y - start.Y);
            region.Visibility = Visibility.Visible;
        }
    }
}
''',encoding='utf-8');added.append(rel)
edit('Demo.Web.Foundation/Demo.Web.Foundation.csproj',[('    <Compile Include="RasterSurface.cs" />','    <Compile Include="RasterSurface.cs" />\n    <Compile Include="PointerGestureBehavior.cs" />')])
edit('Demo.Web.Visualization/MapView.xaml',[(
'''            MouseLeftButtonDown="BeginInput"
            MouseLeftButtonUp="EndInput"
            MouseMove="ContinueInput"
            MouseWheel="Wheel"
''','            a11y:BrowserAccessibility.Name="맵 분석 영역"\n'),('''            Margin="0,4">
            <Grid.Clip>''','''            Margin="0,4">
            <i:Interaction.Behaviors>
                <a11y:PointerGestureBehavior />
            </i:Interaction.Behaviors>
            <Grid.Clip>''')])
edit('Demo.Web.Visualization/MapView.xaml.cs',[
('public partial class MapView : UserControl','public partial class MapView : UserControl, IPointerGestureTarget, IPointerWheelTarget'),
('        private bool _dragging;\n',''),
('            Viewport.LostMouseCapture += (sender, args) => CancelInput(false);\n',''),
('''        private void CancelInput(bool releaseCapture = true)
        {
            bool captured = _dragging;
            _dragging = false;
            if (DragBox != null)
            {
                DragBox.Visibility = Visibility.Collapsed;
            }

            if (captured && releaseCapture)
            {
                Viewport.ReleaseMouseCapture();
            }
        }''','''        private void CancelInput() => PointerGestureBehavior.Cancel(Viewport);

        void IPointerGestureTarget.CancelGesture()
        {
            if (DragBox != null) DragBox.Visibility = Visibility.Collapsed;
        }'''),
('''        private void BeginInput(object sender, MouseButtonEventArgs e)
        {
            if (!_loaded || _attached == null)
            {
                return;
            }

            CancelInput();
            _start = _last = ClampPoint(e.GetPosition(Viewport));''','''        PointerGestureStart IPointerGestureTarget.BeginGesture(Point position, ModifierKeys modifiers, int clickCount)
        {
            if (!_loaded || _attached == null) return PointerGestureStart.Ignore;
            _start = _last = ClampPoint(position);'''),
('Keyboard.Modifiers.HasFlag(ModifierKeys.Shift)','modifiers.HasFlag(ModifierKeys.Shift)'),
('Keyboard.Modifiers.HasFlag(ModifierKeys.Control);','modifiers.HasFlag(ModifierKeys.Control);'),
('Keyboard.Modifiers == ModifierKeys.Control','modifiers == ModifierKeys.Control'),
('''                e.Handled = true;
                return;
            }

            if (e.ClickCount == 2''','''                return PointerGestureStart.Handled;
            }

            if (clickCount == 2'''),
('''                Execute(FocusCommand, (point.X, point.Y, Lot));
                return;
            }

            _dragging = Viewport.CaptureMouse();
            e.Handled = true;
        }''','''                Execute(FocusCommand, (point.X, point.Y, Lot));
                return PointerGestureStart.Handled;
            }

            return PointerGestureStart.Capture;
        }'''),
('''        private void ContinueInput(object sender, MouseEventArgs e)
        {
            if (!_dragging)
            {
                return;
            }

            var point = e.GetPosition(Viewport);''','''        void IPointerGestureTarget.MoveGesture(Point point)
        {'''),
('''                DragBox.Visibility = Visibility.Visible;
                Canvas.SetLeft(DragBox, Math.Min(_start.X, point.X));
                Canvas.SetTop(DragBox, Math.Min(_start.Y, point.Y));
                DragBox.Width = Math.Abs(point.X - _start.X);
                DragBox.Height = Math.Abs(point.Y - _start.Y);''','''                PointerGestureBehavior.ShowRegion(DragBox, _start, point);'''),
('''        private void EndInput(object sender, MouseButtonEventArgs e)
        {
            if (!_dragging)
            {
                return;
            }

            // 좌표를 캡처가 해제되기 전에 확보한다. 마지막 move 없이 up이 전달되는 경우도 반영한다.
            var end = e.GetPosition(Viewport);
            CancelInput();
            e.Handled = true;''','''        void IPointerGestureTarget.CompleteGesture(Point end)
        {
            // The behavior captures the final position before releasing ownership.'''),
('''        private void Wheel(object sender, MouseWheelEventArgs e)
        {
            // 일반 휠은 문서 스크롤에 맡긴다. 의도적인 Ctrl+휠만 맵 확대에 사용한다.
            if (!Keyboard.Modifiers.HasFlag(ModifierKeys.Control))
            {
                return;
            }
            Zoom(e.Delta > 0 ? 1.3 : 1 / 1.3, e.GetPosition(Viewport));
            e.Handled = true;
        }''','''        bool IPointerWheelTarget.WheelGesture(Point position, ModifierKeys modifiers, int delta)
        {
            // 일반 휠은 문서 스크롤에 맡긴다. 의도적인 Ctrl+휠만 맵 확대에 사용한다.
            if (!modifiers.HasFlag(ModifierKeys.Control)) return false;
            CancelInput();
            Zoom(delta > 0 ? 1.3 : 1 / 1.3, position);
            return true;
        }''')])
edit('MmsWebLab/ChartPanelView.xaml',[
('    x:Class="MmsWebLab.ChartPanelView"','    xmlns:i="clr-namespace:System.Windows.Interactivity;assembly=OpenSilver.Interactivity"\n    x:Class="MmsWebLab.ChartPanelView"'),
('''            MouseLeftButtonDown="Begin"
            MouseLeftButtonUp="End"
            MouseMove="Move"
''',''),
('''            Background="{StaticResource LabPanel}">
            <Image''','''            Background="{StaticResource LabPanel}">
            <i:Interaction.Behaviors>
                <a11y:PointerGestureBehavior />
            </i:Interaction.Behaviors>
            <Image''')])
edit('MmsWebLab/ChartPanelView.xaml.cs',[
('public partial class ChartPanelView : UserControl','public partial class ChartPanelView : UserControl, IPointerGestureTarget'),
('        private bool _dragging;\n',''),
('''            PlotSurface.LostMouseCapture += (sender, args) => CancelInput(false);
            PlotSurface.SizeChanged += (sender, args) => CancelInput();
''',''),
('''        private void CancelInput(bool releaseCapture = true)
        {
            bool captured = _dragging;
            _dragging = false;
            if (Region != null)
            {
                Region.Visibility = Visibility.Collapsed;
            }

            if (captured && releaseCapture)
            {
                PlotSurface.ReleaseMouseCapture();
            }
        }''','''        private void CancelInput() => PointerGestureBehavior.Cancel(PlotSurface);

        void IPointerGestureTarget.CancelGesture()
        {
            if (Region != null) Region.Visibility = Visibility.Collapsed;
        }'''),
('''        private void Begin(object sender, MouseButtonEventArgs e)
        {
            if (!_loaded || _plot == null || PlotSurface.ActualWidth <= 0 || PlotSurface.ActualHeight <= 0)
            {
                return;
            }

            CancelInput();
            _start = ClampPoint(e.GetPosition(PlotSurface));
            _toggle = Keyboard.Modifiers.HasFlag(ModifierKeys.Control);
            _dragging = PlotSurface.CaptureMouse();
            e.Handled = true;
        }''','''        PointerGestureStart IPointerGestureTarget.BeginGesture(Point position, ModifierKeys modifiers, int clickCount)
        {
            if (!_loaded || _plot == null || PlotSurface.ActualWidth <= 0 || PlotSurface.ActualHeight <= 0)
                return PointerGestureStart.Ignore;
            _start = ClampPoint(position);
            _toggle = modifiers.HasFlag(ModifierKeys.Control);
            return PointerGestureStart.Capture;
        }'''),
('''        private void Move(object sender, MouseEventArgs e)
        {
            if (!_dragging)
            {
                return;
            }

            var p = ClampPoint(e.GetPosition(PlotSurface));
            Canvas.SetLeft(Region, Math.Min(_start.X, p.X));
            Canvas.SetTop(Region, Math.Min(_start.Y, p.Y));
            Region.Width = Math.Abs(_start.X - p.X);
            Region.Height = Math.Abs(_start.Y - p.Y);
            Region.Visibility = Visibility.Visible;
        }''','''        void IPointerGestureTarget.MoveGesture(Point position) =>
            PointerGestureBehavior.ShowRegion(Region, _start, ClampPoint(position));'''),
('''        private void End(object sender, MouseButtonEventArgs e)
        {
            if (!_dragging)
            {
                return;
            }

            var p = ClampPoint(e.GetPosition(PlotSurface));
            CancelInput();
            e.Handled = true;''','''        void IPointerGestureTarget.CompleteGesture(Point position)
        {
            var p = ClampPoint(position);''')])
# List keyboard handling is part of the list control, not the Report View.
edit('Demo.Web.Controls/PagedListBox.cs',[
('using System.Windows.Media;','using System.Windows.Media;\nusing System.Windows.Input;\nusing IndependentDemo.Core;'),
('        #region DependencyProperties\n','''        #region DependencyProperties
        public static readonly DependencyProperty SelectionKeyCommandProperty = DependencyProperty.Register(
            nameof(SelectionKeyCommand), typeof(ICommand), typeof(PagedListBox), new PropertyMetadata(null));

        public ICommand SelectionKeyCommand
        {
            get => (ICommand)GetValue(SelectionKeyCommandProperty);
            set => SetValue(SelectionKeyCommandProperty, value);
        }

'''),
('        public override void OnApplyTemplate()','''        protected override void OnKeyDown(KeyEventArgs e)
        {
            ListNavigation? action = e.Key == Key.Escape ? ListNavigation.Clear :
                e.Key == Key.A && Keyboard.Modifiers.HasFlag(ModifierKeys.Control) ? ListNavigation.SelectAll : null;
            if (!e.Handled && action.HasValue && SelectionKeyCommand?.CanExecute(action.Value) == true)
            {
                e.Handled = true;
                SelectionKeyCommand.Execute(action.Value);
                return;
            }
            base.OnKeyDown(e);
        }

        public override void OnApplyTemplate()''')])
edit('MmsWebLab/DetailPanelView.xaml',[('            KeyDown="OnDetailKeyDown"','            SelectionKeyCommand="{Binding KeyInputCommand, Mode=OneWay}"')])
edit('MmsWebLab/DetailPanelView.xaml.cs',[
('using System.Windows;\nusing System.Windows.Input;\nusing System.Windows.Data;\n',''),
('''        #region Properties
        public static readonly DependencyProperty InputCommandProperty = DependencyProperty.Register(
            nameof(InputCommand), typeof(ICommand), typeof(DetailPanelView), new PropertyMetadata(null));

        public ICommand InputCommand
        {
            get => (ICommand)GetValue(InputCommandProperty);
            set => SetValue(InputCommandProperty, value);
        }
        #endregion

''',''),
('            SetBinding(InputCommandProperty, new Binding("KeyInputCommand") { Mode = BindingMode.OneWay });\n',''),
('''
        #region Methods
        private void OnDetailKeyDown(object sender, KeyEventArgs e)
        {
            ListNavigation? action = e.Key == Key.Escape ? ListNavigation.Clear :
                e.Key == Key.A && Keyboard.Modifiers.HasFlag(ModifierKeys.Control) ? ListNavigation.SelectAll : null;
            if (action.HasValue && InputCommand?.CanExecute(action.Value) == true)
            {
                e.Handled = true;
                InputCommand.Execute(action.Value);
            }
        }
        #endregion''','')])
# View-only navigation uses the existing Interaction CallMethodAction pattern; no business command wrapper.
edit('MmsWebLab/ReportView.xaml',[
('    x:Class="MmsWebLab.ReportView"','    xmlns:i="clr-namespace:System.Windows.Interactivity;assembly=OpenSilver.Interactivity"\n    xmlns:ei="clr-namespace:Microsoft.Expression.Interactivity.Core;assembly=OpenSilver.Expression.Interactions"\n    x:Class="MmsWebLab.ReportView"'),
('''                        <Button Content="썸네일 보기" Click="OnShowThumbnails" Margin="6,0" />''','''                        <Button Content="썸네일 보기" Margin="6,0">
                            <i:Interaction.Triggers>
                                <i:EventTrigger EventName="Click">
                                    <ei:CallMethodAction TargetObject="{Binding ElementName=ReportRoot, Mode=OneWay}" MethodName="ShowThumbnails"/>
                                </i:EventTrigger>
                            </i:Interaction.Triggers>
                        </Button>''')])
edit('MmsWebLab/ReportView.xaml.cs',[
('using System.Windows;','using System.Diagnostics.CodeAnalysis;\nusing System.Windows;'),
('        public ReportView()','        [DynamicDependency(nameof(ShowThumbnails), typeof(ReportView))]\n        public ReportView()'),
('private void OnShowThumbnails(object sender, RoutedEventArgs e)','public void ShowThumbnails()')])
edit('MmsWebLab/MainPage.xaml',[
('    x:Class="MmsWebLab.MainPage">','    xmlns:ei="clr-namespace:Microsoft.Expression.Interactivity.Core;assembly=OpenSilver.Expression.Interactions"\n    x:Name="MainRoot"\n    x:Class="MmsWebLab.MainPage">'),
*[('''                            <Button x:Name="'''+name+'" Content="'+label+'"\n                                    Click="On'+method+'" '+tail+' />', '''                            <Button x:Name="'''+name+'" Content="'+label+'" '+tail+'''>
                                <i:Interaction.Triggers>
                                    <i:EventTrigger EventName="Click">
                                        <ei:CallMethodAction TargetObject="{Binding ElementName=MainRoot, Mode=OneWay}" MethodName="'''+method+'''"/>
                                    </i:EventTrigger>
                                </i:Interaction.Triggers>
                            </Button>''') for name,label,method,tail in [('InspectorToggle','객체 관계 및 수명 보기','InspectorToggle','Margin="0,0,6,0"'),('InspectorRefresh','현재 계수 갱신','InspectorRefresh','Visibility="Collapsed" Margin="0,0,6,0"'),('InspectorIdentifiers','전체 GUID 보기','InspectorIdentifiers','Visibility="Collapsed"')]]])
# Names already used by x:Name fields; action method names must be distinct from generated fields.
f=p/'MmsWebLab/MainPage.xaml';s=f.read_text()
for method in ['InspectorToggle','InspectorRefresh','InspectorIdentifiers']:s=s.replace('MethodName="'+method+'"','MethodName="'+method+'Action"')
f.write_text(s)
edit('MmsWebLab/MainPage.xaml.cs',[
('using System;','using System;\nusing System.Diagnostics.CodeAnalysis;'),
('        public MainPage()','        [DynamicDependency(nameof(InspectorToggleAction), typeof(MainPage))]\n        [DynamicDependency(nameof(InspectorRefreshAction), typeof(MainPage))]\n        [DynamicDependency(nameof(InspectorIdentifiersAction), typeof(MainPage))]\n        public MainPage()'),
*[('private void On'+method+'(object sender, RoutedEventArgs args)','public void '+method+'Action()') for method in ['InspectorToggle','InspectorRefresh','InspectorIdentifiers']]])
# Update all existing source anchor references and explain the shared mechanism.
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            if ref['file']=='Demo.Web.Visualization/MapView.xaml.cs' and ref['anchor']=='private void BeginInput(object sender, MouseButtonEventArgs e)':ref['anchor']='IPointerGestureTarget.BeginGesture('
            lines=(p/ref['file']).read_text().splitlines();hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
for file,title,desc,anchors in [
('Demo.Web.Foundation/PointerGestureBehavior.cs','재사용 가능한 입력 제스처와 캡처 수명','맵과 차트는 XAML에서 동일 Behavior를 선언한다. Behavior가 attach/load/unload/detach, CaptureMouse, 캡처 상실, 크기 변경, 최종 좌표 및 취소를 단일 소유한다. 인터페이스는 View 좌표와 입력 의미만 받으며 업무 상태를 보유하지 않는다. 정상 완료 전 소유권을 제거하고 외부 변경은 같은 취소 경로를 사용한다.',['protected override void OnAttached()','private void StopListening()','private void OnPress(','private void OnRelease(','private void CancelCore(']),
('MmsWebLab/ChartPanelView.xaml.cs','차트 입력과 원시 데이터 선택 분리','XAML의 공통 PointerGestureBehavior로 캡처와 영역 표시를 공유한다. View는 표시 크기와 원시 차트 좌표만 변환하며 실제 ID 선택은 HitCommand와 분석 모듈이 담당한다. 차트 교체/분리 시 진행 중 입력을 취소한다.',['IPointerGestureTarget.BeginGesture(','IPointerGestureTarget.CompleteGesture(','private void AttachPlot(']),
('Demo.Web.Visualization/MapView.xaml.cs','카메라와 공통 입력 수명','공통 PointerGestureBehavior에서 캡처, 취소, 최종 좌표와 영역 표시를 소유한다. MapView는 Scale/Translate, 선택/이동/영역 확대 및 좌표 변환을 담당한다. 실제 업무 선택은 명령으로 전달하고 변화 없는 카메라 이동은 라벨 재배치를 생략한다.',['IPointerGestureTarget.BeginGesture(','IPointerGestureTarget.CompleteGesture(','private void SetCamera(']),
('Demo.Web.Controls/PagedListBox.cs','페이지 이동 및 선택 키의 공통 Control 계약','ScrollViewer offset/extent로 이전·다음 상태를 제공하고 View 재사용 시 위치를 복원한다. 선택 키 Command가 연결된 목록에만 Ctrl+A/Esc를 전달하고 나머지는 ListBox 기본 입력을 유지한다.',['protected override void OnKeyDown(','private void UpdatePageAvailability(','private void DetachViewer(']),
('MmsWebLab/ReportView.xaml.cs','문서 스크롤과 분석 상태의 분리','썸네일 위치 이동은 XAML CallMethodAction의 View 동작이다. 분석 VM에 스크롤 위치나 브라우저 DOM 조작을 넣지 않는다.',['public void ShowThumbnails()']),
]:
    key='review-'+file;reviews[file]={'title':title,'description':desc,'inspect':key};a[key]={'title':title,'type':'코드 리뷰','desc':desc,'source':'web','refs':[{'file':file,'line':next(i for i,l in enumerate((p/file).read_text().splitlines(),1) if x in l),'anchor':x} for x in anchors]}
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
    for n in added:out.write(p/n,'projects/'+n)
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2));z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R9_PRODUCT_FILES',changed,'ADDED',added)
