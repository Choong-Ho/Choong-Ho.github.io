from pathlib import Path
import sys, zipfile, json, xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[];added=[]
def edit(f,pairs):
    path=root/f;s=path.read_text()
    for a,b in pairs:
        assert s.count(a)==1,(f,a,s.count(a));s=s.replace(a,b,1)
    path.write_text(s);changed.append(f)
    if path.suffix in ('.xaml','.csproj'):ET.fromstring(s)
def add(f,s):
    path=root/f;assert not path.exists();path.write_text(s);added.append(f)

edit('projects/MmsWebLab/ChartPanelView.xaml',[
('    xmlns:viz="clr-namespace:MmsWebLab;assembly=Demo.Web.Visualization"', '    xmlns:viz="clr-namespace:MmsWebLab;assembly=Demo.Web.Visualization"\n    xmlns:local="clr-namespace:MmsWebLab"'),
('            <Setter Property="IsTabStop" Value="True"/>','            <Setter Property="IsTabStop" Value="True"/>\n            <Setter Property="Margin" Value="0,2,12,2"/>'),
('                        <Grid Background="Transparent">','                        <Grid Background="Transparent" DataContext="{TemplateBinding Content}">'),
('                            <ContentPresenter Content="{TemplateBinding Content}" Margin="2,1"/>', '''                            <Grid.ColumnDefinitions><ColumnDefinition Width="18"/><ColumnDefinition Width="Auto"/></Grid.ColumnDefinitions>
                            <TextBlock Text="{Binding VisibilityGlyph, Mode=OneWay}" Foreground="{Binding Swatch, Mode=OneTime}" FontSize="13" Margin="2,1,0,1" VerticalAlignment="Center"/>
                            <TextBlock Grid.Column="1" Text="{Binding Name, Mode=OneTime}" Opacity="{Binding DisplayOpacity, Mode=OneWay}" FontSize="11" Margin="0,1,2,1" VerticalAlignment="Center"/>'''),
('                            <Border x:Name="LegendFocus"','                            <Border Grid.ColumnSpan="2" x:Name="LegendFocus"'),
('''            <ItemsControl ItemsSource="{Binding Plot.SeriesLegend, Mode=OneWay}" a11y:BrowserAccessibility.Name="다중 시리즈 범례">
                <ItemsControl.ItemsPanel><ItemsPanelTemplate><WrapPanel/></ItemsPanelTemplate></ItemsControl.ItemsPanel>
                <ItemsControl.ItemTemplate>
                    <DataTemplate>
                        <CheckBox Style="{StaticResource SeriesVisibilityCheckBox}" IsChecked="{Binding IsVisible, Mode=TwoWay}" Margin="0,2,12,2"
                                  a11y:BrowserAccessibility.Name="{Binding ToggleName, Mode=OneTime}">
                            <StackPanel Orientation="Horizontal" Opacity="{Binding DisplayOpacity, Mode=OneWay}">
                                <TextBlock Text="{Binding VisibilityGlyph, Mode=OneWay}" Foreground="{Binding Swatch, Mode=OneTime}" FontSize="13" Width="18" VerticalAlignment="Center"/>
                                <TextBlock Text="{Binding Name, Mode=OneTime}" FontSize="11" VerticalAlignment="Center"/>
                            </StackPanel>
                        </CheckBox>
                    </DataTemplate>
                </ItemsControl.ItemTemplate>
            </ItemsControl>''','''            <local:SeriesLegendItemsControl ItemsSource="{Binding Plot.SeriesLegend, Mode=OneWay}"
                                            ItemContainerStyle="{StaticResource SeriesVisibilityCheckBox}"
                                            a11y:BrowserAccessibility.Name="다중 시리즈 범례">
                <local:SeriesLegendItemsControl.ItemsPanel><ItemsPanelTemplate><WrapPanel/></ItemsPanelTemplate></local:SeriesLegendItemsControl.ItemsPanel>
            </local:SeriesLegendItemsControl>''')])
# The item container itself is a native checkbox; no generated presenter around it.
f='projects/MmsWebLab/ChartPanelView.xaml.cs'
s=(root/f).read_text()
assert s.endswith('}\n')
s=s[:-2]+'''
    // View-only container adaptation. The Plot remains the single display-selection authority.
    // Use the native CheckBox itself as the item container, not a presenter around a template.
    public sealed class SeriesLegendItemsControl : ItemsControl
    {
        protected override DependencyObject GetContainerForItemOverride()
        {
            var box = new CheckBox();
            VisualLifetimeProbe.Track("SeriesLegendCheckBox", box);
            return box;
        }

        protected override void PrepareContainerForItemOverride(DependencyObject element, object item)
        {
            base.PrepareContainerForItemOverride(element, item);
            if (element is CheckBox box && item is DistributionPlot.SeriesLegendEntry entry)
            {
                box.Content = entry;
                box.SetBinding(CheckBox.IsCheckedProperty, new Binding(nameof(DistributionPlot.SeriesLegendEntry.IsVisible))
                {
                    Source = entry,
                    Mode = BindingMode.TwoWay
                });
                BrowserAccessibility.SetName(box, entry.ToggleName);
            }
        }

        protected override void ClearContainerForItemOverride(DependencyObject element, object item)
        {
            if (element is CheckBox box)
            {
                // Remove the old two-way binding before clearing the content or checked state.
                BrowserAccessibility.SetName(box, string.Empty);
                box.ClearValue(CheckBox.IsCheckedProperty);
                box.ClearValue(ContentControl.ContentProperty);
            }
            base.ClearContainerForItemOverride(element, item);
        }
    }
}
'''
(root/f).write_text(s);changed.append(f)
# Reflect the native toggle state in the accessibility mirror, including changes from the VM.
edit('projects/Demo.Web.Foundation/BrowserAccessibility.cs',[
('            element.IsEnabledChanged -= OnEnabledChanged;', '''            element.IsEnabledChanged -= OnEnabledChanged;
            if (element is CheckBox oldCheck)
            {
                oldCheck.Checked -= OnToggleChanged;
                oldCheck.Unchecked -= OnToggleChanged;
                oldCheck.Indeterminate -= OnToggleChanged;
            }'''),
('                element.IsEnabledChanged += OnEnabledChanged;', '''                element.IsEnabledChanged += OnEnabledChanged;
                if (element is CheckBox check)
                {
                    check.Checked += OnToggleChanged;
                    check.Unchecked += OnToggleChanged;
                    check.Indeterminate += OnToggleChanged;
                }'''),
('        private static void OnEnabledChanged(DependencyObject sender, DependencyPropertyChangedEventArgs args) => Apply((FrameworkElement)sender);','''        private static void OnEnabledChanged(DependencyObject sender, DependencyPropertyChangedEventArgs args) => Apply((FrameworkElement)sender);
        private static void OnToggleChanged(object sender, RoutedEventArgs args) => Apply((FrameworkElement)sender);'''),
('element is TextBox ? "native-input" : element is ButtonBase ? "button" : "group";','element is TextBox ? "native-input" : element is CheckBox ? "checkbox" : element is ButtonBase ? "button" : "group";'),
('            string disabled = role == "button" || role == "combobox" ? (element.IsEnabled ? "false" : "true") : "";','''            string disabled = role == "button" || role == "combobox" || role == "checkbox" ? (element.IsEnabled ? "false" : "true") : "";
            string checkedState = element is CheckBox checkBox ? (checkBox.IsChecked == true ? "true" : checkBox.IsChecked == false ? "false" : "mixed") : "";'''),
('const root = $0, name = $1, role = $2, expanded = $3, disabled = $4, value = $5;', 'const root = $0, name = $1, role = $2, expanded = $3, disabled = $4, value = $5, checkedState = $6;'),
("'aria-controls','aria-description']", "'aria-controls','aria-description','aria-checked']"),
("                    if (disabled) node.setAttribute('aria-disabled', disabled);","                    if (disabled) node.setAttribute('aria-disabled', disabled);\n                    if (checkedState) node.setAttribute('aria-checked', checkedState);"),
('})();", root, name, role, expanded, disabled, value);','})();", root, name, role, expanded, disabled, value, checkedState);')])
# Timing is opt-in and carries no references to a Report or UI control.
edit('projects/Demo.Web.Visualization/DistributionPlot.cs',[
('        public int RetainedRasterBytes =>','        public static bool TraceModeTransitions { get; set; }\n        public int RetainedRasterBytes =>'),
('                OnPropertyChanged(nameof(SeriesLegendVisibility));\n                OnPropertyChanged(nameof(SeriesLegend));','''                long legendStart = TraceModeTransitions ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;
                OnPropertyChanged(nameof(SeriesLegendVisibility));
                OnPropertyChanged(nameof(SeriesLegend));
                if (TraceModeTransitions)
                    Console.WriteLine(FormattableString.Invariant($"MMS_CHART_LEGEND_NOTIFY {_displayMode} {System.Diagnostics.Stopwatch.GetElapsedTime(legendStart).TotalMilliseconds:F3}"));'''),
('            bool wasSpatial = IsSpatialSeries;\n            bool wasGroupSeries', '            bool trace = TraceModeTransitions;\n            long begin = trace ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;\n            bool wasSpatial = IsSpatialSeries;\n            bool wasGroupSeries'),
('            if (wasSpatial || projection != null) RebuildFocusCounts();\n            RenderBase();','''            if (wasSpatial || projection != null) RebuildFocusCounts();
            long renderStart = trace ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;
            RenderBase();
            long renderEnd = trace ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;'''),
('            NotifyAxes(legendChanged: wasGroupSeries != groupMode);','''            long selectionEnd = trace ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;
            NotifyAxes(legendChanged: wasGroupSeries != groupMode);
            if (trace)
            {
                var elapsed = System.Diagnostics.Stopwatch.GetElapsedTime(selectionEnd).TotalMilliseconds;
                Console.WriteLine(FormattableString.Invariant($"MMS_CHART_MODE {value} {System.Diagnostics.Stopwatch.GetElapsedTime(begin, renderStart).TotalMilliseconds:F3} {System.Diagnostics.Stopwatch.GetElapsedTime(renderStart, renderEnd).TotalMilliseconds:F3} {System.Diagnostics.Stopwatch.GetElapsedTime(renderEnd, selectionEnd).TotalMilliseconds:F3} {elapsed:F3}"));
            }''')])
edit('projects/MmsWebLab.Browser/RuntimeDiagnostics.cs',[
('        [JSExport]\n        public static int RetainedRasterBytes()', '        [JSExport]\n        public static void TraceChartModeTransitions(bool enabled) => MmsWebLab.DistributionPlot.TraceModeTransitions = enabled;\n\n        [JSExport]\n        public static int RetainedRasterBytes()')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
key='review-Demo.Web.Visualization/DistributionPlot.cs'
file='Demo.Web.Visualization/DistributionPlot.cs'
text=a[key]['desc']+' 범례 항목 자체를 native CheckBox 컨테이너로 사용하고 중복 presenter와 패널을 제거한다. 표시 상태는 기존 Plot 권위와 양방향 연결하며 재사용 시 바인딩을 해제한다. 명시적 진단에서만 렌더·선택·동기 알림 시간을 분리 기록한다.'
a[key]['desc']=text;reviews[file]['description']=text
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines();hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
    for n in added:out.writestr(n,(root/n).read_bytes())
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2));z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R16_DIRECT_PRODUCT_AND_TEST_FILES',sorted(set(changed)),added)
