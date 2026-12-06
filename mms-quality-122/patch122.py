from pathlib import Path
import sys, zipfile, json, re, xml.etree.ElementTree as ET
root, integration = map(Path,sys.argv[1:3])
def edit(rel,old,new,count=1):
    p=root/rel;s=p.read_text();assert s.count(old)==count,(rel,old[:90],s.count(old));p.write_text(s.replace(old,new))
def replace(rel,new):
    p=root/rel;assert p.is_file(),rel;p.write_text(new)
P='projects/'
# The synthetic measurement grid represents variable measurement sites, not 100% defective dies.
edit(P+'Demo.Web.Core/Measurement.cs', '''        public int X => (Id / 40) % 4;

        public int Y => (Id / 40) % 16 / 4;''','''        // 합성 계측 위치: Die별 1~6개 위치를 여러 측정 반복이 공유한다.
        // 측정 건수, 공간 위치 개수 및 불량 개수는 서로 다른 개념이다.
        public int SiteCount => 1 + (Die + Lot * 3) % 6;
        public int SiteIndex => (Id / 40) % SiteCount;
        private int GridIndex => (SiteIndex * 5 + Die * 3 + Lot) % 16;
        public int X => GridIndex % 4;
        public int Y => GridIndex / 4;

        // 실제 MMS 판정 기준이 아닌 시연용 주의 위치. 정상 위치가 대부분이며 일부 Die만 표시한다.
        public bool IsWeakPoint => (Die % 7 == 2 && SiteIndex < 2) ||
            (Die % 4 == 1 && SiteIndex == 0);''')
edit(P+'Demo.Web.Core/MapCoordinates.cs','''            int index = die ? row.Id / 640 % 4 : row.Y * 4 + row.X;''','''            if (die)
            {
                // Wafer에서 선택한 측정 위치와 Die 확대 화면이 동일 공간 위치를 가리킨다.
                return region;
            }
            int index = row.Y * 4 + row.X;''')
edit(P+'Demo.Web.Visualization/WaferMapViewModel.cs','''                            DrawPoint(bitmap, x, y, RasterColor.FromRgb(0x354739u), 3, false);
                            DrawPoint(bitmap, x, y, RasterColor.FromRgb(0xf8f7f2u), 2, false);''','''                            // 계측점 자체를 결함으로 표현하지 않는다. 합성 주의 위치만 별도 색상/크기로 구분한다.
                            bool weak = sample.First.IsWeakPoint;
                            DrawPoint(bitmap, x, y, RasterColor.FromRgb(weak ? 0x963c23u : 0x536879u), weak ? 4 : 2, false);
                            DrawPoint(bitmap, x, y, RasterColor.FromRgb(weak ? 0xf7b75cu : 0xf8fafcu), weak ? 2 : 1, false);''')
edit(P+'MmsWebLab/ReportView.xaml','''                    Content="측정 위치 표시"''','''                    Content="측정 위치 표시"''')
edit(P+'MmsWebLab/ReportView.xaml','''                    Margin="6,4" />
            </WrapPanel>
            <Border''','''                    Margin="6,4" />
                <TextBlock Text="○ 일반 계측 위치   ● 주황색: 합성 주의 위치 (Weak point)"
                           Foreground="{StaticResource LabMuted}" TextWrapping="Wrap" Margin="4"/>
            </WrapPanel>
            <Border''')
# Four independent, resolution-consistent synthetic pattern families, not customer images.
replace(P+'Demo.Web.Core/SyntheticPixel.cs','''using System;

namespace IndependentDemo.Core
{
    public static class SyntheticPixel
    {
        // 66차의 독립 이미지 시연과 같은 네 가지 형태를 C#으로 재구성한다.
        // 동일 계측 ID의 썸네일과 확대 이미지에 같은 정규화 좌표/패턴을 사용한다.
        public static uint Seed(Measurement row) => unchecked((uint)row.Id * 2654435761u + 17);
        public static string PatternName(Measurement row) => (row.Id / 2 % 4) switch
        {
            0 => "Vertical line", 1 => "Horizontal line", 2 => "Contact array", _ => "Segmented line"
        };

        public static int Sample(Measurement row, int x, int y, int size)
        {
            uint seed = Seed(row);
            int type = row.Id / 2 % 4;
            double u = (x + 0.5) / size;
            double v = (y + 0.5) / size;
            double pitch = 5 + (seed % 4);
            double phase = ((seed >> 9) & 255) / 255.0 * 0.2;
            double skew = ((int)((seed >> 17) & 255) - 128) / 1280.0;
            double px = (type == 1 ? v + skew * u : u + skew * v) * pitch + phase;
            double py = v * 7;
            double fx = px - Math.Floor(px);
            double fy = py - Math.Floor(py);
            double half = 0.15 + ((seed >> 4) & 15) / 100.0;
            double distance = Math.Abs(fx - 0.5);
            bool feature = distance < half;
            if (type == 2)
            {
                double a = distance / half, b = (fy - 0.5) / 0.28;
                feature = a * a + b * b < 1;
            }
            else if (type == 3)
            {
                double shifted = px - 0.28;
                double sx = Math.Abs(shifted - Math.Floor(shifted) - 0.5);
                feature = v < 0.44 ? feature : v > 0.56 ? sx < half :
                    fx > 0.32 && fx < 0.9;
            }

            // 약한 계측 위치는 일부 ID에만 작은 국소 변형을 준다. 실제 결함 데이터가 아니다.
            double dx = u - (0.3 + (seed & 15) / 40.0), dy = v - 0.5;
            if (row.IsWeakPoint && dx * dx + dy * dy < 0.0025) feature = !feature;
            uint noise = unchecked(seed + (uint)(u * 2048) * 747796405u + (uint)(v * 2048) * 2891336453u);
            noise ^= noise >> 16;
            int edge = (int)Math.Clamp((half - distance) * 220, 0, 40);
            int value = (feature ? 150 + edge : 42 + (int)(v * 35)) + (int)(noise & 31) - 15;
            return Math.Clamp(value, 0, 255);
        }
    }
}
''')
edit(P+'Demo.Web.Imaging/SyntheticImage.cs','''            var stripes = new int[size];
            for (int x = 0; x < size; x++)
            {
                stripes[x] = SyntheticPixel.Stripe(row, x, size);
            }

            uint seed = SyntheticPixel.Seed(row);
''','')
edit(P+'Demo.Web.Imaging/SyntheticImage.cs','SyntheticPixel.Sample(seed, offset + x, stripes[x])','SyntheticPixel.Sample(row, x, y, size)')
edit(P+'Demo.Web.Imaging/MeasureDataInfo.cs','''        public string CDText => $"{Data.CD:F3}";''','''        public string CDText => $"{Data.CD:F3}";

        public string PatternName => SyntheticPixel.PatternName(Data);
        public string ImageCaption => $"{CDText} · {PatternName}";''')
edit(P+'Demo.Web.Imaging/ThumbnailCell.xaml','''                <RowDefinition Height="Auto"/>
                <RowDefinition Height="90"/>
                <RowDefinition Height="Auto"/>''','''                <RowDefinition Height="Auto"/>
                <RowDefinition Height="90"/>
                <RowDefinition Height="Auto"/>
                <RowDefinition Height="Auto"/>''')
edit(P+'Demo.Web.Imaging/ThumbnailCell.xaml','''            <Grid Grid.Row="2" Margin="0,4,0,0">''','''            <TextBlock Grid.Row="2" Text="{Binding ImageCaption, Mode=OneWay}" FontSize="10" TextWrapping="Wrap"/>
            <Grid Grid.Row="3" Margin="0,4,0,0">''')
edit(P+'Demo.Web.Imaging/ThumbnailCell.xaml','Height="156"','Height="176"')
# WPF-style dedicated selected and unselected header resources, retaining native TabItem contract.
edit(P+'Demo.Web.Controls/CachedTabControl.cs','''        public static readonly DependencyProperty TabHeaderTemplateProperty''','''        public static readonly DependencyProperty TabHeaderStyleProperty = DependencyProperty.Register(
            nameof(TabHeaderStyle), typeof(Style), typeof(CachedTabControl), new PropertyMetadata(null));

        public Style TabHeaderStyle
        {
            get => (Style)GetValue(TabHeaderStyleProperty);
            set => SetValue(TabHeaderStyleProperty, value);
        }

        public static readonly DependencyProperty TabHeaderTemplateProperty''')
edit(P+'Demo.Web.Controls/CachedTabControl.cs','''                        HeaderTemplate = TabHeaderTemplate,
                        Tag = entry.Key,''','''                        HeaderTemplate = TabHeaderTemplate,
                        Style = TabHeaderStyle,
                        Tag = entry.Key,''')
edit(P+'MmsWebLab/LabTheme.xaml','''    <imaging:ThumbnailSelectionBrushConverter''','''    <!-- 원본 WPF의 선택/비선택 헤더와 닫기 계약을 독립 리소스로 재구성한다.
         OpenSilver 3.3.3의 TabItem native named parts를 사용한다. -->
    <Style x:Key="ReportTabItemStyle" TargetType="controls:CachedTabItem">
        <Setter Property="Background" Value="#EDF0F4"/>
        <Setter Property="Foreground" Value="#334155"/>
        <Setter Property="Template">
            <Setter.Value>
                <ControlTemplate TargetType="controls:CachedTabItem">
                    <Grid>
                        <VisualStateManager.VisualStateGroups>
                            <VisualStateGroup x:Name="CommonStates">
                                <VisualState x:Name="Normal"/>
                                <VisualState x:Name="MouseOver"><Storyboard><DoubleAnimation Storyboard.TargetName="HoverLine" Storyboard.TargetProperty="Opacity" To="1" Duration="0:0:0"/></Storyboard></VisualState>
                                <VisualState x:Name="Disabled"><Storyboard><DoubleAnimation Storyboard.TargetName="UnselectedBorder" Storyboard.TargetProperty="Opacity" To="0.5" Duration="0:0:0"/></Storyboard></VisualState>
                            </VisualStateGroup>
                            <VisualStateGroup x:Name="SelectionStates"><VisualState x:Name="Selected"/><VisualState x:Name="Unselected"/></VisualStateGroup>
                            <VisualStateGroup x:Name="FocusStates">
                                <VisualState x:Name="Focused"><Storyboard><DoubleAnimation Storyboard.TargetName="FocusVisualElement" Storyboard.TargetProperty="Opacity" To="1" Duration="0:0:0"/></Storyboard></VisualState>
                                <VisualState x:Name="Unfocused"/>
                            </VisualStateGroup>
                        </VisualStateManager.VisualStateGroups>
                        <Grid x:Name="TemplateTopSelected" Visibility="Collapsed" Background="White">
                            <Border BorderThickness="1,0,1,0" BorderBrush="#9DA7B8" Background="White" CornerRadius="3,3,0,0">
                                <StackPanel>
                                    <Border Height="3" Background="#0C74C5" CornerRadius="3,3,0,0"/>
                                    <ContentControl x:Name="HeaderTopSelected" Margin="{TemplateBinding Padding}" Foreground="#133E65" IsTabStop="False" FontWeight="SemiBold"/>
                                </StackPanel>
                            </Border>
                        </Grid>
                        <Grid x:Name="TemplateTopUnselected" Visibility="Collapsed">
                            <Border x:Name="UnselectedBorder" Background="#E9EBF0" BorderBrush="#BCC7D3" BorderThickness="1" CornerRadius="3,3,0,0">
                                <StackPanel>
                                    <Border x:Name="HoverLine" Height="2" Background="#428DC7" Opacity="0"/>
                                    <ContentControl x:Name="HeaderTopUnselected" Margin="{TemplateBinding Padding}" Foreground="#475569" IsTabStop="False"/>
                                </StackPanel>
                            </Border>
                        </Grid>
                        <Border x:Name="FocusVisualElement" BorderBrush="#0C74C5" BorderThickness="1" Margin="2" Opacity="0" IsHitTestVisible="False"/>
                    </Grid>
                </ControlTemplate>
            </Setter.Value>
        </Setter>
        <Setter Property="BorderBrush" Value="#AEBBC9"/>
        <Setter Property="BorderThickness" Value="1"/>
        <Setter Property="Padding" Value="12,5"/>
        <Setter Property="Margin" Value="1,0"/>
        <Setter Property="FontSize" Value="13"/>
        <Setter Property="FontFamily" Value="Segoe UI"/>
    </Style>
    <PathGeometry x:Key="TabCloseGeometry">
        <PathFigure StartPoint="1,1"><LineSegment Point="9,9"/></PathFigure>
        <PathFigure StartPoint="9,1"><LineSegment Point="1,9"/></PathFigure>
    </PathGeometry>
    <Style x:Key="ReportTabCloseStyle" TargetType="Button">
        <Setter Property="Width" Value="24"/>
        <Setter Property="Height" Value="24"/>
        <Setter Property="Background" Value="Transparent"/>
        <Setter Property="Template">
            <Setter.Value>
                <ControlTemplate TargetType="Button">
                    <Grid Background="Transparent">
                    <Border x:Name="CloseSurface" Background="#DCE6F1" Opacity="0" CornerRadius="3"/>
                        <VisualStateManager.VisualStateGroups>
                            <VisualStateGroup x:Name="CommonStates">
                                <VisualState x:Name="Normal"/>
                                <VisualState x:Name="MouseOver"><Storyboard><DoubleAnimation Storyboard.TargetName="CloseSurface" Storyboard.TargetProperty="Opacity" To="1" Duration="0:0:0"/></Storyboard></VisualState>
                                <VisualState x:Name="Pressed"><Storyboard><DoubleAnimation Storyboard.TargetName="CloseSurface" Storyboard.TargetProperty="Opacity" To="0.65" Duration="0:0:0"/></Storyboard></VisualState>
                            </VisualStateGroup>
                        </VisualStateManager.VisualStateGroups>
                        <Path Data="{StaticResource TabCloseGeometry}" Stroke="#475569" StrokeThickness="1.7" Width="10" Height="10" Stretch="Uniform" VerticalAlignment="Center" HorizontalAlignment="Center"/>
                    </Grid>
                </ControlTemplate>
            </Setter.Value>
        </Setter>
    </Style>
    <DataTemplate x:Key="ReportTabHeaderTemplate">
        <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
            <TextBlock Text="{Binding Title, Mode=OneTime}" VerticalAlignment="Center" Margin="0,0,8,0"/>
            <Button Content="×" Style="{StaticResource ReportTabCloseStyle}" Visibility="{Binding CloseVisibility, Mode=OneTime}"
                    Command="{Binding CloseCommand, Mode=OneTime}" CommandParameter="{Binding Key, Mode=OneTime}"
                    a11y:BrowserAccessibility.Name="탭 닫기"/>
        </StackPanel>
    </DataTemplate>
    <imaging:ThumbnailSelectionBrushConverter''')
edit(P+'MmsWebLab/MainPage.xaml','''                        <local:CachedReportTabControl.TabHeaderTemplate>
                            <DataTemplate>
                                <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
                                    <TextBlock Text="{Binding Title, Mode=OneTime}" VerticalAlignment="Center" Margin="0,0,5,0"/>
                                    <Button Content="×" Visibility="{Binding CloseVisibility, Mode=OneTime}"
                                            Command="{Binding CloseCommand, Mode=OneTime}" CommandParameter="{Binding Key, Mode=OneTime}"
                                            MinHeight="22" Width="24" Padding="0" BorderThickness="0"
                                            a11y:BrowserAccessibility.Name="탭 닫기"/>
                                </StackPanel>
                            </DataTemplate>
                        </local:CachedReportTabControl.TabHeaderTemplate>''','''                        <local:CachedReportTabControl.TabHeaderTemplate>
                            <DataTemplate>
                                <ContentControl Content="{Binding Mode=OneWay}" ContentTemplate="{StaticResource ReportTabHeaderTemplate}"/>
                            </DataTemplate>
                        </local:CachedReportTabControl.TabHeaderTemplate>''')
edit(P+'MmsWebLab/MainPage.xaml','''                        Style="{StaticResource ScrollableReportTabs}"''','''                        Style="{StaticResource ScrollableReportTabs}"
                        TabHeaderStyle="{StaticResource ReportTabItemStyle}"''')
# WPF original horizontal-navigation template presents first/prev/next/last at the edges.
p=root/(P+'MmsWebLab/LabTheme.xaml');s=p.read_text()
start=s.index('                    <Grid>',s.index('x:Key="ThumbnailNavigationListStyle"'));end=s.index('                    </Grid>',start)+len('                    </Grid>')
s=s[:start]+'''                    <Grid Background="#F1F4F7">
                        <Grid.ColumnDefinitions>
                            <ColumnDefinition Width="Auto"/>
                            <ColumnDefinition Width="*"/>
                            <ColumnDefinition Width="Auto"/>
                        </Grid.ColumnDefinitions>
                        <StackPanel Grid.Column="0" Orientation="Horizontal" VerticalAlignment="Center"
                                    Visibility="{Binding LeftNavigation, RelativeSource={RelativeSource TemplatedParent}, Mode=OneWay}">
                            <controls:PathRepeatButton x:Name="PART_ScrollFirst" Style="{StaticResource NavigationStyle}"
                                Data="{StaticResource NavigateFirst}" Width="25" Height="44" PathMargin="7,12"
                                Background="#E1E8EF" PathColor="#34516A" PathBgOpacity="1" a11y:BrowserAccessibility.Name="처음 썸네일"/>
                            <controls:PathRepeatButton x:Name="PART_ScrollPrevious" Style="{StaticResource NavigationStyle}"
                                Data="{StaticResource NavigatePrevious}" Width="25" Height="44" PathMargin="7,12"
                                Background="#E1E8EF" PathColor="#34516A" PathBgOpacity="1" a11y:BrowserAccessibility.Name="이전 썸네일"/>
                        </StackPanel>
                        <ScrollViewer x:Name="ScrollViewer" Grid.Column="1" HorizontalScrollBarVisibility="Hidden"
                                      VerticalScrollBarVisibility="Disabled" Padding="0"><ItemsPresenter/></ScrollViewer>
                        <StackPanel Grid.Column="2" Orientation="Horizontal" VerticalAlignment="Center"
                                    Visibility="{Binding RightNavigation, RelativeSource={RelativeSource TemplatedParent}, Mode=OneWay}">
                            <controls:PathRepeatButton x:Name="PART_ScrollNext" Style="{StaticResource NavigationStyle}"
                                Data="{StaticResource NavigateNext}" Width="25" Height="44" PathMargin="7,12"
                                Background="#E1E8EF" PathColor="#34516A" PathBgOpacity="1" a11y:BrowserAccessibility.Name="다음 썸네일"/>
                            <controls:PathRepeatButton x:Name="PART_ScrollLast" Style="{StaticResource NavigationStyle}"
                                Data="{StaticResource NavigateLast}" Width="25" Height="44" PathMargin="7,12"
                                Background="#E1E8EF" PathColor="#34516A" PathBgOpacity="1" a11y:BrowserAccessibility.Name="마지막 썸네일"/>
                        </StackPanel>
                    </Grid>'''+s[end:]
# Preserve reserved navigation width to avoid visibility/layout oscillation.
# Adapt the shared WPF palette, not company XAML bytes.
for old,new in [('#293229','#273341'),('#5C695E','#526477'),('#F8F7F2','#FFFFFF'),('#EFF0E8','#E9EBF0'),('#BCC3B6','#BBC7D3'),('#354739','#0C74C5')]:
    s=s.replace(old,new)
s=s.replace('SelectedBrush="{StaticResource LabPanel}"','SelectedBrush="#B1D6F0"')
s=s.replace('Value="Arial"','Value="Segoe UI"')

s=s.replace('<ColumnDefinition Width="Auto"/>\n                            <ColumnDefinition Width="*"/>\n                            <ColumnDefinition Width="Auto"/>\n                        </Grid.ColumnDefinitions>\n                        <StackPanel Grid.Column="0" Orientation="Horizontal"','<ColumnDefinition Width="50"/>\n                            <ColumnDefinition Width="*"/>\n                            <ColumnDefinition Width="50"/>\n                        </Grid.ColumnDefinitions>\n                        <StackPanel Grid.Column="0" Orientation="Horizontal"')
p.write_text(s)
edit(P+'Demo.Web.Imaging/ThumbnailView.xaml','Height="224"','Height="244"')
edit(P+'MmsWebLab/LabTheme.xaml','<Setter Property="Height" Value="232"/>','<Setter Property="Height" Value="252"/>')
# Chart appearance changes reuse the same point index and ID selection, no dataset recreation.
edit(P+'Demo.Web.Visualization/DistributionPlot.cs','''        public int PointCount => _index.Bins.Count;''','''        public int PointCount => _index.Bins.Count;

        public IReadOnlyList<string> DisplayModes { get; } = new[] { "Point", "Line", "DigitalLine", "Impuls" };
        private string _displayMode = "Point";
        public string DisplayMode
        {
            get => _displayMode;
            set
            {
                if (_disposed || value == _displayMode || (value != "Point" && value != "Line" &&
                    value != "DigitalLine" && value != "Impuls")) return;
                _displayMode = value;
                RenderBase();
                OnPropertyChanged(nameof(DisplayMode));
            }
        }''')
edit(P+'Demo.Web.Visualization/DistributionPlot.cs','''            var bitmap = _baseSurface ??= NewBitmap();
            Array.Fill''','''            RenderBase();
            Statistics = $"n={count:N0} · μ {index.Mean:F3} / 픽셀 {PointCount:N0}";
            OnPropertyChanged(nameof(Statistics));
        }

        // 표현만 전환한다. 각 픽셀의 실제 ID와 선택 계층은 동일하게 유지한다.
        // Line/DigitalLine은 화면 X 버킷별 가중 평균이며 모든 원시점은 아래에 표시한다.
        private void RenderBase()
        {
            var bitmap = _baseSurface ??= NewBitmap();
            Array.Fill''')
edit(P+'Demo.Web.Visualization/DistributionPlot.cs','''            foreach (var key in _index.Bins.Keys)
            {
                Draw(bitmap, key, 1, point);
            }

            bitmap.Publish();''','''            if (_displayMode != "Point")
            {
                var sums = new long[Width];
                var counts = new int[Width];
                foreach (var key in _index.Bins.Keys)
                {
                    int x = key % Width, y = key / Width;
                    _index.Bins.TryGetValue(key, out var ids);
                    sums[x] += (long)y * ids.Count;
                    counts[x] += ids.Count;
                }
                int previous = -1, previousY = 0;
                int ink = RasterColor.FromRgb(0x285d89u);
                for (int x = 0; x < Width; x++)
                {
                    if (counts[x] == 0) continue;
                    int y = (int)(sums[x] / counts[x]);
                    if (_displayMode == "Impuls")
                        DrawLine(bitmap, x, Height - 18, x, y, ink);
                    else if (previous >= 0)
                    {
                        if (_displayMode == "DigitalLine")
                        {
                            DrawLine(bitmap, previous, previousY, x, previousY, ink);
                            DrawLine(bitmap, x, previousY, x, y, ink);
                        }
                        else DrawLine(bitmap, previous, previousY, x, y, ink);
                    }
                    previous = x;
                    previousY = y;
                }
            }
            foreach (var key in _index.Bins.Keys)
            {
                Draw(bitmap, key, 1, point);
            }

            bitmap.Publish();''')
edit(P+'Demo.Web.Visualization/DistributionPlot.cs','''            Statistics = $"n={count:N0} · μ {index.Mean:F3} / 픽셀 {PointCount:N0}";
            OnPropertyChanged(nameof(Image));
            OnPropertyChanged(nameof(Statistics));''','''            OnPropertyChanged(nameof(Image));''')
edit(P+'Demo.Web.Visualization/DistributionPlot.cs','''        private static void Draw(RasterSurface bitmap''','''        private static void DrawLine(RasterSurface bitmap, int x0, int y0, int x1, int y1, int color)
        {
            int dx = Math.Abs(x1 - x0), sx = x0 < x1 ? 1 : -1;
            int dy = -Math.Abs(y1 - y0), sy = y0 < y1 ? 1 : -1;
            int error = dx + dy;
            while (true)
            {
                if (x0 >= 0 && x0 < Width && y0 >= 0 && y0 < Height)
                    bitmap.Pixels[y0 * Width + x0] = color;
                if (x0 == x1 && y0 == y1) break;
                int twice = 2 * error;
                if (twice >= dy) { error += dy; x0 += sx; }
                if (twice <= dx) { error += dx; y0 += sy; }
            }
        }

        private static void Draw(RasterSurface bitmap''')
edit(P+'MmsWebLab/ChartPanelView.xaml','''    x:Class="MmsWebLab.ChartPanelView"''','''    xmlns:a11y="clr-namespace:MmsWebLab;assembly=Demo.Web.Foundation"
    x:Class="MmsWebLab.ChartPanelView"''')
edit(P+'MmsWebLab/ChartPanelView.xaml','''        <TextBlock Text="CD Distribution · 계측 ID 보존" FontWeight="Bold"/>''','''        <WrapPanel Margin="0,0,0,4">
            <TextBlock Text="CD Distribution · 계측 ID 보존" FontWeight="Bold" VerticalAlignment="Center" Margin="0,0,12,0"/>
            <TextBlock Text="Chart type" VerticalAlignment="Center" Margin="0,0,6,0"/>
            <ComboBox Width="132" ItemsSource="{Binding Plot.DisplayModes, Mode=OneTime}"
                      SelectedItem="{Binding Plot.DisplayMode, Mode=TwoWay}" a11y:BrowserAccessibility.Name="차트 표현 방식"/>
        </WrapPanel>
        <TextBlock Text="Point / Line / DigitalLine / Impuls · 선/막대는 X 구간별 평균, 점과 선택은 원래 계측 ID 기준" TextWrapping="Wrap" FontSize="11"/>''')
# Original image placement in the currently visible parent viewport. Actual popup template remains native.
edit(P+'MmsWebLab/OriginalImageWindow.xaml.cs','''        private BrowserWindowInput _input;''','''        private BrowserWindowInput _input;
        private FrameworkElement _contentRoot;
        private bool _positioned;''')
edit(P+'MmsWebLab/OriginalImageWindow.xaml.cs','''        private void OnContentLoaded(object sender, RoutedEventArgs e)
        {
            _input ??= new BrowserWindowInput(WindowContent, OnBrowserKey);
        }''','''        public override void OnApplyTemplate()
        {
            base.OnApplyTemplate();
            _contentRoot = GetTemplateChild("ContentRoot") as FrameworkElement;
        }

        private void OnContentLoaded(object sender, RoutedEventArgs e)
        {
            _input ??= new BrowserWindowInput(WindowContent, OnBrowserKey);
            LayoutUpdated -= PositionInViewport;
            LayoutUpdated += PositionInViewport;
        }

        // WPF의 독립 비모달 창을 문서 전체 높이 iframe에 그대로 중앙 배치하면
        // 사용자가 클릭한 위치에서 창이 보이지 않는다. 브라우저 viewport에서 최초 위치만 조정한다.
        private void PositionInViewport(object sender, System.EventArgs args)
        {
            if (_positioned || _contentRoot == null || _contentRoot.ActualHeight <= 0) return;
            _positioned = true;
            LayoutUpdated -= PositionInViewport;
            BrowserViewport.PlaceInVisibleViewport(_contentRoot);
        }''')
edit(P+'MmsWebLab/OriginalImageWindow.xaml.cs','''            var input = _input;''','''            LayoutUpdated -= PositionInViewport;
            _contentRoot = null;
            var input = _input;''')
edit(P+'MmsWebLab/BrowserViewport.cs','''        public static void Reveal(FrameworkElement element)''','''        public static void PlaceInVisibleViewport(FrameworkElement root)
        {
            var div = OpenSilver.Interop.GetDiv(root);
            using var result = OpenSilver.Interop.ExecuteJavaScript(@"
                if ($0 && window.parent !== window) {
                    const frame = window.frameElement.getBoundingClientRect();
                    const r = $0.getBoundingClientRect();
                    const left = Math.max(0, -frame.left), top = Math.max(0, -frame.top);
                    const right = Math.min(window.innerWidth, window.parent.innerWidth-frame.left);
                    const bottom = Math.min(window.innerHeight, window.parent.innerHeight-frame.top);
                    const x = Math.max(left+8, (left+right-r.width)/2);
                    const y = Math.max(top+8, (top+bottom-r.height)/2);
                    // Apply initial offset only; native window drag remains in its own transform.
                    $0.style.translate = (x-r.left)+'px '+(y-r.top)+'px';
                }", div);
        }

        public static void Reveal(FrameworkElement element)''')
# Original image loading feedback, preserve keyboard/hover controls and actual image ownership.
edit(P+'MmsWebLab/OriginalImageWindow.xaml','''            <Image Source="{Binding Image, Mode=OneWay}"''','''            <TextBlock Text="원본 이미지 불러오는 중…" VerticalAlignment="Center" HorizontalAlignment="Center" Foreground="{StaticResource LabMuted}"/>
            <Image Source="{Binding Image, Mode=OneWay}"''')
# Do not leave loading label visible through a transparent image when the model reports failure: expose status explicitly.
edit(P+'MmsWebLab/OriginalImageWindow.xaml','''            <TextBlock Text="원본 이미지 불러오는 중…" VerticalAlignment="Center" HorizontalAlignment="Center" Foreground="{StaticResource LabMuted}"/>''','''            <TextBlock Text="{Binding ImageStatus, Mode=OneWay}" VerticalAlignment="Center" HorizontalAlignment="Center" Foreground="{StaticResource LabMuted}" TextWrapping="Wrap"/>''')
edit(P+'MmsWebLab/OriginalImageViewModel.cs','''        internal Exception LastRequestError''','''        public string ImageStatus => Image == null ? "원본 이미지 불러오는 중…" : string.Empty;

        internal Exception LastRequestError''')
edit(P+'MmsWebLab/OriginalImageViewModel.cs','''            private set => SetPropertyChanged(ref _image, value);''','''            private set
            {
                if (ReferenceEquals(_image, value)) return;
                SetPropertyChanged(ref _image, value);
                OnPropertyChanged(nameof(ImageStatus));
            }''')
# OriginalImageWindow positions itself in the visible viewport, not via generic scroll.
edit(P+'MmsWebLab/OwnedChildWindow.cs','''            BrowserViewport.Reveal(content);''','''            if (window is not OriginalImageWindow)
                BrowserViewport.Reveal(content);''')
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
anchor='        Console.WriteLine("CORE77_ASYNC_PASS: 100000 identical rows, 40 matching scopes, pre-cancelled request");'
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'''
        foreach (var group in rows.GroupBy(row => (row.Lot, row.Die)))
        {
            int siteCount = group.First().SiteCount;
            Assert(group.Select(row => MapCoordinates.Defect(row, false)).Distinct().Count() == siteCount, "Variable wafer sites");
            Assert(group.Select(row => MapCoordinates.Defect(row, true)).Distinct().Count() == siteCount, "Matching die sites");
        }
        Assert(rows.Any(r => r.IsWeakPoint) && rows.Count(r => r.IsWeakPoint) < rows.Length / 2, "Sparse synthetic weak sites");
        Assert(rows.Select(SyntheticPixel.PatternName).Distinct().Count() == 4, "Four pattern families");
        var patternHashes = Enumerable.Range(0, 4).Select(kind =>
            string.Join(",", Enumerable.Range(0, 256).Select(pixel =>
                SyntheticPixel.Sample(new Measurement(2 + kind * 2), pixel % 16, pixel / 16, 16)))).Distinct().Count();
        Assert(patternHashes == 4, "Four distinct actual pixel arrays");
        Console.WriteLine("CORE122_SITE_AND_TEXTURE_PASS");
''')
# Existing compact-metadata oracle assumed every die populated every coordinate.
# Retain exact independent expectations for all metadata, while validating the deliberate new spatial contract.
old='''                Assert(row.Lot==lot && row.Die==die && row.X==shot%4 && row.Y==shot/4 &&
                    row.JobID==1+lot*6+id/640%6 && row.CD==cd,"Derived metadata preserves synthetic data contract");'''
new='''                int expectedSiteCount=1+(die+lot*3)%6;
                int expectedSite=(id/40)%expectedSiteCount;
                int grid=(expectedSite*5+die*3+lot)%16;
                Assert(row.Lot==lot && row.Die==die && row.SiteCount==expectedSiteCount &&
                    row.SiteIndex==expectedSite && row.X==grid%4 && row.Y==grid/4 &&
                    row.JobID==1+lot*6+id/640%6 && row.CD==cd,"Derived metadata preserves ID and CD and variable site contract");'''
assert s.count(old)==1
s=s.replace(old,new)
p.write_text(s)
p=root/'verification/CoreTests/CoreTests.csproj';s=p.read_text()
if 'SyntheticPixel.cs' not in s and 'Demo.Web.Core.csproj' not in s:
    s=s.replace('</Project>','<ItemGroup><Compile Include="../../projects/Demo.Web.Core/SyntheticPixel.cs" Link="SyntheticPixel.cs" /></ItemGroup></Project>')
    p.write_text(s)

edit(P+'MmsWebLab/MainPage.xaml','''<TextBlock Text="실제 C# · XAML · 합성 계측 데이터" Foreground="{StaticResource LabMuted}"/>''','''<TextBlock Text="원본 MMS: Windows WPF / C# · 본 화면: 포트폴리오용 OpenSilver / .NET WebAssembly 독립 재구성 · 합성 데이터"
                       Foreground="{StaticResource LabMuted}" TextWrapping="Wrap"/>''')
edit(P+'MmsWebLab.Browser/wwwroot/index.html','121-r3-candidate','122-candidate',3)
# Actual code review at meaningful source anchors: no fabricated claims of company authorship.
reviews={
'Demo.Web.Controls/CachedTabControl.cs':('공통 탭의 수명','헤더 등록과 View 생성이 분리된다. 선택된 세션에 대해서만 View를 생성하고 닫기에서 DataContext 및 Content를 해제한다. 원본 CTabControl의 설계 의도를 독립 구현한 것이다.','private void Synchronize()'),
'Demo.Web.Controls/CachedTabItem.cs':('탭 상태의 재사용','Index/FirstTab/IsButtonVisible을 DP로 두고 컨트롤과 헤더 표현을 분리한다. 원본 CTabItem과 유사한 계약이며 원본 코드는 공개하지 않는다.','public sealed class CachedTabItem'),
'MmsWebLab/LabTheme.xaml':('Style / ControlTemplate / DataTemplate','원본 TabStyle 및 수평 스크롤 템플릿을 참고해 상태별 탭 헤더·닫기 버튼·탐색 아이콘을 공통 리소스로 구성한다. WPF Trigger와 OpenSilver 지원 방식의 차이는 구분한다.','x:Key="ReportTabItemStyle"'),
'Demo.Web.Imaging/ThumbnailView.xaml':('두 단계 가상화','Job 목록의 바깥 가상화와 내부 가로 가상화를 조합하고 실제 표시 컨테이너만 생성한다. 템플릿과 업무 데이터를 분리한다.','VirtualizingStackPanel.VirtualizationMode'),
'Demo.Web.Imaging/ThumbnailCell.xaml.cs':('Recycling과 비동기 요청','가상화 재사용 시 이전 요청을 취소하고 현재 Item과 요청의 동일성을 확인한다. 실제 원본 WPF의 ImageSource/IsAsync 의도를 웹 환경에 맞게 재구성한 것이다.','private void CancelRequest()'),
'Demo.Web.Imaging/SyntheticImage.cs':('합성 이미지 생성과 UI 실행 비용','실제 고객 이미지가 아닌 네 가지 패턴을 사용하고 WASM 계산 중 입력 기회를 양보한다. 원본과 썸네일은 정규화 좌표로 형태를 공유한다.','public static async Task<BitmapSource> CreateAsync'),
'Demo.Web.Core/SyntheticPixel.cs':('실제 데이터와 시연 데이터 분리','66 HTML의 네 가지 패턴 표현을 C#으로 독립 구현한다. 시연용 주의 위치는 실제 불량이나 고객 이미지가 아니다.','public static int Sample'),
'Demo.Web.Core/Measurement.cs':('측정 위치와 측정 건수의 분리','반복 측정은 같은 공간 위치를 공유하고 Die별 위치 수가 다르다. 합성 주의 위치와 실제 불량률을 혼동하지 않는다.','public int SiteCount'),
'Demo.Web.Visualization/DistributionPlot.cs':('차트 표현과 선택 상태 분리','Point/Line/DigitalLine/Impuls 전환은 기존 ID 인덱스와 선택 레이어를 유지한다. 선과 막대는 표시 X 구간 평균이며 SciChart 전체 기능과 동등하다고 주장하지 않는다.','public string DisplayMode'),
'MmsWebLab/OriginalImageWindow.xaml.cs':('비모달 창의 표시와 수명','OpenSilver iframe의 화면 좌표 차이를 View 경계에서 처리한다. 업무 VM에 브라우저 좌표를 전달하지 않으며 기존 창 입력 해제 계약을 유지한다.','private void PositionInViewport'),
'MmsWebLab/ReportSession.cs':('Report 단위 조립과 소유권','공통 기반, 메시지 버스, 시각화, 선택, 원본 창, 이미지 저장소의 수명을 Report 범위에서 조정한다. 업무 계산은 하위 모듈에서 처리하도록 분리한다.','class ReportSession'),
'MmsWebLab/WorkspaceInspector.cs':('실행 객체 근거','실제 Workspace/Report 및 하위 모듈의 GUID, 소유 관계 및 생성·폐기 계수를 읽는다. 정적 모형이나 가짜 수치가 아니다.','class WorkspaceInspector')
}
# Update overlay, hierarchy and review annotations with line anchors from exact build inputs.
ov=integration/'overlay.zip'
with zipfile.ZipFile(ov) as z: files={n:z.read(n) for n in z.namelist()}
html=files['mms/index.html'].decode()
note='원본 MMS는 Windows WPF/C#으로 개발했습니다. 아래 웹 시연은 포트폴리오에서 설계와 기술을 설명하기 위해 OpenSilver/.NET WebAssembly로 독립 재구성한 것으로, 원본 업무 프로그램이나 회사 소스·데이터가 아닙니다.'
html=html.replace('</header>', '</header><div class="platform-note" role="note">'+note+'</div>',1)
html=html.replace('<h2>통합 계측 분석 워크스페이스</h2>','<h2>통합 계측 분석 워크스페이스</h2><p class="platform-note-inline">'+note+'</p>',1)
html=html.replace('<h3>현재 웹 실행 구조 · OpenSilver / .NET WebAssembly</h3>','<h3>현재 웹 실행 구조 · OpenSilver / .NET WebAssembly</h3><p>원본 WPF 기술을 설명하기 위한 독립 재구성입니다. 원본 프로젝트와 공개 시연 프로젝트의 책임을 구분합니다.</p>',1)
html=html.replace('<details id="web-source-list">','<div id="web-assembly-cards"></div><details id="web-source-list">',1)
# Add review info as real, inspectable anchors, and preserve existing WPF and web relationships.
architecture=json.loads(files['mms/assets/architecture.json'])
for rel,(title,desc,anchor) in reviews.items():
    lines=(root/'projects'/rel).read_text().splitlines()
    hits=[i+1 for i,l in enumerate(lines) if anchor in l]
    assert len(hits)==1,(rel,anchor,hits)
    architecture['review-'+rel]={'title':title,'type':'구현 코드 리뷰','desc':desc,'refs':[{'file':rel,'line':hits[0],'anchor':anchor}],'source':'web','graph':'assemblies'}
cards=[]
for csproj in sorted((root/'projects').glob('*/*.csproj')):
    name=csproj.parent.name
    deps=[Path(x.attrib['Include'].replace(chr(92), '/')).stem for x in ET.parse(csproj).iter('ProjectReference')]
    cards.append({'name':name,'deps':deps,'file':name+'/'+csproj.name})
for item in architecture.values():
    if item.get('source')!='web':continue
    for ref in item['refs']:
        lines=(root/'projects'/ref['file']).read_text().splitlines()
        old=ref['line']
        if 0<old<=len(lines) and ref['anchor'] in lines[old-1]:continue
        matches=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l]
        assert matches,(ref['file'],ref['anchor'])
        ref['line']=min(matches,key=lambda i:abs(i-old))
files['mms/assets/architecture.json']=json.dumps(architecture,ensure_ascii=False,separators=(',',':')).encode()
files['mms/assets/code-reviews.json']=json.dumps({rel:{'title':v[0],'description':v[1],'inspect':'review-'+rel} for rel,v in reviews.items()},ensure_ascii=False).encode()
files['mms/assets/assembly-projects.json']=json.dumps(cards,ensure_ascii=False).encode()
# Generate a real project/folder tree, not one enormous flat list. Keep lazy single editor lifetime.
js=files['mms/assets/portfolio.js'].decode()
old=js.index("      try{const res=await fetch('./assets/web-sources.json')")
end=js.index('\n    }',old)
js=js[:old]+'''      try{
        const [res, reviewRes, projectRes]=await Promise.all([fetch('./assets/web-sources.json'),fetch('./assets/code-reviews.json'),fetch('./assets/assembly-projects.json')]);
        if(!res.ok||!reviewRes.ok||!projectRes.ok)throw new Error('소스 구조를 불러오지 못했습니다.');
        const files=await res.json(),reviews=await reviewRes.json(),projects=await projectRes.json();
        const frag=document.createDocumentFragment(),nodes=new Map();
        function folder(path){
          if(nodes.has(path))return nodes.get(path);
          const parts=path.split('/'),parent=parts.length===1?frag:folder(parts.slice(0,-1).join('/'));
          const d=document.createElement('details');d.className=parts.length===1?'project-node':'folder-node';d.open=true;
          const s=document.createElement('summary');s.textContent=parts[parts.length-1];d.append(s);const body=document.createElement('div');body.className='tree-children';d.append(body);parent.append(d);nodes.set(path,body);return body;
        }
        for(const file of files){
          const parts=file.split('/'),parent=folder(parts.slice(0,-1).join('/'));
          const d=document.createElement('details');d.className='code-file';const s=document.createElement('summary');s.textContent=parts.at(-1);
          const h=document.createElement('div');h.className='editor-host';h.dataset.source='./assets/code/web71/'+file;h.dataset.mode=/\\.(xaml|csproj|html)$/.test(file)?'application/xml':'text/x-csharp';
          const tools=document.createElement('div');tools.className='code-tools';
          for(const [action,label] of [['copy','복사'],['wrap','줄 바꿈'],['fold','모두 접기'],['unfold','모두 펼치기']]){const b=document.createElement('button');b.dataset.editorAction=action;b.textContent=label;tools.append(b);}
          d.append(s);
          if(reviews[file]){const review=document.createElement('div');review.className='source-review';const title=document.createElement('strong');title.textContent=reviews[file].title;const p=document.createElement('p');p.textContent=reviews[file].description;const button=document.createElement('button');button.dataset.inspect=reviews[file].inspect;button.textContent='관련 코드 리뷰 위치';review.append(title,p,button);d.append(review);}
          d.append(tools,h);parent.append(d);
        }
        byId('web-code-files').replaceChildren(frag);
        const graph=byId('web-assembly-cards');graph.replaceChildren();
        for(const project of projects){const card=document.createElement('article');card.className='assembly-card';const h=document.createElement('strong');h.textContent=project.name;const b=document.createElement('button');b.textContent='프로젝트 파일';b.onclick=()=>{const target=[...document.querySelectorAll('.code-file')].find(x=>x.querySelector('.editor-host').dataset.source.endsWith('/'+project.file));if(!target)return;for(let p=target;p&&p!==graph;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;target.scrollIntoView({block:'center'});};const p=document.createElement('p');p.textContent='직접 참조: '+(project.deps.join(' · ')||'없음');card.append(h,p,b);graph.append(card);}
        webIndexLoaded=true;
      }catch(e){byId('web-code-files').textContent=e.message;}finally{webIndexLoading=false;}'''+js[end:]
# Load structure on opening the assembly page, including the actual graph and review entry points.
# Keep native scroll fallback for other popup types. Original image initial placement does not scroll away.
files['mms/index.html']=html.encode()
files['mms/assets/portfolio.js']=js.encode()
files['mms/assets/portfolio.css']+=b'\n.platform-note{margin:8px auto;padding:10px 16px;max-width:1400px;border-left:3px solid #456b91;background:#eef3f7;font-size:13px;color:#263c51}.platform-note-inline{background:#eef3f7;padding:10px 14px;border-left:3px solid #456b91}.project-node,.folder-node{border:1px solid #c5d0d9;border-radius:4px;margin:6px 0;background:#f8fafc}.project-node>summary,.folder-node>summary{padding:9px 12px;font:600 13px Consolas,monospace;cursor:pointer;color:#25455f}.tree-children{padding:4px 10px 8px 18px}.source-review{background:#edf3f8;border-left:3px solid #456b91;padding:12px;margin:8px 0}.source-review p{margin:6px 0}#web-assembly-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px;margin:12px 0}.code-file>summary{overflow-wrap:anywhere}\n'
with zipfile.ZipFile(ov,'w',zipfile.ZIP_DEFLATED) as z:
    for name,raw in files.items():z.writestr(name,raw)
for p in root.rglob('*.xaml'):ET.parse(p)
# Verify actual native accessible close button, not the obsolete text glyph.
p=integration/'browser.py'
test=p.read_text()
old="frame.get_by_text('×',exact=True).filter(visible=True)"
assert test.count(old)==1
test=test.replace(old,"frame.locator('[aria-label=\"탭 닫기\"]').filter(visible=True)")
anchor="        mark('actual decoded map and chart correct RGBA selection colors')"
assert test.count(anchor)==1
test=test.replace(anchor,anchor+'''
        # Changing chart display must alter the actual base raster and retain selected IDs.
        def chart_sources():
            return frame.locator('body').evaluate("""()=>[...document.images].filter(i=>i.naturalWidth===920&&i.naturalHeight===230).map(i=>i.src).sort()""")
        before=chart_sources()
        assert before
        for current,target in [('Point','Line'),('Line','DigitalLine'),('DigitalLine','Impuls'),('Impuls','Point')]:
            choose(current,target)
            for _ in range(30):
                after=chart_sources()
                if after and after!=before:break
                page.wait_for_timeout(100)
            else:raise AssertionError(('chart mode did not change raster',target))
            wait(r'전체 640 / 선택 640 / 제외 0',True)
            before=after
        page.screenshot(path=str(D/'chart-modes.png'))
        mark('native chart modes change actual raster and retain selection')
''')
anchor="        card.get_by_text('원본',exact=True).click()\n        wait('현재 Job의 이미지 · 순환 탐색')"
assert test.count(anchor)==1
test=test.replace(anchor,'''        card.locator('img').first.scroll_into_view_if_needed()
        card.locator('img').first.dblclick()
        wait('현재 Job의 이미지 · 순환 탐색')
        # No locator scroll into view after opening: verify actual user-visible placement.
        visible_popup=frame.locator('[data-mms-original-window]')
        for _ in range(30):
            bounds=visible_popup.bounding_box()
            if bounds and bounds['y']>=0 and bounds['y']+min(bounds['height'],100)<=1100:break
            page.wait_for_timeout(100)
        else:raise AssertionError(('double click popup not in viewport',bounds))
        page.screenshot(path=str(D/'double-click-popup.png'))''')
p.write_text(test)
# Exact modified input snapshots.
for folder,dest in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(folder).as_posix())
print('PATCH122_COMPLETE',flush=True)
