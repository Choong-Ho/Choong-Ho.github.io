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
edit('projects/MmsWebLab.Browser/wwwroot/index.html','108-r3-candidate','109-r1-candidate',3)
edit('verification/build_candidate.sh','CANDIDATE108_BUILD_PASS','CANDIDATE109_BUILD_PASS')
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
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'108-r3-candidate',b'109-r1-candidate')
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
