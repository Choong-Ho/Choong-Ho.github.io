from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
def edit(file,old,new,count=1):
 p=root/file
 s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:120],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
f='projects/Demo.Web.Foundation/BrowserAccessibility.cs'
edit(f,'using System;\n','using System;\nusing System.Collections.Generic;\nusing System.Windows.Media;\n')
edit(f,'        private static void OnNameChanged(',Path(__file__).with_name('popup-adapter.txt').read_text()+'\n        private static void OnNameChanged(')
# LayoutUpdated may pass null sender. A per-owner handler is stored in the open
# snapshot-free attached state and unsubscribed on close, never a global registry.
edit(f,'        private static void ObserveCombo(ComboBox combo)\n', '''        private static readonly DependencyProperty LayoutHandlerProperty =
            DependencyProperty.RegisterAttached("LayoutHandler", typeof(EventHandler), typeof(BrowserAccessibility),
                new PropertyMetadata(null));

        private static void DetachComboLayout(ComboBox combo)
        {
            if (combo.GetValue(LayoutHandlerProperty) is EventHandler handler)
            {
                combo.LayoutUpdated -= handler;
                combo.ClearValue(LayoutHandlerProperty);
            }
        }

        private static void ObserveCombo(ComboBox combo)
''')
edit(f,'            combo.LayoutUpdated -= OnComboLayout;', '            DetachComboLayout(combo);',2)
edit(f,'''            if (combo.IsLoaded && combo.IsDropDownOpen && !string.IsNullOrWhiteSpace(GetName(combo)))
                combo.LayoutUpdated += OnComboLayout;''','''            if (combo.IsLoaded && combo.IsDropDownOpen && !string.IsNullOrWhiteSpace(GetName(combo)))
            {
                EventHandler handler = (_, __) => UpdateOptions(combo);
                combo.SetValue(LayoutHandlerProperty, handler);
                combo.LayoutUpdated += handler;
            }''')
edit(f,'''        private static void OnComboLayout(object sender, EventArgs args)
        {
            // LayoutUpdated is global in OpenSilver; the delegate is attached
            // only during the open lifetime, and explicitly removed on unload.
            if (sender is ComboBox combo) UpdateOptions(combo);
        }

''','')
edit(f,'''                combo.DropDownClosed -= OnDropDownChanged;
''','''                combo.DropDownClosed -= OnDropDownChanged;
                combo.SelectionChanged -= OnComboSelectionChanged;
                combo.Unloaded -= OnComboUnloaded;
                DetachComboLayout(combo);
                combo.ClearValue(PopupStateProperty);
''')
edit(f,'''                    next.DropDownClosed += OnDropDownChanged;
''','''                    next.DropDownClosed += OnDropDownChanged;
                    next.SelectionChanged += OnComboSelectionChanged;
                    next.Unloaded += OnComboUnloaded;
                    ObserveCombo(next);
''')
edit(f,'''        private static void OnLoaded(object sender, RoutedEventArgs args) => Apply((FrameworkElement)sender);''','''        private static void OnLoaded(object sender, RoutedEventArgs args)
        {
            var element = (FrameworkElement)sender;
            Apply(element);
            if (element is ComboBox combo) ObserveCombo(combo);
        }''')
edit(f,'''        private static void OnDropDownChanged(object sender, EventArgs args) => Apply((FrameworkElement)sender);''','''        private static void OnDropDownChanged(object sender, EventArgs args)
        {
            var combo = (ComboBox)sender;
            Apply(combo);
            ObserveCombo(combo);
        }''')
edit(f,'''            string disabled = role == "button"''','''            string value = element is ComboBox valueCombo ? CurrentValue(valueCombo) : "";
            string disabled = role == "button"''')
edit(f,"expanded = $3, disabled = $4;","expanded = $3, disabled = $4, value = $5;")
edit(f,"'aria-haspopup','aria-disabled'","'aria-haspopup','aria-disabled','aria-controls','aria-description'")
edit(f,'''                        node.setAttribute('aria-haspopup', 'listbox');''','''                        node.setAttribute('aria-haspopup', 'listbox');
                        if (value) node.setAttribute('aria-description','현재 선택: '+value);
                        else node.removeAttribute('aria-description');
                        if (expanded === 'false') node.removeAttribute('aria-controls');''')
edit(f,'''root, name, role, expanded, disabled);''','''root, name, role, expanded, disabled, value);''')
# Add semantic names to the remaining five native comboboxes and dialog fields.
edit('projects/MmsWebLab/MainPage.xaml','DisplayMemberPath="Title" SelectedItem=', 'DisplayMemberPath="Title" a11y:BrowserAccessibility.Value="{Binding SelectedEntry.Title, Mode=OneWay}" SelectedItem=')
edit('projects/MmsWebLab/ReportView.xaml','ItemsSource="{Binding ImageSizes, Mode=OneTime}"','a11y:BrowserAccessibility.Name="썸네일 이미지 크기"\n                                ItemsSource="{Binding ImageSizes, Mode=OneTime}"')
edit('projects/MmsWebLab/ReportView.xaml','ItemsSource="{Binding ImageDelays, Mode=OneTime}"','a11y:BrowserAccessibility.Name="이미지 요청 지연"\n                                ItemsSource="{Binding ImageDelays, Mode=OneTime}"')
edit('projects/MmsWebLab/PreviewWorkspaceView.xaml','    xmlns:local="clr-namespace:MmsWebLab"','    xmlns:local="clr-namespace:MmsWebLab"\n    xmlns:a11y="clr-namespace:MmsWebLab;assembly=Demo.Web.Foundation"')
edit('projects/MmsWebLab/PreviewWorkspaceView.xaml','ItemsSource="{Binding Palettes, Mode=OneTime}"','a11y:BrowserAccessibility.Name="CDU 팔레트"\n                ItemsSource="{Binding Palettes, Mode=OneTime}"')
f='projects/MmsWebLab/MapOptionsDialogView.xaml'
edit(f,'    xmlns:i="clr-namespace:System.Windows.Interactivity;assembly=OpenSilver.Interactivity"','    xmlns:a11y="clr-namespace:MmsWebLab;assembly=Demo.Web.Foundation"')
for path,label in [('Modes','Dialog 표시 모드'),('DecimalPlaces','Dialog 숫자 정밀도'),('Resolutions','Dialog 보간 해상도')]:
 edit(f,'<ComboBox ItemsSource="{Binding '+path, '<ComboBox a11y:BrowserAccessibility.Name="'+label+'" ItemsSource="{Binding '+path)
edit(f,'Command="{Binding ConfirmCommand}"','Command="{Binding ConfirmCommand, Mode=OneWay}"')
edit(f,'Command="{Binding CancelCommand}"','Command="{Binding CancelCommand, Mode=OneWay}"')
# Thumbnail checkbox is a noninteractive selection indicator. Do not advertise
# a separate keyboard action; native selection still belongs to the list.
edit('projects/Demo.Web.Imaging/ThumbnailCell.xaml','IsHitTestVisible="False" />','IsHitTestVisible="False"\n                    IsTabStop="False" />')
edit('projects/MmsWebLab.Browser/wwwroot/index.html','[data-mms-a11y="control"]:focus-visible','[data-mms-a11y="control"]:focus-visible,[data-mms-a11y="option"]:focus-visible')
edit('projects/MmsWebLab.Browser/wwwroot/index.html','108-r3-candidate','109-r2-candidate',3)
edit('verification/build_candidate.sh','CANDIDATE108_BUILD_PASS','CANDIDATE109_BUILD_PASS')

# Replace reflection-based pure View actions with native event/template-part
# wiring. Leave all business commands and the verified repeat-click adapter.
import re
def replace_call(file,method,attribute):
 p=root/file
 s=p.read_text()
 pattern=r'(<(?P<tag>Button|RepeatButton|CheckBox)\b[^>]*?)>\s*<i:Interaction.Triggers>\s*<i:EventTrigger EventName="Click">\s*<ei:CallMethodAction MethodName="'+re.escape(method)+r'"[^>]*/>\s*</i:EventTrigger>\s*</i:Interaction.Triggers>\s*</(?P=tag)>'
 s,n=re.subn(pattern,lambda m:m.group(1).rstrip()+' '+attribute+' />',s)
 assert n==1,(file,method,n)
 p.write_text(s)
def remove_namespace(file,prefix):
 p=root/file;s=p.read_text()
 assert not re.search(r'</?'+prefix+r':',s),(file,prefix)
 s,n=re.subn(r'^[ \t]*xmlns:'+prefix+r'="[^"]*"\n','',s,flags=re.M)
 assert n==1,(file,prefix,n)
 p.write_text(s)
for file,method,click in [
 ('projects/MmsWebLab/PreviewWorkspaceView.xaml','PreviousPage','PreviousPageClick'),
 ('projects/MmsWebLab/PreviewWorkspaceView.xaml','NextPage','NextPageClick'),
 ('projects/MmsWebLab/DetailPanelView.xaml','PreviousPage','PreviousPageClick'),
 ('projects/MmsWebLab/DetailPanelView.xaml','NextPage','NextPageClick'),
 ('projects/Demo.Web.Search/StandardDataFinderView.xaml','ToggleAll','ToggleAllClick'),
 ('projects/MmsWebLab/OriginalImageWindow.xaml','Close','CloseClick')]:
 replace_call(file,method,'Click="'+click+'"')
edit('projects/MmsWebLab/PreviewWorkspaceView.xaml.cs','public void PreviousPage()','private void PreviousPageClick(object sender, RoutedEventArgs args)')
edit('projects/MmsWebLab/PreviewWorkspaceView.xaml.cs','public void NextPage()','private void NextPageClick(object sender, RoutedEventArgs args)')
edit('projects/MmsWebLab/DetailPanelView.xaml.cs','        private void OnDetailKeyDown(','''        private void PreviousPageClick(object sender, RoutedEventArgs args) => Details.PreviousPage();

        private void NextPageClick(object sender, RoutedEventArgs args) => Details.NextPage();

        private void OnDetailKeyDown(''')
edit('projects/Demo.Web.Search/StandardDataFinderView.xaml.cs','using System.Windows.Controls;','using System.Windows;\nusing System.Windows.Controls;')
edit('projects/Demo.Web.Search/StandardDataFinderView.xaml.cs','        public StandardDataFinderView() => InitializeComponent();','''        public StandardDataFinderView() => InitializeComponent();

        private void ToggleAllClick(object sender, RoutedEventArgs args) => OptionsList.ToggleAll();''')
f='projects/MmsWebLab/OriginalImageWindow.xaml'
p=root/f;s=p.read_text()
s,n=re.subn(r'(x:Name="ImageViewport"[^>]*?)>\s*<i:Interaction.Triggers>\s*<i:EventTrigger EventName="MouseEnter">[\s\S]*?</i:Interaction.Triggers>',r'\1 MouseEnter="OnImageEnter" MouseLeave="OnImageLeave">',s)
assert n==1
p.write_text(s)
edit('projects/MmsWebLab/OriginalImageWindow.xaml.cs','        private void OnBrowserKey(string key)','''        private void OnImageEnter(object sender, MouseEventArgs args) => SetNavigationVisibility(Visibility.Visible);

        private void OnImageLeave(object sender, MouseEventArgs args) => SetNavigationVisibility(Visibility.Collapsed);

        private void SetNavigationVisibility(Visibility visibility)
        {
            PreviousButton.Visibility = visibility;
            NextButton.Visibility = visibility;
        }

        private void CloseClick(object sender, RoutedEventArgs args) => Close();

        private void OnBrowserKey(string key)''')
for file,prefixes in [
 ('projects/MmsWebLab/PreviewWorkspaceView.xaml',['ei']),
 ('projects/MmsWebLab/DetailPanelView.xaml',['ei','i']),
 ('projects/Demo.Web.Search/StandardDataFinderView.xaml',['ei','i']),
 ('projects/MmsWebLab/OriginalImageWindow.xaml',['ei'])]:
 for prefix in prefixes:remove_namespace(file,prefix)
f='projects/MmsWebLab/LabTheme.xaml'
for method,part in [('ScrollFirstHeader','PART_HeaderFirst'),('ScrollPreviousHeader','PART_HeaderPrevious'),('ScrollNextHeader','PART_HeaderNext'),('ScrollLastHeader','PART_HeaderLast')]:
 replace_call(f,method,'x:Name="'+part+'"')
remove_namespace(f,'ei')
f='projects/Demo.Web.Controls/CachedTabControl.cs'
edit(f,'using System.Windows.Controls;','using System.Windows.Controls;\nusing System.Windows.Controls.Primitives;')
edit(f,'        private FrameworkElement _headerPanel;','        private FrameworkElement _headerPanel;\n        private ButtonBase _headerFirst, _headerPrevious, _headerNext, _headerLast;')
edit(f,'''            base.OnApplyTemplate();
            _headerScroll''','''            DetachHeaderButtons();
            base.OnApplyTemplate();
            AttachHeaderButtons();
            _headerScroll''')
edit(f,'        public void ScrollFirstHeader()','''        private void AttachHeaderButtons()
        {
            DetachHeaderButtons();
            _headerFirst = GetTemplateChild("PART_HeaderFirst") as ButtonBase;
            _headerPrevious = GetTemplateChild("PART_HeaderPrevious") as ButtonBase;
            _headerNext = GetTemplateChild("PART_HeaderNext") as ButtonBase;
            _headerLast = GetTemplateChild("PART_HeaderLast") as ButtonBase;
            if (_headerFirst != null) _headerFirst.Click += HeaderFirstClick;
            if (_headerPrevious != null) _headerPrevious.Click += HeaderPreviousClick;
            if (_headerNext != null) _headerNext.Click += HeaderNextClick;
            if (_headerLast != null) _headerLast.Click += HeaderLastClick;
        }

        private void DetachHeaderButtons()
        {
            if (_headerFirst != null) _headerFirst.Click -= HeaderFirstClick;
            if (_headerPrevious != null) _headerPrevious.Click -= HeaderPreviousClick;
            if (_headerNext != null) _headerNext.Click -= HeaderNextClick;
            if (_headerLast != null) _headerLast.Click -= HeaderLastClick;
            _headerFirst = _headerPrevious = _headerNext = _headerLast = null;
        }

        private void HeaderFirstClick(object sender, RoutedEventArgs args) => ScrollFirstHeader();
        private void HeaderPreviousClick(object sender, RoutedEventArgs args) => ScrollPreviousHeader();
        private void HeaderNextClick(object sender, RoutedEventArgs args) => ScrollNextHeader();
        private void HeaderLastClick(object sender, RoutedEventArgs args) => ScrollLastHeader();

        public void ScrollFirstHeader()''')
edit(f,'        private void OnLoaded(object sender, RoutedEventArgs e)\n        {\n','        private void OnLoaded(object sender, RoutedEventArgs e)\n        {\n            AttachHeaderButtons();\n')
edit(f,'        private void OnUnloaded(object sender, RoutedEventArgs e) => LayoutUpdated -= OnLayoutUpdated;','''        private void OnUnloaded(object sender, RoutedEventArgs e)
        {
            LayoutUpdated -= OnLayoutUpdated;
            DetachHeaderButtons();
        }''')
f='projects/Demo.Web.Imaging/ThumbnailListBox.cs'
edit(f,'''            base.OnApplyTemplate();
            _scrollViewer''','''            base.OnApplyTemplate();
            AttachNavigation();
            UpdateNavigation();
        }

        private void AttachNavigation()
        {
            DetachNavigation();
            _scrollViewer''')
edit(f,'''            if (_last != null) _last.Click += LastClick;
            UpdateNavigation();''','''            if (_last != null) _last.Click += LastClick;''')
edit(f,'        private void OnLoaded(object sender, RoutedEventArgs e)\n        {\n','        private void OnLoaded(object sender, RoutedEventArgs e)\n        {\n            AttachNavigation();\n')
edit(f,'''            LayoutUpdated -= OnLayoutUpdated;
            _pointer.Reset();''','''            LayoutUpdated -= OnLayoutUpdated;
            DetachNavigation();
            _pointer.Reset();''')
# All remaining implicit Binding attributes were inspected in 108 source:
# read-only Text, ItemsSource, Visibility, Command, CommandParameter, and
# EventArgsConverterParameter. Existing explicit OneTime/TwoWay are untouched.
changed=[]
binding=re.compile(r'\{Binding(?:[^{}]|\{[^{}]*\})*\}')
for p in (root/'projects').rglob('*.xaml'):
 s=p.read_text()
 def mode(m):
  text=m.group(0)
  if 'Mode=' in text:return text
  changed.append((str(p.relative_to(root)),text))
  return text[:-1]+(' Mode=OneWay}' if text=='{Binding}' else ', Mode=OneWay}')
 after=binding.sub(mode,s)
 if after!=s:p.write_text(after)
for p in (root/'projects').rglob('*.xaml'):
 for node in ET.parse(p).iter():
  for attr,value in node.attrib.items():
   if '{Binding' in value:assert 'Mode=' in value,(str(p),attr,value)
print('BINDING109_EXPLICIT',len(changed),json.dumps(changed,ensure_ascii=False),flush=True)

overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z: data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
 if v.get('source')!='web':continue
 for ref in v['refs']:
  lines=(root/'projects'/ref['file']).read_text().splitlines()
  if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
  matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
  assert len(matches)==1,ref
  ref['line']=matches[0]
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'108-r3-candidate',b'109-r2-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
 s=p.read_text().replace('/tmp/integration108','/tmp/integration109').replace('/tmp/site108','/tmp/site109').replace('/tmp/mms108.zip','/tmp/mms109.zip').replace('INTEGRATED108_PASS','INTEGRATED109_PASS')
 p.write_text(s)
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms109.zip')),(integration,Path('/tmp/integration109.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH109_PASS',flush=True)
