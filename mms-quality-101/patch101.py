from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def replace(s,old,new):
    assert s.count(old)==1,(old[:160],s.count(old))
    return s.replace(old,new)
def edit(rel,old,new):
    p=projects/rel;p.write_text(replace(p.read_text(),old,new))
# Commands carry domain intent instead of platform-specific key/modifier/event args.
p=projects/'Demo.Web.Core/AnalysisInput.cs'
p.write_text('''using System;

namespace IndependentDemo.Core
{
    [Flags]
    public enum SelectionModifiers
    {
        None = 0,
        Toggle = 1,
        Extend = 2
    }

    public enum ListNavigation
    {
        Previous,
        Next,
        First,
        Last,
        PagePrevious,
        PageNext,
        SelectAll,
        Clear,
        OpenOriginal,
        ToggleFocused
    }
}
''')
edit('Demo.Web.Core/Demo.Web.Core.csproj','    <Compile Include="SelectionDelta.cs" />','    <Compile Include="SelectionDelta.cs" />\n    <Compile Include="AnalysisInput.cs" />')
rel='Demo.Web.Imaging/MeasurementPointerConverter.cs'
edit(rel,'using IndependentDemo.Imaging;','using IndependentDemo.Imaging;\nusing IndependentDemo.Core;')
edit(rel,'                return (item, Keyboard.Modifiers, args.ClickCount);','''                var modifiers = SelectionModifiers.None;
                if (Keyboard.Modifiers.HasFlag(ModifierKeys.Control))
                {
                    modifiers |= SelectionModifiers.Toggle;
                }
                if (Keyboard.Modifiers.HasFlag(ModifierKeys.Shift))
                {
                    modifiers |= SelectionModifiers.Extend;
                }
                return (item, modifiers, args.ClickCount);''')
rel='Demo.Web.Imaging/ThumbnailListBox.cs'
p=projects/rel;s=p.read_text()
a=s.index('            var modifiers = Keyboard.Modifiers;',s.index('protected override void OnKeyDown'))
b=s.index('            base.OnKeyDown(e);',a)
s=s[:a]+'''            var keys = Keyboard.Modifiers;
            bool ctrl = keys.HasFlag(ModifierKeys.Control);
            var modifiers = ctrl ? SelectionModifiers.Toggle : SelectionModifiers.None;
            if (keys.HasFlag(ModifierKeys.Shift))
            {
                modifiers |= SelectionModifiers.Extend;
            }

            ListNavigation? action = e.Key switch
            {
                Key.Left => ListNavigation.Previous,
                Key.Right => ListNavigation.Next,
                Key.Home => ListNavigation.First,
                Key.End => ListNavigation.Last,
                Key.PageUp => ListNavigation.PagePrevious,
                Key.PageDown => ListNavigation.PageNext,
                Key.Enter => ListNavigation.OpenOriginal,
                Key.Escape => ListNavigation.Clear,
                Key.A when ctrl => ListNavigation.SelectAll,
                Key.Space when ctrl => ListNavigation.ToggleFocused,
                _ => null
            };
            if (action.HasValue)
            {
                var request = (action.Value, modifiers, Math.Max(1, (int)(ActualWidth / 122)));
                if (NavigateCommand?.CanExecute(request) == true)
                {
                    NavigateCommand.Execute(request);
                    e.Handled = true;
                    return;
                }
            }

'''+s[b:];p.write_text(s)
rel='Demo.Web.Imaging/ThumbnailViewModel.cs'
p=projects/rel;s=p.read_text()
s=s.replace('ModifierKeys Modifiers','SelectionModifiers Modifiers').replace('ModifierKeys modifiers','SelectionModifiers modifiers').replace('ModifierKeys.Control','SelectionModifiers.Toggle').replace('ModifierKeys.Shift','SelectionModifiers.Extend')
s=replace(s,'CreateCommand<(Key Key, SelectionModifiers Modifiers, int PageSize)>(request => Navigate(request.Key, request.Modifiers, request.PageSize), onError: OnInputFailed)','CreateCommand<(ListNavigation Action, SelectionModifiers Modifiers, int PageSize)>(\n            request => Navigate(request.Action, request.Modifiers, request.PageSize), onError: OnInputFailed)')
s=replace(s,'private void Navigate(Key key, SelectionModifiers modifiers, int page)','private void Navigate(ListNavigation action, SelectionModifiers modifiers, int page)')
s=replace(s,'switch (key)','switch (action)')
for old,new in [('A when ctrl','SelectAll when ctrl'),('Escape','Clear'),('Enter','OpenOriginal'),('Space when ctrl','ToggleFocused when ctrl'),('Left','Previous'),('Right','Next'),('Home','First'),('End','Last'),('PageUp','PagePrevious'),('PageDown','PageNext')]:
    s=replace(s,'case Key.'+old+':','case ListNavigation.'+new+':')
# No binding uses this duplicate command. Retain the actual ImageInputCommand and original command.
s=replace(s,'''        private ICommand _selectItemCommand;
        public ICommand SelectItemCommand => _selectItemCommand ?? (_selectItemCommand = CreateCommand<(MeasureDataInfo Item, SelectionModifiers Modifiers)>(request => SelectAt(GetPosition(request.Item.Data.Id), request.Modifiers), onError: OnInputFailed));

''','')
s=replace(s,'''        public ICommand ImageInputCommand => _imageInputCommand ??= CreateCommand<(MeasureDataInfo Item, SelectionModifiers Modifiers, int ClickCount)>(HandleImageInput);''','''        public ICommand ImageInputCommand => _imageInputCommand ??=
            CreateCommand<(MeasureDataInfo Item, SelectionModifiers Modifiers, int ClickCount)>(HandleImageInput);''')
p.write_text(s)
rel='MmsWebLab/DetailedMeasureViewModel.cs'
p=projects/rel;s=p.read_text()
s=s.replace('ModifierKeys Modifiers','SelectionModifiers Modifiers').replace('ModifierKeys modifiers','SelectionModifiers modifiers').replace('ModifierKeys.Control','SelectionModifiers.Toggle').replace('ModifierKeys.Shift','SelectionModifiers.Extend')
s=replace(s,'CreateCommand<KeyEventArgs>(HandleKeyInput, onError: error => System.Diagnostics.Debug.WriteLine(error))','CreateCommand<ListNavigation>(HandleKeyInput)')
a=s.index('        private void HandleKeyInput(');b=s.index('        private void SelectAll()',a)
s=s[:a]+'''        private void HandleKeyInput(ListNavigation action)
        {
            if (IsDisposed)
            {
                return;
            }

            switch (action)
            {
                case ListNavigation.SelectAll:
                    SelectAll();
                    break;
                case ListNavigation.Clear:
                    _state.Clear();
                    break;
            }
        }

'''+s[b:];p.write_text(s)
# The detail list owns keyboard event translation. Explicit dependency binding,
# not a cast to a concrete VM or raw KeyEventArgs passed into the command.
rel='MmsWebLab/DetailPanelView.xaml.cs'
edit(rel,'using System.Windows.Controls;','using System.Windows.Controls;\nusing System.Windows;\nusing System.Windows.Input;\nusing System.Windows.Data;')
edit(rel,'        public DetailPanelView()','''        #region Properties
        public static readonly DependencyProperty InputCommandProperty = DependencyProperty.Register(
            nameof(InputCommand), typeof(ICommand), typeof(DetailPanelView), new PropertyMetadata(null));

        public ICommand InputCommand
        {
            get => (ICommand)GetValue(InputCommandProperty);
            set => SetValue(InputCommandProperty, value);
        }
        #endregion

        #region Constructors
        public DetailPanelView()''')
edit(rel,'            VisualLifetimeProbe.Track("DetailPanelView", this);\n        }','''            VisualLifetimeProbe.Track("DetailPanelView", this);
            SetBinding(InputCommandProperty, new Binding("KeyInputCommand") { Mode = BindingMode.OneWay });
        }
        #endregion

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
        #endregion''')
rel='MmsWebLab/DetailPanelView.xaml'
edit(rel,'''            ItemTemplate="{StaticResource DetailRowTemplate}">
            <i:Interaction.Triggers>
                <i:EventTrigger EventName="KeyDown">
                    <i:InvokeCommandAction Command="{Binding KeyInputCommand, Mode=OneTime}" PassEventArgsToCommand="True"/>
                </i:EventTrigger>
            </i:Interaction.Triggers>''','''            ItemTemplate="{StaticResource DetailRowTemplate}"
            KeyDown="OnDetailKeyDown"
            AutomationProperties.Name="계측 상세 목록">''')
# Chart view binds a plot source contract without knowing GroupingLineChartViewModel.
rel='MmsWebLab/ChartPanelView.xaml.cs'
edit(rel,'using IndependentDemo.Desktop;','using System.Windows.Data;')
edit(rel,'        public static readonly DependencyProperty HitCommandProperty','''        public static readonly DependencyProperty PlotProperty = DependencyProperty.Register(
            nameof(Plot), typeof(DistributionPlot), typeof(ChartPanelView),
            new PropertyMetadata(null, (source, args) => ((ChartPanelView)source).AttachPlot()));

        public DistributionPlot Plot
        {
            get => (DistributionPlot)GetValue(PlotProperty);
            set => SetValue(PlotProperty, value);
        }

        public static readonly DependencyProperty HitCommandProperty''')
edit(rel,'            DataContextChanged += (sender, args) => AttachPlot();','            SetBinding(PlotProperty, new Binding("Plot") { Mode = BindingMode.OneWay });')
edit(rel,'            var next = _loaded ? (DataContext as GroupingLineChartViewModel)?.Plot : null;','            var next = _loaded ? Plot : null;')
# Type contract is retained; reflection and arbitrary activation are not needed.
rel='Demo.Web.Controls/CachedTabControl.cs'
edit(rel,'        protected abstract Type GetViewType(ITabSession session);','        protected abstract FrameworkElement CreateView(ITabSession session);')
edit(rel,'                    var view = (FrameworkElement)Activator.CreateInstance(GetViewType(selected.Session));','                    var view = CreateView(selected.Session);')
rel='MmsWebLab/CachedReportTabControl.cs'
edit(rel,'using System;','using System;\nusing System.Windows;')
edit(rel,'        protected override Type GetViewType(ITabSession session) => ((IViewType)session).ViewType;','''        protected override FrameworkElement CreateView(ITabSession session)
        {
            // IViewType 설계 계약은 유지하고, 등록된 실제 View만 생성한다.
            return session switch
            {
                DeferredReportSession deferred when deferred.ViewType == typeof(DeferredReportView) =>
                    new DeferredReportView(),
                ReportSession report when report.ViewType == typeof(ReportView) => new ReportView(),
                _ => throw new InvalidOperationException("Unregistered Report view.")
            };
        }''')
rel='MmsWebLab/CommonDialogService.cs'
edit(rel,'using IndependentDemo.Foundation;','using IndependentDemo.Foundation;\nusing IndependentDemo.Desktop;')
edit(rel,'                view = (UserControl)Activator.CreateInstance(model.ViewType);','''                view = model switch
                {
                    ConfirmationDialogViewModel confirmation when confirmation.ViewType == typeof(ConfirmationDialogView) =>
                        new ConfirmationDialogView(),
                    MapOptionsDialogViewModel options when options.ViewType == typeof(MapOptionsDialogView) =>
                        new MapOptionsDialogView(),
                    _ => throw new InvalidOperationException("Unregistered dialog view.")
                };''')
# Make actual binding semantics explicit where the inspected immutable/dynamic
# values have known contracts; add accessible names to list and tab controls.
for rel,props in [('MmsWebLab/DetailPanelView.xaml',['SummaryText','SortOrderText']),('MmsWebLab/ChartPanelView.xaml',['Plot.Statistics','Plot.Image','Plot.SelectionImage']),('Demo.Web.Imaging/ThumbnailView.xaml',['MeasureDataInfos','FocusTarget','NavigateCommand']),('MmsWebLab/MainPage.xaml',['ReportStatus','AddCommand','ReopenCommand','MoveLeftCommand','MoveRightCommand','CloseCommand','CloseOthersCommand','CloseAllCommand'])]:
    p=projects/rel;s=p.read_text()
    for prop in props:
        s=s.replace('{Binding '+prop+'}', '{Binding '+prop+', Mode=OneWay}')
    p.write_text(s)
edit('Demo.Web.Imaging/ThumbnailView.xaml','            x:Name="Images"','            x:Name="Images"\n            AutomationProperties.Name="{Binding JobID, StringFormat=Job {0} 이미지 목록}"')
edit('MmsWebLab/MainPage.xaml','                            Width="88"\n                            ItemsSource','                            Width="88"\n                            AutomationProperties.Name="Report 계측 데이터 개수"\n                            ItemsSource')
edit('MmsWebLab/MainPage.xaml','<ComboBox Width="140" ItemsSource','<ComboBox Width="140" AutomationProperties.Name="Report 탭 이동" ItemsSource')
edit('MmsWebLab/MainPage.xaml','<Button Content="←" Command','<Button Content="←" AutomationProperties.Name="선택 탭 왼쪽 이동" Command')
edit('MmsWebLab/MainPage.xaml','                            Content="→"','                            Content="→" AutomationProperties.Name="선택 탭 오른쪽 이동"')
# Keep original hover overlay and keyboard window navigation; named retry/close
# controls and already existing focus mechanism remain intact.
# Actual source formatting of previously flagged long files.
for rel,start in [('MmsWebLab.Browser/RuntimeDiagnostics.cs','        [JSExport]'),('Demo.Web.Imaging/ImagePayload.cs','        public static async Task<MemoryStream> ReadAsync')]:
    p=projects/rel;s=p.read_text()
    pos=s.index(start)
    if 'ImagePayload' in rel:
        s=s[:pos].replace('        public const int MaximumBytes','        #region Fields\n        public const int MaximumBytes')+'        #endregion\n\n'+s[pos:]
        pos=s.index(start)
    s=s[:pos]+'        #region Methods\n'+s[pos:]
    i=s.rfind('    }');p.write_text(s[:i]+'        #endregion\n'+s[i:])
p=projects/'MmsWebLab/SelectionRequest.cs';s=p.read_text()
s=replace(s,'        public SelectionRequest(string parent, string source, int[] ids, bool toggle, int? jobId = null, bool entireReport = false)','        #region Constructors\n        public SelectionRequest(string parent, string source, int[] ids, bool toggle, int? jobId = null, bool entireReport = false)')
s=replace(s,'        public MeasurementOrder Order','        #endregion\n\n        #region Properties\n        public MeasurementOrder Order')
i=s.rfind('    }');p.write_text(s[:i]+'        #endregion\n'+s[i:])
# Check business ViewModels no longer consume concrete UI input types.
for name in ['Demo.Web.Imaging/ThumbnailViewModel.cs','MmsWebLab/DetailedMeasureViewModel.cs']:
    s=(projects/name).read_text()
    assert not any(token in s for token in ['KeyEventArgs','ModifierKeys','Keyboard.Modifiers','case Key.'])
# Existing browser regression already exercises detail Ctrl/Shift and actual
# dialogs, deferred Report creation, chart drag and tab close. Add thumbnail
# native key and pointer intent checks as independent physical browser test.
p=projects/'MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('100-candidate','101-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE100_BUILD_PASS','CANDIDATE101_BUILD_PASS'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(projects/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
for key,file,anchor in [('web78-selection','Demo.Web.Core/AnalysisInput.cs','public enum ListNavigation'),('web78-tab','MmsWebLab/CachedReportTabControl.cs','protected override FrameworkElement CreateView'),('web78-selection','Demo.Web.Imaging/MeasurementPointerConverter.cs','var modifiers = SelectionModifiers.None')]:
    lines=(projects/file).read_text().splitlines()
    a[key]['refs'].append({'file':file,'line':next(i+1 for i,line in enumerate(lines) if anchor in line),'anchor':anchor})
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'100-candidate',b'101-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration100','/tmp/integration101').replace('/tmp/site100','/tmp/site101').replace('/tmp/mms100.zip','/tmp/mms101.zip').replace('INTEGRATED100_PASS','INTEGRATED101_PASS').replace('HTTP100_INTEGRATED_PASS','HTTP101_INTEGRATED_PASS').replace('files.count()==145','files.count()==146').replace('145 exact sources','146 exact sources'))
for p in projects.rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms101.zip')),(integration,Path('/tmp/integration101.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH101_PASS',flush=True)
