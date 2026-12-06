from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
baseline=False
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:160],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
def install(file,name):
 (root/file).write_text(Path(__file__).with_name(name).read_text(),encoding='utf-8')
f='projects/Demo.Web.Core/TabWorkspace.cs'
edit(f,'        public bool IsChanging => _mutating || _batch || _shutdown;','''        public bool IsChanging => _mutating || _batch || _shutdown;

        // 사용자 입력의 정상적인 거절은 예외가 아닌 결과로 표현한다.
        // 실제 Add/Open은 소유권 불변식에 대한 방어 검증을 계속 수행한다.
        public bool TryCheckOpen(string key, out string reason)
        {
            _verifyAccess();
            if (IsChanging)
            {
                reason = "Report 변경 작업 중입니다.";
            }
            else if (_closing.ContainsKey(key))
            {
                reason = "이 Report의 종료 작업이 진행 중입니다.";
            }
            else if (!_index.ContainsKey(key) && _items.Count + _closing.Count >= _maxOpen)
            {
                reason = $"Report는 최대 {_maxOpen}개까지 열 수 있습니다. 기존 Report를 닫아 주세요.";
            }
            else
            {
                reason = null;
                return true;
            }

            return false;
        }''')
f='projects/MmsWebLab/AnalysisWorkspaceViewModel.cs'
edit(f,'''            string key = $"Report-{seed}";
            try''','''            string key = $"Report-{seed}";
            if (!CheckOpen(key))
            {
                return;
            }

            try''')
edit(f,'''        private void Open(string key, int count, int seed)
        {
            try''','''        private bool CheckOpen(string key)
        {
            if (Workspace.TryCheckOpen(key, out var reason))
            {
                return true;
            }

            _error = reason;
            OnPropertyChanged(nameof(ReportStatus));
            return false;
        }

        private void Open(string key, int count, int seed)
        {
            if (!CheckOpen(key))
            {
                return;
            }

            try''')
f='projects/MmsWebLab/ReportSession.cs'
edit(f,'''        public string ImageStatus => $"실체화 이미지 {_store.Realized:N0} / 요청 {_store.Requests:N0} / 취소 {_store.Canceled:N0} / 캐시 {_store.Count:N0} / 예상 캐시 {_store.EstimatedCacheBytes / 1024:N0} KiB / 적중 {_store.Hits:N0} / 전송 {_store.Bytes:N0} B / 활성 {_store.Active:N0} / 최대 동시 {_store.PeakActive} / 오류 {_store.Failures:N0}";''','''        public string ImageStatus =>
            $"실체화 이미지 {_store.Realized:N0} / 요청 {_store.Requests:N0} / 취소 {_store.Canceled:N0} / " +
            $"캐시 {_store.Count:N0} / 예상 캐시 {_store.EstimatedCacheBytes / 1024:N0} KiB / " +
            $"적중 {_store.Hits:N0} / 전송 {_store.Bytes:N0} B / 활성 {_store.Active:N0} / " +
            $"최대 동시 {_store.PeakActive} / 오류 {_store.Failures:N0}";''')
for name,cond in [('SelectedLot','value > 1'),('SelectedDie','value >= 20')]:
 edit(f,'                if (_closed || IsDisposed || value < -1 || '+cond+') return;','''                if (_closed || IsDisposed || value < -1 || '''+cond+''')
                {
                    return;
                }

'''.rstrip('\n')+'\n')
edit(f,'            if (!_closed && !IsDisposed) _selection.Route(message);','''            if (!_closed && !IsDisposed)
            {
                _selection.Route(message);
            }''')
edit(f,'            if (_closed || IsDisposed) return;','''            if (_closed || IsDisposed)
            {
                return;
            }

'''.rstrip('\n')+'\n')
edit(f,'''            _detailModule = new DetailedMeasureViewModel(CurrentGUID, _state, new MeasureDataList(_state.DetailRows, _items, new MeasurementOrder(_state.DetailRows)), _bus);''','''            var order = new MeasurementOrder(_state.DetailRows);
            var detailItems = new MeasureDataList(_state.DetailRows, _items, order);
            _detailModule = new DetailedMeasureViewModel(CurrentGUID, _state, detailItems, _bus);''')
edit(f,'''        public ICommand OriginalImageCommand => _originalImageCommand ??= CreateCommand<(double X, double Y, int Lot)>(request => _maps.RequestOriginalImage(request.X, request.Y, request.Lot));''','''        public ICommand OriginalImageCommand => _originalImageCommand ??=
            CreateCommand<(double X, double Y, int Lot)>(
                request => _maps.RequestOriginalImage(request.X, request.Y, request.Lot));''')
edit(f,'''        public ICommand FocusCommand => _focusCommand ??= CreateCommand<(double X, double Y, int Lot)>(request => FocusDie(request.X, request.Y, request.Lot));''','''        public ICommand FocusCommand => _focusCommand ??=
            CreateCommand<(double X, double Y, int Lot)>(
                request => FocusDie(request.X, request.Y, request.Lot));''')
# Map geometry is already bounded by grouped synthetic coordinates; share the exact
# region lookup, rather than creating a second index of the underlying 100k rows.
f='projects/MmsWebLab/ReportMapCoordinator.cs'
edit(f,'''                double half = map.CellSize / 2;
                foreach (var region in map.Regions)
                {
                    if (Math.Abs(region.Position.X - x) <= half && Math.Abs(region.Position.Y - y) <= half)
                    {
                        SelectHits(region.Defects.SelectMany(sample => sample.Ids).ToArray(), die, toggle);
                        return;
                    }
                }

                return;''','''                var region = MapHitTest.FindRegion(map.Regions, map.CellSize, x, y);
                if (region != null)
                {
                    SelectHits(region.Defects.SelectMany(sample => sample.Ids).ToArray(), die, toggle);
                }

                return;''')
edit(f,'''            MapSample nearest = null;
            double best = 0.012;
            foreach (var hit in map.Samples)
            {
                double dx = hit.Position.X - x, dy = hit.Position.Y - y;
                double distance = dx * dx + dy * dy;
                if (distance >= best)
                {
                    continue;
                }

                nearest = hit;
                best = distance;
            }''','''            var nearest = MapHitTest.FindNearestSample(map.Samples, x, y);''')
edit(f,'''            var map = GetMap(false, lot);
            double half = map.CellSize / 2;
            foreach (var region in map.Regions)
            {
                if (Math.Abs(region.Position.X - x) > half || Math.Abs(region.Position.Y - y) > half)
                {
                    continue;
                }

                // 합성 맵의 구획은 여러 계측값을 집계한다. 실제 이미지가 있는 첫 샘플을 사용한다.
                foreach (var sample in region.Defects)
                {
                    foreach (int id in sample.Ids)
                    {
                        var row = _state.DetailRows[id];
                        if (!row.NoImageInfo)
                        {
                            _waferModule.RequestOriginalImage(row);
                            return;
                        }
                    }
                }

                return;
            }''','''            var map = GetMap(false, lot);
            var region = MapHitTest.FindRegion(map.Regions, map.CellSize, x, y);
            if (region == null)
            {
                return;
            }

            // 합성 맵의 구획은 여러 계측값을 집계한다. 실제 이미지가 있는 첫 샘플을 사용한다.
            foreach (var sample in region.Defects)
            {
                foreach (int id in sample.Ids)
                {
                    var row = _state.DetailRows[id];
                    if (!row.NoImageInfo)
                    {
                        _waferModule.RequestOriginalImage(row);
                        return;
                    }
                }
            }''')
edit(f,'''            MapRegionSample nearest = null;
            double best = double.PositiveInfinity;
            foreach (var region in GetMap(false, lot).Regions)
            {
                double dx = region.Position.X - x;
                double dy = region.Position.Y - y;
                double distance = dx * dx + dy * dy;
                if (distance < best)
                {
                    best = distance;
                    nearest = region;
                }
            }''','''            var nearest = MapHitTest.FindNearestRegion(GetMap(false, lot).Regions, x, y);''')
install('projects/Demo.Web.Visualization/MapHitTest.cs','MapHitTest.cs')
edit('projects/Demo.Web.Visualization/Demo.Web.Visualization.csproj','    <Compile Include="MapSample.cs" />','    <Compile Include="MapSample.cs" />\n    <Compile Include="MapHitTest.cs" />')
edit('verification/CoreTests/CoreTests.csproj','    <Compile Include="../../projects/Demo.Web.Visualization/MapSample.cs" Link="MapSample.cs" />','    <Compile Include="../../projects/Demo.Web.Visualization/MapSample.cs" Link="MapSample.cs" />\n    <Compile Include="../../projects/Demo.Web.Visualization/MapHitTest.cs" Link="MapHitTest.cs" />')
# Native HTML input retains its real browser role and editing/value semantics.
f='projects/Demo.Web.Foundation/BrowserAccessibility.cs'
edit(f,'''            string role = element is Image ? "img" : element is ComboBox ? "combobox" :
                element is ButtonBase ? "button" : "group";''','''            string role = element is Image ? "img" : element is ComboBox ? "combobox" :
                element is TextBox ? "native-input" : element is ButtonBase ? "button" : "group";''')
edit(f,'''                    const node = role === 'img' ? root.querySelector('img') : root;''','''                    const node = role === 'img' ? root.querySelector('img') :
                        role === 'native-input' ? (root.matches('input,textarea') ? root : root.querySelector('input,textarea')) : root;''')
edit(f,'''                        if (role === 'img') node.removeAttribute('alt');
                        else {''','''                        if (role === 'img') node.removeAttribute('alt');
                        else if (role === 'native-input') node.removeAttribute('aria-label');
                        else {''')
edit(f,'''                    node.setAttribute('role', role);
                    node.setAttribute('aria-label', name);''','''                    if (role === 'native-input') {
                        node.setAttribute('aria-label',name);
                        node.setAttribute('data-mms-a11y','input');
                        return;
                    }
                    node.setAttribute('role', role);
                    node.setAttribute('aria-label', name);''')
f='projects/Demo.Web.Search/StandardDataFinderView.xaml'
edit(f,'    xmlns:local="clr-namespace:MmsWebLab"','    xmlns:local="clr-namespace:MmsWebLab"\n    xmlns:a11y="clr-namespace:MmsWebLab;assembly=Demo.Web.Foundation"')
edit(f,'<TextBox Grid.Row="1" Text="{Binding Keyword, Mode=TwoWay, UpdateSourceTrigger=PropertyChanged}"','<TextBox Grid.Row="1" a11y:BrowserAccessibility.Name="{Binding Field, Mode=OneTime, StringFormat=검색 {0}}" Text="{Binding Keyword, Mode=TwoWay, UpdateSourceTrigger=PropertyChanged}"')
f='projects/MmsWebLab/PreviewWorkspaceView.xaml'
edit(f,'<TextBox Width="56" Text="{Binding MinimumText,','<TextBox Width="56" a11y:BrowserAccessibility.Name="CDU 색상 범위 최소" Text="{Binding MinimumText,')
edit(f,'<TextBox Width="56" Text="{Binding MaximumText,','<TextBox Width="56" a11y:BrowserAccessibility.Name="CDU 색상 범위 최대" Text="{Binding MaximumText,')
edit(f,'Foreground="Red"','Foreground="{StaticResource LabError}"')
edit(f,'''                                Source="{Binding Source.Image, Mode=OneWay}"
                                Width="160"''','''                                Source="{Binding Source.Image, Mode=OneWay}"
                                a11y:BrowserAccessibility.Name="{Binding Header, Mode=OneWay}"
                                ToolTipService.ToolTip="{Binding Description, Mode=OneWay}"
                                Width="160"''')
edit('projects/MmsWebLab/Preview.cs','        public string Header => Metadata.Header;','''        public string Header => Metadata.Header;

        public string Description => string.Join(" / ", Metadata.Values) + $" / {Metadata.Key}";''')
f='projects/MmsWebLab/MapOptionsDialogView.xaml'
edit(f,'<TextBox Width="130" Text="{Binding MinimumText,','<TextBox Width="130" a11y:BrowserAccessibility.Name="Dialog 색상 범위 최소" Text="{Binding MinimumText,')
edit(f,'                Width="130"\n                Margin="6,0"','                Width="130"\n                a11y:BrowserAccessibility.Name="Dialog 색상 범위 최대"\n                Margin="6,0"')
f='projects/MmsWebLab/LabTheme.xaml'
edit(f,'    <SolidColorBrush x:Key="LabAccentText" Color="#FFFFFF" />','    <SolidColorBrush x:Key="LabAccentText" Color="#FFFFFF" />\n    <SolidColorBrush x:Key="LabError" Color="#A4262C" />')
edit(f,'''    <Style x:Key="OriginalNavigationStyle" TargetType="controls:PathRepeatButton" BasedOn="{StaticResource NavigationStyle}">
        <Setter Property="Width" Value="36" />
        <Setter Property="Height" Value="52" />''','''    <Style x:Key="OriginalNavigationStyle" TargetType="controls:PathRepeatButton" BasedOn="{StaticResource NavigationStyle}">
        <Setter Property="Width" Value="36" />
        <Setter Property="Height" Value="52" />
        <Setter Property="Background" Value="White" />
        <Setter Property="PathColor" Value="Black" />
        <Setter Property="MouseOverColor" Value="#E6E8E1" />
        <Setter Property="MousePressColor" Value="#C5CEC2" />
        <Setter Property="PathMargin" Value="9,12" />''')
# Image name is the existing current Job/index/ID label; no extra data or UI state.
edit('projects/MmsWebLab/OriginalImageWindow.xaml','<Image Source="{Binding Image, Mode=OneWay}" Stretch="Uniform" />','<Image Source="{Binding Image, Mode=OneWay}" a11y:BrowserAccessibility.Name="{Binding Label, Mode=OneWay}" Stretch="Uniform" />')
edit('projects/MmsWebLab.Browser/wwwroot/index.html','119-r1-candidate','120-r1-candidate',3)
edit('verification/build_candidate.sh','CANDIDATE119_BUILD_PASS','CANDIDATE120_BUILD_PASS')
install('verification/CoreTests/Closure120Tests.cs','Closure120Tests.cs')
edit('verification/CoreTests/Program.cs','        await Workspace119Tests.RunAsync();','        await Workspace119Tests.RunAsync();\n        await Closure120Tests.RunAsync();')
# TextBoxView is created after the parent's Loaded event in OpenSilver 3.3.3.
# Wait only inside this owned DOM root. Disconnect after the native view appears,
# on name changes, or after the bounded timeout. No global DOM scan or registry.
f='projects/Demo.Web.Foundation/BrowserAccessibility.cs'
edit(f,'''                    const node = role === 'img' ? root.querySelector('img') :
                        role === 'native-input' ? (root.matches('input,textarea') ? root : root.querySelector('input,textarea')) : root;''','''                    if (role === 'native-input') {
                        root.__mmsInputNameCleanup?.();
                        const applyName = () => {
                            const input = root.matches('textarea.opensilver-textboxview')
                                ? root : root.querySelector('textarea.opensilver-textboxview');
                            if (!input) return false;
                            if (name.trim()) {
                                input.setAttribute('aria-label',name);
                                input.setAttribute('data-mms-a11y','input');
                            } else if (input.getAttribute('data-mms-a11y') === 'input') {
                                input.removeAttribute('aria-label');
                                input.removeAttribute('data-mms-a11y');
                            }
                            return true;
                        };
                        if (applyName() || !name.trim()) return;
                        const observer = new MutationObserver(() => {
                            if (!root.isConnected || applyName()) cleanup();
                        });
                        const timer = setTimeout(() => cleanup(), 2000);
                        const cleanup = () => {
                            observer.disconnect();
                            clearTimeout(timer);
                            delete root.__mmsInputNameCleanup;
                        };
                        root.__mmsInputNameCleanup = cleanup;
                        observer.observe(root, {childList:true, subtree:true});
                        return;
                    }
                    const node = role === 'img' ? root.querySelector('img') : root;''')
edit(f,"                        else if (role === 'native-input') node.removeAttribute('aria-label');\n",'')
edit(f,'''                    if (role === 'native-input') {
                        node.setAttribute('aria-label',name);
                        node.setAttribute('data-mms-a11y','input');
                        return;
                    }
''','')
edit(f,'        public static readonly DependencyProperty NameProperty =','        #region Properties\n        public static readonly DependencyProperty NameProperty =')
edit(f,'        private sealed class PopupState','        #endregion\n\n        private sealed class PopupState')
edit(f,'        private static void OnValueChanged','        #region Methods\n        private static void OnValueChanged')
edit(f,'        private static readonly DependencyProperty LayoutHandlerProperty =\n            DependencyProperty.RegisterAttached("LayoutHandler", typeof(EventHandler), typeof(BrowserAccessibility),\n                new PropertyMetadata(null));\n\n','')
edit(f,'        private static readonly DependencyProperty PopupStateProperty =','        private static readonly DependencyProperty LayoutHandlerProperty =\n            DependencyProperty.RegisterAttached("LayoutHandler", typeof(EventHandler), typeof(BrowserAccessibility),\n                new PropertyMetadata(null));\n\n        private static readonly DependencyProperty PopupStateProperty =')
p=root/f;s=p.read_text();p.write_text(s.rsplit('    }\n}',1)[0]+'        #endregion\n    }\n}\n')
# Remaining previously identified ungrouped substantive classes.
f='projects/Demo.Web.Core/ReportRefreshOwner.cs'
edit(f,'        private readonly Func<CancellationToken, Task> _prepare;','        #region Fields\n        private readonly Func<CancellationToken, Task> _prepare;')
edit(f,'        public ReportRefreshOwner(','        #endregion\n\n        #region Constructors\n        public ReportRefreshOwner(')
edit(f,'        public bool IsClosed { get; private set; }','        #endregion\n\n        #region Properties\n        public bool IsClosed\n        {\n            get;\n            private set;\n        }')
for prop,typ in [('IsDirty','bool'),('HasFailed','bool'),('LastError','Exception')]:
 edit(f,f'        public {typ} {prop} {{ get; private set; }}',f'        public {typ} {prop}\n        {{\n            get;\n            private set;\n        }}')
edit(f,'        public void Invalidate()','        #endregion\n\n        #region Methods\n        public void Invalidate()')
p=root/f;s=p.read_text();p.write_text(s.rsplit('    }\n}',1)[0]+'        #endregion\n    }\n}\n')
f='projects/MmsWebLab/ReportSelectionRouter.cs'
edit(f,'        private readonly AnalysisState _state;','        #region Fields\n        private readonly AnalysisState _state;')
edit(f,'        public ReportSelectionRouter(','        #endregion\n\n        #region Constructors\n        public ReportSelectionRouter(')
edit(f,'        public string CurrentSender { get; private set; }','        #endregion\n\n        #region Properties\n        public string CurrentSender\n        {\n            get;\n            private set;\n        }\n        #endregion')
edit(f,'        public bool Route(SelectionRequest message)','        #region Methods\n        public bool Route(SelectionRequest message)')
p=root/f;s=p.read_text();p.write_text(s.rsplit('    }\n}',1)[0]+'        #endregion\n    }\n}\n')
f='projects/Demo.Web.Core/ThumbnailProjectionState.cs'
edit(f,'        private bool _selectedOnly;','        #region Fields\n        private bool _selectedOnly;')
edit(f,'        public bool LastExternalSelection { get; private set; }','        #endregion\n\n        #region Properties\n        public bool LastExternalSelection\n        {\n            get;\n            private set;\n        }\n        #endregion')
edit(f,'        public void Invalidate()','        #region Methods\n        public void Invalidate()')
edit(f,'        public sealed class Plan','        #endregion\n\n        public sealed class Plan')
f='projects/Demo.Web.Core/TabWorkspace.cs'
p=root/f;s=p.read_text();a=s.index('        // 사용자 입력의 정상적인 거절');b=s.index('        #endregion',a);block=s[a:b];s=s[:a]+s[b:];a=s.index('        // 단순 추가는 선택');s=s[:a]+block+s[a:];p.write_text(s)
f='projects/Demo.Web.Controls/CachedTabControl.cs'
edit(f,'''        public static readonly DependencyProperty WorkspaceProperty = DependencyProperty.Register(nameof(Workspace), typeof(TabWorkspace<ITabSession>), typeof(CachedTabControl), new PropertyMetadata(null, (source, args) => ((CachedTabControl)source).Attach((TabWorkspace<ITabSession>)args.NewValue)));''','''        public static readonly DependencyProperty WorkspaceProperty = DependencyProperty.Register(
            nameof(Workspace), typeof(TabWorkspace<ITabSession>), typeof(CachedTabControl),
            new PropertyMetadata(null, (source, args) =>
                ((CachedTabControl)source).Attach((TabWorkspace<ITabSession>)args.NewValue)));''')
f='projects/MmsWebLab/LotVariablePreviewModel.cs'
edit(f,'''            if (!double.TryParse(MinimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out double min) || !double.TryParse(MaximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out double max) || !double.IsFinite(min) || !double.IsFinite(max) || min >= max)''','''            if (!double.TryParse(MinimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out double min) ||
                !double.TryParse(MaximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out double max) ||
                !double.IsFinite(min) || !double.IsFinite(max) || min >= max)''')
f='projects/MmsWebLab/MapOptionsDialogViewModel.cs'
edit(f,'using System;\n','using System;\nusing System.ComponentModel;\n')
edit(f,'''            return Observable.FromEventPattern<System.ComponentModel.PropertyChangedEventHandler, System.ComponentModel.PropertyChangedEventArgs>(handler => PropertyChanged += handler, handler => PropertyChanged -= handler).Select(_ => IsValidRange()).StartWith(IsValidRange()).DistinctUntilChanged();''','''            return Observable.FromEventPattern<PropertyChangedEventHandler, PropertyChangedEventArgs>(
                    handler => PropertyChanged += handler,
                    handler => PropertyChanged -= handler)
                .Select(_ => IsValidRange())
                .StartWith(IsValidRange())
                .DistinctUntilChanged();''')
edit(f,'''            return double.TryParse(MinimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var min) && double.TryParse(MaximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var max) && !double.IsInfinity(min) && !double.IsInfinity(max) && min < max;''','''            return double.TryParse(MinimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var min) &&
                double.TryParse(MaximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var max) &&
                double.IsFinite(min) && double.IsFinite(max) && min < max;''')
# Label bound to native control; no change to the framework's actual focus/input ownership.
edit('projects/MmsWebLab.Browser/wwwroot/index.html','120-r1-candidate','120-r2-candidate',3)

overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
 if v.get('source')!='web':continue
 for ref in v['refs']:
  lines=(root/'projects'/ref['file']).read_text().splitlines()
  if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
  found=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  assert len(found)==1,ref
  ref['line']=found[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
if not baseline:
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'119-r1-candidate',b'120-r2-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED119_PASS','INTEGRATED120_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH120_PASS',flush=True)
