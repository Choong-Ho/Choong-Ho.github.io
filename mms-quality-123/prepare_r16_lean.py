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
edit('projects/MmsWebLab/ChartPanelView.xaml',[('    x:Name="ChartRoot">\n    <StackPanel>', '    x:Name="ChartRoot">\n    <UserControl.Resources>\n        <!-- The legend may contain 36 groups. Keep native CheckBox input and\n             automation, but do not instantiate the default decorative template\n             for every item. The view-model supplies the checked glyph. -->\n        <Style x:Key="SeriesVisibilityCheckBox" TargetType="CheckBox">\n            <Setter Property="IsTabStop" Value="True"/>\n            <Setter Property="Template">\n                <Setter.Value>\n                    <ControlTemplate TargetType="CheckBox">\n                        <Grid Background="Transparent">\n                            <VisualStateManager.VisualStateGroups>\n                                <VisualStateGroup x:Name="FocusStates">\n                                    <VisualState x:Name="Unfocused"/>\n                                    <VisualState x:Name="Focused"><Storyboard><DoubleAnimation Storyboard.TargetName="LegendFocus" Storyboard.TargetProperty="Opacity" To="1" Duration="0:0:0"/></Storyboard></VisualState>\n                                </VisualStateGroup>\n                            </VisualStateManager.VisualStateGroups>\n                            <ContentPresenter Content="{TemplateBinding Content}" Margin="2,1"/>\n                            <Border x:Name="LegendFocus" BorderBrush="{StaticResource LabAccent}" BorderThickness="1" Opacity="0" IsHitTestVisible="False"/>\n                        </Grid>\n                    </ControlTemplate>\n                </Setter.Value>\n            </Setter>\n        </Style>\n    </UserControl.Resources>\n    <StackPanel>'), ('                        <CheckBox IsChecked="{Binding IsVisible, Mode=TwoWay}" Margin="0,2,12,2"', '                        <CheckBox Style="{StaticResource SeriesVisibilityCheckBox}" IsChecked="{Binding IsVisible, Mode=TwoWay}" Margin="0,2,12,2"'), ('                                <Border Width="14" Height="4" Background="{Binding Swatch, Mode=OneTime}" Margin="0,0,4,0" VerticalAlignment="Center"/>', '                                <TextBlock Text="{Binding VisibilityGlyph, Mode=OneWay}" Foreground="{Binding Swatch, Mode=OneTime}" FontSize="13" Width="18" VerticalAlignment="Center"/>')])
edit('projects/Demo.Web.Visualization/DistributionPlot.cs',[('            public double DisplayOpacity => _visible ? 1 : .45;', '            public double DisplayOpacity => _visible ? 1 : .45;\n            public string VisibilityGlyph => _visible ? "■" : "□";'), ('                OnPropertyChanged(nameof(DisplayOpacity));', '                OnPropertyChanged(nameof(DisplayOpacity));\n                OnPropertyChanged(nameof(VisibilityGlyph));'), ('        private void NotifyAxes(bool indexChanged = false)', '        private void NotifyAxes(bool indexChanged = false, bool legendChanged = true)'), ('            OnPropertyChanged(nameof(SeriesLegendVisibility));\n            OnPropertyChanged(nameof(SeriesLegend));', '            if (indexChanged || legendChanged)\n            {\n                OnPropertyChanged(nameof(SeriesLegendVisibility));\n                OnPropertyChanged(nameof(SeriesLegend));\n            }'), ('            bool wasSpatial = IsSpatialSeries;\n            bool groupMode = value == "GroupLine" || IsSpatialMode(value);', '            bool wasSpatial = IsSpatialSeries;\n            bool wasGroupSeries = IsGroupSeries;\n            bool groupMode = value == "GroupLine" || IsSpatialMode(value);'), ('            NotifyAxes();\n        }\n        #endregion', '            NotifyAxes(legendChanged: wasGroupSeries != groupMode);\n        }\n        #endregion')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
key='review-Demo.Web.Visualization/DistributionPlot.cs'
file='Demo.Web.Visualization/DistributionPlot.cs'
text=a[key]['desc']+' 다수의 범례는 전용 경량 CheckBox 템플릿 및 표시 glyph를 사용하고 그룹 모드 안에서 동일 범례 목록의 갱신을 생략한다.'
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
print('R16_LEAN_PRODUCT_AND_TEST_FILES',sorted(set(changed)),added)
