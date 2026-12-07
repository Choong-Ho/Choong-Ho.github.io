from pathlib import Path
import sys, zipfile, json
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[]
def edit(f,pairs):
    path=root/f;s=path.read_text()
    for a,b in pairs:
        assert s.count(a)==1,(f,a,s.count(a));s=s.replace(a,b,1)
    path.write_text(s);changed.append(f)
edit('projects/Demo.Web.Core/AnalysisInput.cs', [('    public enum ListNavigation', '''    public enum PointerGestureKind { Drag, Click, DoubleClick }

    // Native click counts describe presses, not completed clicks. Keep the physical input
    // sequence and the maximum excursion so even a drag returning to its origin is not a click.
    public sealed class PointerGestureSequence
    {
        private const double ClickDistance = 5;
        private bool _pressed, _dragged, _pair, _previousClick;
        private double _x, _y, _previousX, _previousY;
        private int _modifiers, _previousModifiers;
        private long _serial, _previousSerial;

        public void Begin(double x, double y, int modifiers, int nativeCount, long serial)
        {
            if (_pressed) Cancel();
            _pair = _previousClick && nativeCount >= 2 && serial > 0 && _previousSerial > 0 &&
                serial - _previousSerial == 1 && modifiers == _previousModifiers &&
                Distance(x, y, _previousX, _previousY) < ClickDistance;
            _previousClick = false;
            _pressed = true;
            _dragged = false;
            _x = x; _y = y; _modifiers = modifiers; _serial = serial;
        }

        public void Move(double x, double y)
        {
            if (_pressed && Distance(x, y, _x, _y) >= ClickDistance) _dragged = true;
        }

        public PointerGestureKind Complete(double x, double y)
        {
            if (!_pressed) throw new InvalidOperationException("No active pointer gesture.");
            Move(x, y);
            _pressed = false;
            if (_dragged) return PointerGestureKind.Drag;
            if (_pair) return PointerGestureKind.DoubleClick;
            _previousClick = true;
            _previousX = _x; _previousY = _y;
            _previousModifiers = _modifiers; _previousSerial = _serial;
            return PointerGestureKind.Click;
        }

        public void Cancel()
        {
            _pressed = false;
            _previousClick = false;
        }

        private static double Distance(double x, double y, double a, double b) => Math.Abs(x - a) + Math.Abs(y - b);
    }

    public enum ListNavigation''')])
edit('projects/Demo.Web.Foundation/PointerGestureBehavior.cs', [
('public enum PointerGestureStart { Ignore, Handled, Capture }','public enum PointerGestureStart { Ignore, Capture }'),
('BeginGesture(Point position, ModifierKeys modifiers, int clickCount);','BeginGesture(Point position, ModifierKeys modifiers);'),
('void CompleteGesture(Point position);','void CompleteGesture(Point position, PointerGestureKind kind);'),
('        private bool _listening;','        private bool _listening;\n        private readonly PointerGestureSequence _sequence = new PointerGestureSequence();'),
('''            CancelCore(true);
            var host = FindHost<IPointerGestureTarget>();
            if (host == null) return;
            var disposition = host.BeginGesture(e.GetPosition(AssociatedObject), Keyboard.Modifiers, e.ClickCount);
            if (disposition == PointerGestureStart.Ignore) return;
            e.Handled = true;
            if (disposition != PointerGestureStart.Capture) return;
            if (AssociatedObject.CaptureMouse()) _active = host;
            else host.CancelGesture();''','''            if (_active != null) CancelCore(true);
            var host = FindHost<IPointerGestureTarget>();
            var point = e.GetPosition(AssociatedObject);
            var modifiers = Keyboard.Modifiers;
            if (host == null || host.BeginGesture(point, modifiers) == PointerGestureStart.Ignore)
            {
                _sequence.Cancel();
                return;
            }
            e.Handled = true;
            // Use the same physical input serial as the thumbnail controls; no timer or DOM owner is retained.
            long serial = (long)OpenSilver.Interop.ExecuteJavaScriptGetResult<double>("window.__mmsInputSequence || 0");
            _sequence.Begin(point.X, point.Y, (int)modifiers, e.ClickCount, serial);
            if (AssociatedObject.CaptureMouse()) _active = host;
            else
            {
                _sequence.Cancel();
                host.CancelGesture();
            }'''),
('        private void OnMove(object sender, MouseEventArgs e) => _active?.MoveGesture(e.GetPosition(AssociatedObject));','''        private void OnMove(object sender, MouseEventArgs e)
        {
            if (_active == null) return;
            var position = e.GetPosition(AssociatedObject);
            _sequence.Move(position.X, position.Y);
            _active.MoveGesture(position);
        }'''),
('''            // Drop ownership before release/command execution. Reentrant updates cannot commit twice.
            CancelCore(true);
            host.CompleteGesture(end);''','''            var kind = _sequence.Complete(end.X, end.Y);
            // Release is not cancellation. Remove ownership before the synchronous capture-loss event.
            _active = null;
            try { AssociatedObject.ReleaseMouseCapture(); }
            catch
            {
                _sequence.Cancel();
                host.CancelGesture();
                throw;
            }
            host.CompleteGesture(end, kind);'''),
('        private void OnCaptureLost(object sender, MouseEventArgs e) => CancelCore(false);','''        private void OnCaptureLost(object sender, MouseEventArgs e)
        {
            if (_active != null) CancelCore(false);
        }'''),
('''            _active = null;
            if (host == null) return;
            try { if (release)''','''            _active = null;
            _sequence.Cancel();
            if (host == null) return;
            try { if (release)''')])
edit('projects/Demo.Web.Visualization/MapView.xaml.cs', [
('        private bool _dragToggle;','        private bool _dragToggle;\n        private bool _openOriginalOnClick;\n        private bool _focusOnDoubleClick;'),
('BeginGesture(Point position, ModifierKeys modifiers, int clickCount)','BeginGesture(Point position, ModifierKeys modifiers)'),
('''            if (!IsDie && !_dragPan && !_dragZoom && Model?.Options.Mode == "Image" && modifiers == ModifierKeys.Control && OriginalImageCommand != null)
            {
                var point = ToModel(_start);
                Execute(OriginalImageCommand, (point.X, point.Y, Lot));
                return PointerGestureStart.Handled;
            }

            if (clickCount == 2 && !IsDie && !_dragPan && !_dragZoom)
            {
                var point = ToModel(_start);
                Execute(FocusCommand, (point.X, point.Y, Lot));
                return PointerGestureStart.Handled;
            }''','''            // Decide click intent now, but execute only after the behavior classifies a completed gesture.
            // Ctrl+drag in Image mode must still toggle a region; a second press after a drag is not a double click.
            _openOriginalOnClick = !IsDie && !_dragPan && !_dragZoom && Model?.Options.Mode == "Image" && modifiers == ModifierKeys.Control && OriginalImageCommand != null;
            _focusOnDoubleClick = !IsDie && !_dragPan && !_dragZoom && modifiers == ModifierKeys.None;'''),
('''        void IPointerGestureTarget.CompleteGesture(Point end)
        {
            // The behavior captures the final position before releasing ownership.''','''        void IPointerGestureTarget.CompleteGesture(Point end, PointerGestureKind kind)
        {
            if (DragBox != null) DragBox.Visibility = Visibility.Collapsed;
            // The behavior captures the final position before releasing ownership.'''),
('bool click = width + height < 5;','bool click = kind != PointerGestureKind.Drag;'),
('''            if (Math.Abs(point.X - _start.X) + Math.Abs(point.Y - _start.Y) < 5)
            {
                Execute(PointCommand, (b.X, b.Y, IsDie, Lot, toggle));''','''            if (kind != PointerGestureKind.Drag)
            {
                if (_openOriginalOnClick) Execute(OriginalImageCommand, (b.X, b.Y, Lot));
                else if (kind == PointerGestureKind.DoubleClick && _focusOnDoubleClick) Execute(FocusCommand, (b.X, b.Y, Lot));
                else Execute(PointCommand, (b.X, b.Y, IsDie, Lot, toggle));''')])
edit('projects/MmsWebLab/ChartPanelView.xaml.cs', [
('BeginGesture(Point position, ModifierKeys modifiers, int clickCount)','BeginGesture(Point position, ModifierKeys modifiers)'),
('''        void IPointerGestureTarget.CompleteGesture(Point position)
        {
            var p''','''        void IPointerGestureTarget.CompleteGesture(Point position, PointerGestureKind kind)
        {
            if (Region != null) Region.Visibility = Visibility.Collapsed;
            var p''')])
edit('verification/CoreTests/Program.cs', [('        Console.WriteLine("CORE103_POINTER_SEQUENCE_PASS");','''        Console.WriteLine("CORE103_POINTER_SEQUENCE_PASS");
        var gestureSequence = new PointerGestureSequence();
        gestureSequence.Begin(10, 10, 0, 1, 1);
        gestureSequence.Move(100, 100);
        Assert(gestureSequence.Complete(10, 10) == PointerGestureKind.Drag, "Returning drag remains a drag");
        gestureSequence.Begin(10, 10, 0, 2, 2);
        Assert(gestureSequence.Complete(11, 11) == PointerGestureKind.Click, "Native double count after a drag is only a click");
        gestureSequence.Begin(10, 10, 0, 2, 3);
        Assert(gestureSequence.Complete(10, 10) == PointerGestureKind.DoubleClick, "Completed pair qualifies");
        gestureSequence.Begin(10, 10, 0, 3, 4);
        Assert(gestureSequence.Complete(10, 10) == PointerGestureKind.Click, "Completed pair cannot repeat");
        gestureSequence.Begin(10, 10, 1, 2, 5);
        Assert(gestureSequence.Complete(10, 10) == PointerGestureKind.Click, "Modifier change invalidates pair");
        gestureSequence.Begin(10, 10, 1, 2, 7);
        Assert(gestureSequence.Complete(10, 10) == PointerGestureKind.Click, "Intervening physical input invalidates pair");
        gestureSequence.Begin(10, 10, 1, 2, 8);
        gestureSequence.Cancel();
        gestureSequence.Begin(10, 10, 1, 2, 9);
        Assert(gestureSequence.Complete(10, 10) == PointerGestureKind.Click, "Canceled gesture invalidates pair");
        gestureSequence.Begin(10, 10, 1, 2, 10);
        Assert(gestureSequence.Complete(15, 10) == PointerGestureKind.Drag, "Boundary displacement is a drag");
        Console.WriteLine("CORE123_R9_COMPLETED_GESTURE_PASS");''')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
for file,desc in [
('Demo.Web.Foundation/PointerGestureBehavior.cs','맵·차트 공통 Behavior가 캡처, attach/load/unload/detach, 좌표 변경 취소를 소유한다. 원시 입력 순서와 완료된 클릭/드래그를 분리하며 정상 release는 취소와 구분한다. 소유권을 먼저 해제하여 재진입 중 중복 실행을 방지한다.'),
('Demo.Web.Visualization/MapView.xaml.cs','MapView는 카메라 및 도메인 좌표 변환만 담당하며 선택/원본 보기/Die 이동은 완료된 제스처에 따라 Command로 전달한다. Ctrl+드래그를 클릭으로 처리하지 않고, 연속 드래그를 더블클릭으로 오인하지 않는다. 공통 Behavior가 입력 수명을 담당한다.')]:
    reviews[file]['description']=desc;a['review-'+file]['desc']=desc
file='Demo.Web.Core/AnalysisInput.cs';key='review-'+file;desc='키보드/포인터 물리 입력 일련번호, 동일 좌표·수정키, 프레임워크 클릭 횟수와 최대 이동량으로 완료된 제스처를 판별한다. 취소 및 이동량 초과는 더블클릭 후보를 폐기한다. 순수 Core 상태이며 UI 객체를 소유하지 않는다.'
reviews[file]={'title':'완료된 클릭과 드래그 판별','description':desc,'inspect':key};a[key]={'title':'완료된 클릭과 드래그 판별','type':'코드 리뷰','desc':desc,'source':'web','refs':[{'file':file,'line':1,'anchor':'public sealed class PointerGestureSequence'},{'file':file,'line':1,'anchor':'public PointerGestureKind Complete('}]}
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines();hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2));z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R9_FIX_FILES',changed)
