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
# 122 r5: actual source review, project layering, chart axes and compact navigation.
# Use the actual WPF contract as the review baseline, not a claim of copying proprietary source.
import html as htmlutil
with zipfile.ZipFile(ov) as z: files={n:z.read(n) for n in z.namelist()}
review_data=json.loads(files['mms/assets/code-reviews.json'])
architecture=json.loads(files['mms/assets/architecture.json'])
extra_reviews=[
('Demo.Web.Foundation/BaseViewModel.cs','public abstract class BaseViewModel','독립 기능의 정체성','독립 화면과 기능의 공통 계약. 원본에서 Item과 독립 객체를 나눈 의도를 유지한다.','CurrentGUID는 인스턴스 식별자이며 UI 스레드·소유권을 그 자체로 보장하지 않는다.'),
('Demo.Web.Foundation/BaseItemViewModel.cs','public abstract class BaseItemViewModel','소속 객체의 정체성','화면 내부 기능은 IParent와 ICurrent를 갖는다. 상위 객체의 구체 타입을 참조하지 않고 GUID를 전달한다.','ParentGUID는 통신 범위 및 소속 계약이다. 직접 Dispose 책임은 실제 소유 필드와 등록 경로에서 확인해야 한다.'),
('Demo.Web.Foundation/LifetimeViewModel.cs','private ICommand RegisterCommand','Command와 수명','ReactiveCommand 생성·구독 등록을 공통화한다. 업무 코드에서 매번 등록과 해제를 반복하지 않는다.','비동기 작업의 종료까지 기다려야 하는 소유자는 별도 CloseAsync 계약을 사용한다. Dispose 자체가 모든 비동기 작업 종료를 보장하지 않는다.'),
('Demo.Web.Foundation/DisposableCollection.cs','public bool OnlyRemove','삭제와 소유권 이전','일반 삭제는 소유 객체 폐기를 의미하지만 OnlyRemove는 객체를 살아 있게 유지하며 소유권 이전을 지원한다.','이전한 객체는 새 소유자가 관리해야 한다. 참조 동일성과 실패 시 정리 경로가 중요한 이유다.'),
('Demo.Web.Foundation/TabItemContentViewModel.cs','public abstract class TabItemContentViewModel','탭 전용 역할','ViewType, 헤더, 고정 여부와 소속 계약을 하나의 역할로 제공한다. BaseItemViewModel을 억지로 상속하지 않는다.','탭 View 실체화·캐시는 컨트롤 책임이며 VM 계약과 분리한다.'),
('MmsWebLab/ScopedSelectionLink.cs','private void Receive','Report 범위 선택 통신','발행·수신 객체의 GUID와 Report 범위를 사용한다. 여러 분석 모듈이 상대의 구체 타입을 몰라도 선택을 공유한다.','메시지 버스는 소유권을 대신하지 않는다. 구독 해제와 동일 발행자 재처리 방지는 별도로 검토한다.'),
('MmsWebLab/ReportMessageBus.cs','public void SendMessage<T>','메시지 범위와 예외 격리','ReactiveUI MessageBus를 Report 단위로 소유하고 메시지 순서 및 구독 수명을 관리한다.','독립 시연의 실패 격리 개선이며 원본의 모든 메시지 경로가 동일하다는 뜻은 아니다.'),
('MmsWebLab/DeferredReportSession.cs','private async Task LoadAsync','지연 생성과 종료 경쟁','헤더 등록은 저비용으로 유지하고 선택 시 Report를 준비한다. 닫기와 준비 완료가 경쟁해도 새 객체의 소유권을 잃지 않도록 한다.','완료된 세션 재사용과 미완료 작업 취소·정리는 다른 경로다.'),
('Demo.Web.Core/TabWorkspace.cs','public TabEntry<T> AddDeferred','헤더 등록과 실체화 분리','업무 탭을 키로 관리하고 선택 전에는 factory 실행을 지연한다. 선택 및 닫기 순서는 공통 Workspace가 조정한다.','원본 CTabControl의 ViewType 기반 생성 의도를 웹 환경에 맞춰 별도 Workspace/컨트롤로 표현한 것이다.'),
('Demo.Web.Core/ReportRefreshOwner.cs','private async Task RunAsync','최신 갱신 소유권','필터 변경과 Report 활성 상태에 맞춰 준비·취소·게시를 관리한다.','비동기 취소는 요청이며 종료 완료는 별도 대기해야 한다.'),
('MmsWebLab/ThumbnailGroupViewModel.cs','private void ApplyProjection','Job 소유와 표시 집합','원래 Job 객체의 소유권을 유지하면서 선택·제외에 맞춰 표시 집합을 갱신한다.','표시 필터와 실제 그룹 폐기는 다르다. 선택 반향 방지 및 복원 경로가 필요하다.'),
('Demo.Web.Imaging/ThumbnailImageStore.cs','private Task<ImageFetchResult> GetResultAsync','이미지 비용과 요청 공유','ID·크기·요청 조건에 따라 이미지 작업을 공유하고 동시 요청 및 캐시 예산을 관리한다.','WPF Freeze 및 서버 리사이즈의 설계 목적을 웹에서 재구성한다. 브라우저 디코딩 메모리와 실제 네트워크 비용은 별도 계측 대상이다.'),
('MmsWebLab/PreviewMapCache.cs','public WaferMapViewModel Acquire','가시 영역 미리보기','가상화 컨테이너가 필요한 맵을 빌리고 계산을 요청한다. 읽는 객체와 유휴 캐시 예산을 구분한다.','화면 밖이라고 무조건 즉시 폐기하지 않는다. 재사용과 자원 상한 사이의 선택이다.'),
('Demo.Web.Visualization/MapSampleBuilder.cs','private IEnumerable<int> BuildSteps','계측 ID와 화면 좌표 분리','중복 좌표에 있는 계측값을 집계하면서 각 원래 ID를 유지한다. 원본 WaferDataMaker에서 계측 데이터마다 Defect 표현 객체를 만드는 것과 구분한다.','좌표별 표시 개수는 측정 횟수나 불량률이 아니다. Weak point는 시연용 합성 구분이며 실제 판정 기준이 아니다.'),
('Demo.Web.Visualization/DistributionIndex.cs','private IEnumerable<int> BuildSteps','차트 픽셀 집계와 원래 선택','픽셀에 겹친 모든 계측 ID를 연속 배열에 저장한다. 렌더링 비용은 화면 해상도에 제한하면서 원래 선택 대상을 보존한다.','원본 PivotChart의 SciChart 렌더링 시리즈와 별개인 웹 시연용 raster이다. 원본 전체 차트 기능의 재현은 아니다.'),
('MmsWebLab/CommonDialogService.cs','public void Show<T>','공통 창의 호출 규약','업무 VM이 창 생성과 해제를 반복하지 않도록 공통 창 소유자와 확인 콜백을 결합한다.','원본 Windows Dialog/MessageBox의 API와 브라우저 ChildWindow의 표시·입력 방식은 동일하지 않다.'),
('MmsWebLab/ReportSelectionRouter.cs','public bool Route','선택의 단일 적용 경로','Report GUID와 입력 의도를 확인하고 공통 분석 상태를 변경한다. 각 표시 모듈은 이후 자신에게 필요한 결과를 소비한다.','맵/차트/썸네일 간 무한 반복을 피하려면 발행·적용·렌더링 경계를 유지해야 한다.'),
('Demo.Web.Search/StandardDataFinderViewModel.cs','private async Task SearchAsync','공통 검색과 최신 결과','검색 UI와 조회 규약을 분리하고 이전 조회 취소 및 최신 검색 결과 게시를 제어한다.','원본 서비스·DB의 호출은 합성 데이터로 대체되어 실제 서버 성능을 나타내지 않는다.'),
('Demo.Web.Controls/PathRepeatButton.cs','public sealed class PathRepeatButton','공통 벡터 버튼','Geometry·색·투명도를 DP로 제공해 여러 탐색 컨트롤이 같은 버튼 구현을 사용한다.','원본 PathRpeatButton 및 이미지 창의 hover/press/반복 동작을 참조한 독립 구현이다.'),
('Demo.Web.Controls/ImageListBox.cs','protected override void PrepareContainerForItemOverride','가상화 컨테이너의 수명','컨테이너 적용 및 해제 시 명령을 연결해 현재 표시 항목의 자원 수명을 관리한다.','항목 객체 수명과 재사용되는 View 컨테이너 수명은 구분해야 한다.'),
('Demo.Web.Core/ResourceCleanup.cs','public static Task RunOnceAsync','실패가 있어도 정리 완료','비동기 정리를 시작하기 전 완료 Task를 등록하여 재진입과 중복 호출이 동일 작업을 기다리도록 한다.','독립 시연의 보강 구조이며 원본 당시 모든 예외 처리 경로를 입증하는 것은 아니다.')
]
for rel,anchor,title,decision,limit in extra_reviews:
    lines=(root/'projects'/rel).read_text().splitlines()
    hits=[i+1 for i,l in enumerate(lines) if anchor in l]
    assert len(hits)==1,(rel,anchor,hits)
    key='review-'+rel
    description='설계 근거: '+decision+' 검토 경계: '+limit
    review_data[rel]={'title':title,'description':description,'inspect':key,'decision':decision,'limit':limit}
    architecture[key]={'title':title,'type':'구현 코드 리뷰','desc':description,'refs':[{'file':rel,'line':hits[0],'anchor':anchor}],'source':'web','graph':'assemblies'}
files['mms/assets/code-reviews.json']=json.dumps(review_data,ensure_ascii=False).encode()
files['mms/assets/architecture.json']=json.dumps(architecture,ensure_ascii=False,separators=(',',':')).encode()
# Use 72-style dependency tiers. Exact names and dependency edges are derived from actual csproj.
html=files['mms/index.html'].decode()
start=html.index('<div class="table-scroll"><table>',html.index('id="assemblies"'))
end=html.index('</table></div>',start)+len('</table></div>')
table=html[start:end]
rows=re.findall(r'<tr><td>(.*?)</td><td>(.*?)</td><td>(.*?)</td></tr>',table,re.S)
assert len(rows)==8
cards_by_name={}
for button,role,deps in rows:
    name=re.sub(r'<[^>]+>','',button)
    project=next(p for p in cards if p['name']==name)
    dep_buttons=''
    for dep in project['deps']:
        edge='web122-ref-'+name+'-'+dep
        target=architecture['web90-assembly-'+dep.replace('.','-')]
        architecture[edge]={'title':name+' → '+dep,'type':'실제 프로젝트 참조','desc':'빌드 입력 ProjectReference에 선언된 직접 참조입니다. 의존 대상 프로젝트 파일과 참조하는 프로젝트 파일을 비교할 수 있습니다.','source':'web','graph':'assemblies','refs':architecture['web90-assembly-'+name.replace('.','-')]['refs']+target['refs']}
        dep_buttons+='<button type="button" data-inspect="'+htmlutil.escape(edge)+'">'+htmlutil.escape(dep)+'</button>'
    cards_by_name[name]='<article class="assembly-card">'+button+'<p>'+role+'</p><div class="assembly-deps">직접 참조 → '+(dep_buttons or '없음')+'</div></article>'
layers=[('브라우저 호스트',['MmsWebLab.Browser']),('업무 조립',['MmsWebLab']),('기능 라이브러리',['Demo.Web.Visualization','Demo.Web.Imaging','Demo.Web.Search']),('공통 기반',['Demo.Web.Controls','Demo.Web.Foundation','Demo.Web.Core'])]
rendered=''.join('<h4 class="assembly-tier">'+label+'</h4><div class="assembly-layer">'+''.join(cards_by_name[n] for n in names)+'</div>' for label,names in layers)
html=html[:start]+rendered+html[end:]
files['mms/assets/architecture.json']=json.dumps(architecture,ensure_ascii=False,separators=(',',':')).encode()
html=html.replace('<div id="web-assembly-cards"></div>','')
html=html.replace('<details id="web-source-list"><summary>실제 웹 시연 소스 탐색</summary><div id="web-code-files"></div></details>','<details id="web-source-list"><summary>실제 웹 시연 소스 및 코드 리뷰</summary><p class="small">프로젝트·폴더·파일별 실제 빌드 입력입니다. 리뷰 표시가 있는 파일은 설계 이유와 구현 위치를 확인할 수 있습니다.</p><div class="source-filter"><label for="source-filter">파일 찾기</label><input id="source-filter" type="search" placeholder="프로젝트 / 클래스 / 파일명"><label><input type="checkbox" id="source-review-only"> 리뷰 파일만</label><output id="source-count" aria-live="polite"></output></div><div id="web-code-files"></div></details>')
# Preserve historical WPF explorer and make the runtime explanation available without duplicated banner on the lab page.
html=html.replace('<p class="platform-note-inline">'+note+'</p>','')
files['mms/index.html']=html.encode()
js=files['mms/assets/portfolio.js'].decode()
a=js.index("        const graph=byId('web-assembly-cards');");b=js.index('        webIndexLoaded=true;',a)
js=js[:a]+'''        const filter=byId('source-filter'),reviewOnly=byId('source-review-only');
        function applyFilter(){
          const q=filter.value.trim().toLowerCase();let visible=0;
          for(const file of byId('web-code-files').querySelectorAll('.code-file')){
            const path=file.querySelector('.editor-host').dataset.source;
            const match=path.toLowerCase().includes(q)&&(!reviewOnly.checked||!!file.querySelector('.source-review'));
            if(!match&&file.open)file.open=false;
            file.hidden=!match;if(match)visible++;
          }
          for(const folder of [...byId('web-code-files').querySelectorAll('.project-node,.folder-node')].reverse()){
            folder.hidden=![...folder.querySelectorAll('.code-file')].some(file=>!file.hidden);
            if((q||reviewOnly.checked)&&!folder.hidden)folder.open=true;
          }
          byId('source-count').textContent=visible+' / '+files.length+'개';
        }
        filter.addEventListener('input',applyFilter);reviewOnly.addEventListener('change',applyFilter);
        applyFilter();
'''+js[b:]
js=js.replace("d.open=true;","d.open=parts.length===1&&path==='Demo.Web.Controls';")
js=js.replace("s.textContent=parts.at(-1);","s.textContent=parts.at(-1);if(reviews[file]){const tag=document.createElement('span');tag.className='review-tag';tag.textContent='리뷰';s.append(tag);}")
# Keep the return target visible after inspector close. Preserve the active source card and re-open its editor if required.
js=js.replace("for(const card of document.querySelectorAll('.code-file[open]')) card.open=false;\n    releaseEditor();\n    byId('inspectType')", "for(const card of document.querySelectorAll('.code-file[open]')) if(!card.contains(element))card.open=false;\n    releaseEditor();\n    byId('inspectType')")
js=js.replace("if (restoreFocus) focus?.focus();","if (restoreFocus) { const card=focus?.closest('.code-file'); if(card?.open){const target=card.querySelector('.editor-host');const pending=showCode(target,target.dataset.source,target.dataset.mode);activeCard=card;pending.then(()=>focus.focus());}else focus?.focus(); }")
files['mms/assets/portfolio.js']=js.encode()
files['mms/assets/portfolio.css']+=b'\n.assembly-tier{margin:18px 0 6px;font-size:12px;color:#465745;letter-spacing:.03em}.assembly-card .web-code-link{font:600 14px Consolas,monospace;border:0;background:transparent;color:#25455f;text-align:left;padding:0;overflow-wrap:anywhere}.source-filter{display:flex;align-items:center;flex-wrap:wrap;gap:10px;padding:10px 8px;background:#f1f3ef;position:sticky;top:0;z-index:2}.source-filter input[type=search]{flex:1;min-width:130px;padding:7px 9px;border:1px solid #bbc7bd;background:white}.source-filter output{font-size:12px;color:#536477}.review-tag{margin-left:auto;color:#52697b;font:11px system-ui,sans-serif}.tree-children .code-file{margin:3px 0;border-radius:3px}.tree-children .code-file>summary{padding:6px 10px;font:12px Consolas,monospace}.tree-children .code-file[open]>summary{background:#e2eaf1}.tree-children{padding:5px 8px 6px 14px}.project-node>summary{background:#e9edf0}.folder-node>summary{background:#f5f7f8}.source-review{margin:8px;padding:12px}.source-review p{line-height:1.7}\n'
with zipfile.ZipFile(ov,'w',zipfile.ZIP_DEFLATED) as z:
    for name,raw in files.items():z.writestr(name,raw)
# Browser generic fallback is sans serif even on Linux where Segoe UI is absent.
# Keep font selection in XAML first, CSS only corrects browser fallback.
edit(P+'MmsWebLab.Browser/wwwroot/index.html','[data-mms-a11y="control"]:focus-visible', '#opensilver-root .opensilver-textblock, #opensilver-root .opensilver-inline {font-family:"Segoe UI",Arial,"Malgun Gothic",sans-serif!important}\n    [data-mms-a11y="control"]:focus-visible')
# Align the chart grid with actual CD transform, and use meaningful axes rather than unlabeled graph.
edit(P+'MmsWebLab/ChartPanelView.xaml','''        <Grid
            x:Name="PlotSurface"''','''        <Grid Margin="0,4,0,0">
            <Grid.ColumnDefinitions><ColumnDefinition Width="42"/><ColumnDefinition Width="*"/></Grid.ColumnDefinitions>
            <Grid.RowDefinitions><RowDefinition Height="230"/><RowDefinition Height="Auto"/></Grid.RowDefinitions>
            <Canvas Grid.Column="0" Height="230">
                <TextBlock Canvas.Top="0" Text="CD" FontSize="11" FontWeight="SemiBold"/>
                <TextBlock Canvas.Top="18" Canvas.Right="4" Text="36" FontSize="11"/>
                <TextBlock Canvas.Top="63" Canvas.Right="4" Text="34" FontSize="11"/>
                <TextBlock Canvas.Top="108" Canvas.Right="4" Text="32" FontSize="11"/>
                <TextBlock Canvas.Top="153" Canvas.Right="4" Text="30" FontSize="11"/>
                <TextBlock Canvas.Top="198" Canvas.Right="4" Text="28" FontSize="11"/>
            </Canvas>
        <Grid Grid.Column="1"
            x:Name="PlotSurface"''')
edit(P+'MmsWebLab/ChartPanelView.xaml','''        <TextBlock Text="한 픽셀에 밀집된 계측값도 전체 ID를 보존합니다. 점 / 영역 / Ctrl 선택" FontSize="11"/>''','''            <TextBlock Grid.Row="1" Grid.Column="1" Text="계측 순서 →" HorizontalAlignment="Center" FontSize="11" Margin="0,4"/>
        </Grid>
        <TextBlock Text="한 픽셀에 밀집된 계측값도 전체 ID를 보존합니다. 점 / 영역 / Ctrl 선택" FontSize="11" TextWrapping="Wrap"/>''')
# Scope regression on the actual code review and project explorer.
p=integration/'browser.py';s=p.read_text()
anchor="        assert page.locator('#wasm-host iframe').count()==0\n        assert page.request.get"
assert s.count(anchor)==1
s=s.replace(anchor,'''        assert page.locator('#web-code-files .project-node').count()==8
        page.locator('#source-review-only').check()
        assert page.locator('#web-code-files .code-file:visible').count()>=30
        page.locator('#source-filter').fill('BaseItemViewModel.cs')
        review=page.locator('#web-code-files .code-file:visible')
        assert review.count()==1
        review.locator('summary').click()
        review.locator('.source-review button').click()
        page.locator('#inspectEditor .CodeMirror').wait_for()
        assert '소속 객체의 정체성' in page.locator('#inspectTitle').inner_text()
        assert 'ParentGUID' in page.locator('#inspectDesc').inner_text()
        page.screenshot(path=str(D/'source-review.png'))
        page.locator('#inspectClose').click()
        assert review.locator('summary').is_visible()
        page.locator('#source-filter').fill('')
        page.locator('#source-review-only').uncheck()
        page.screenshot(path=str(D/'source-explorer.png'))
        mark('actual project tree filter, grounded code review line, return focus')
        assert page.locator('#wasm-host iframe').count()==0
        assert page.request.get''')
# At the late single-editor regression, only first Controls project needs to be expanded.
p.write_text(s)
for p in root.rglob('*.xaml'):ET.parse(p)

# 122 r6: close the two image acquisition paths and the measurement/weak point legend.
# Render all public HTTP samples with the same actual C# pixel generator used by local previews.
# They are explicitly a 32-ID repeating fixture, not unique original customer images.
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
old='public static async Task Main()\n    {'
assert s.count(old)==1
s=s.replace(old,'''public static async Task Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--generate-http-textures")
        {
            Directory.CreateDirectory(args[1]);
            for (int id = 0; id < 32; id++)
            {
                var row = new Measurement(id);
                foreach (int size in new[] {100, 600})
                {
                    var texturePixels = new int[size * size];
                    for (int y = 0; y < size; y++)
                    for (int x = 0; x < size; x++)
                    {
                        int gray = SyntheticPixel.Sample(row, x, y, size);
                        texturePixels[y * size + x] = RasterColor.FromRgb((uint)(gray * 0x010101));
                    }
                    using var stream = PngRasterEncoder.Encode(texturePixels, size, size);
                    File.WriteAllBytes(Path.Combine(args[1], $"{id:D2}-{size}.png"), stream.ToArray());
                }
            }
            Console.WriteLine("CORE122_HTTP_TEXTURES_GENERATED 64");
            return;
        }''')
p.write_text(s)
p=root/'verification/build_candidate.sh';s=p.read_text()
old='dotnet run --project verification/CoreTests/CoreTests.csproj -c Release\n'
assert s.count(old)==1
s=s.replace(old,old+'dotnet run --project verification/CoreTests/CoreTests.csproj -c Release --no-build -- --generate-http-textures "$PWD/verification/http-textures"\n')
p.write_text(s)
p=integration/'stage.py';s=p.read_text()
old="shutil.copytree(root/'published/wwwroot',site/'mms/wasm')"
assert s.count(old)==1
s=s.replace(old,old+'''
# Replace old HTTP assets by actual C# generated texture images; JPEG transport is intentional.
from PIL import Image
texture_dir=root/'verification/http-textures'
textures=sorted(texture_dir.glob('*.png'))
assert len(textures)==64
target_dir=site/'mms/images'
target_dir.mkdir(exist_ok=True)
for texture in textures:
    with Image.open(texture) as im:
        size=int(texture.stem.split('-')[1])
        assert im.size==(size,size)
        im.convert('RGB').save(target_dir/(texture.stem+'.jpg'),quality=92,optimize=True)
assert len(list(target_dir.glob('*.jpg')))==64
print('STAGED122_HTTP_TEXTURES',len(textures),flush=True)
''')
p.write_text(s)
# Distinguish the actual number of aggregated measurement locations from the synthetic weak subset.
edit(P+'Demo.Web.Visualization/WaferMapViewModel.cs','''        public IReadOnlyList<MapSample> Samples => _samples;''','''        public IReadOnlyList<MapSample> Samples => _samples;

        public string LocationSummary => $"계측 위치 {_samples.Length:N0} · 합성 주의 {_samples.Count(sample => sample.First.IsWeakPoint):N0}";''')
edit(P+'Demo.Web.Visualization/MapView.xaml','''        <TextBlock
            x:Name="MapStatus"''','''        <TextBlock x:Name="LocationStatus" TextWrapping="Wrap" FontSize="12" FontWeight="SemiBold" HorizontalAlignment="Center" Foreground="{StaticResource LabInk}" Margin="0,4,0,0"/>
        <TextBlock
            x:Name="MapStatus"''')
edit(P+'Demo.Web.Visualization/MapView.xaml.cs','''            MapStatus.Text = _attached?.Status;''','''            MapStatus.Text = _attached?.Status;
            LocationStatus.Text = _attached?.LocationSummary;''')
# Shared WPF start/end overlay template: all space is available to the images; endpoint
# buttons are overlaid, appear only when scrolling is possible and the list is active.
p=root/(P+'MmsWebLab/LabTheme.xaml');s=p.read_text()
old='''                        <Grid.ColumnDefinitions>
                            <ColumnDefinition Width="50"/>
                            <ColumnDefinition Width="*"/>
                            <ColumnDefinition Width="50"/>
                        </Grid.ColumnDefinitions>
                        <StackPanel Grid.Column="0" Orientation="Horizontal" VerticalAlignment="Center"'''
new='''                        <ScrollViewer x:Name="ScrollViewer" HorizontalScrollBarVisibility="Hidden"
                                      VerticalScrollBarVisibility="Disabled" Padding="0"><ItemsPresenter/></ScrollViewer>
                        <StackPanel HorizontalAlignment="Left" Orientation="Horizontal" VerticalAlignment="Center"'''
assert s.count(old)==1
s=s.replace(old,new)
old='''                        <ScrollViewer x:Name="ScrollViewer" Grid.Column="1" HorizontalScrollBarVisibility="Hidden"
                                      VerticalScrollBarVisibility="Disabled" Padding="0"><ItemsPresenter/></ScrollViewer>
                        <StackPanel Grid.Column="2" Orientation="Horizontal" VerticalAlignment="Center"'''
assert s.count(old)==1
s=s.replace(old,'''                        <StackPanel HorizontalAlignment="Right" Orientation="Horizontal" VerticalAlignment="Center"''')
a=s.index('x:Key="ThumbnailNavigationListStyle"');b=s.index('</Style>',a)
part=s[a:b].replace('Style="{StaticResource NavigationStyle}"','Style="{StaticResource OriginalNavigationStyle}"').replace('Width="25" Height="44" PathMargin="7,12"','Width="28" Height="52" PathMargin="8,14"').replace('Background="#E1E8EF" PathColor="#34516A" PathBgOpacity="1"','Background="#FFFFFF" PathColor="#34516A" PathBgOpacity="0.72"')
s=s[:a]+part+s[b:]
p.write_text(s)
edit(P+'Demo.Web.Imaging/ThumbnailListBox.cs','''        private ButtonBase _first, _previous, _next, _last;''','''        private ButtonBase _first, _previous, _next, _last;
        private bool _pointerInside;
        private bool _keyboardInside;
        private bool _touchDevice;''')
edit(P+'Demo.Web.Imaging/ThumbnailListBox.cs','''            Loaded += OnLoaded;
            Unloaded += OnUnloaded;''','''            Loaded += OnLoaded;
            Unloaded += OnUnloaded;
            MouseEnter += (sender, args) => { _pointerInside = true; UpdateNavigation(); };
            MouseLeave += (sender, args) => { _pointerInside = false; UpdateNavigation(); };
            GotFocus += (sender, args) => { _keyboardInside = true; UpdateNavigation(); };
            LostFocus += (sender, args) => { _keyboardInside = false; UpdateNavigation(); };''')
edit(P+'Demo.Web.Imaging/ThumbnailListBox.cs','''        private void OnLoaded(object sender, RoutedEventArgs e)
        {
            AttachNavigation();''','''        private void OnLoaded(object sender, RoutedEventArgs e)
        {
            _touchDevice = OpenSilver.Interop.ExecuteJavaScriptGetResult<bool>("window.matchMedia('(hover: none)').matches");
            AttachNavigation();''')
edit(P+'Demo.Web.Imaging/ThumbnailListBox.cs','''            DetachNavigation();
            _pointer.Reset();
        }''','''            DetachNavigation();
            _pointer.Reset();
            _pointerInside = false;
            _keyboardInside = false;
        }''')
edit(P+'Demo.Web.Imaging/ThumbnailListBox.cs','''            var left = scroll != null && scroll.HorizontalOffset > 0.01 ? Visibility.Visible : Visibility.Collapsed;
            var right = scroll != null && scroll.HorizontalOffset + 0.01 < scroll.ScrollableWidth ? Visibility.Visible : Visibility.Collapsed;''','''            bool show = _pointerInside || _keyboardInside || _touchDevice;
            var left = show && scroll != null && scroll.HorizontalOffset > 0.01 ? Visibility.Visible : Visibility.Collapsed;
            var right = show && scroll != null && scroll.HorizontalOffset + 0.01 < scroll.ScrollableWidth ? Visibility.Visible : Visibility.Collapsed;''')
# Update actual review anchors after changes and explain the fixture boundary.
with zipfile.ZipFile(ov) as z: files={n:z.read(n) for n in z.namelist()}
architecture=json.loads(files['mms/assets/architecture.json'])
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
html=files['mms/index.html'].decode()
html=html.replace('공개 사이트는 미리 생성한 32종의 합성 JPEG를 재사용하고,','공개 HTTP 모드는 C# 합성 패턴 생성기로 만든 32개 대표 ID의 JPEG(100/600px)를 순환 재사용하며, 각 계측 ID의 고유 실물 이미지를 의미하지 않습니다. ')
files['mms/index.html']=html.encode()
with zipfile.ZipFile(ov,'w',zipfile.ZIP_DEFLATED) as z:
    for name,raw in files.items():z.writestr(name,raw)
# Browser proof of actual hover navigation and JPEG transport. Use generated assets, not a mock.
p=integration/'browser.py';s=p.read_text()
anchor="        mark('native chart modes change actual raster and retain selection')"
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'''
        counts=frame.get_by_text(re.compile(r'^계측 위치 [0-9,]+ · 합성 주의 [0-9,]+$')).filter(visible=True)
        assert counts.count()==4
        for label in counts.all():
            points,weak=map(lambda x:int(x.replace(',','')),re.findall(r'[0-9,]+',label.inner_text()))
            assert 0<=weak<points
        mark('actual map location count and synthetic weak subset shown separately')
''')
anchor="        click('썸네일 보기')\n"
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'''
        group=frame.locator('[aria-label="Job 1 이미지 목록"]').filter(visible=True).first
        group.wait_for()
        group.hover()
        next_nav=frame.locator('[aria-label="다음 썸네일"]').filter(visible=True).first
        next_nav.wait_for()
        # Native hover and endpoint behavior, without adding any persistent scroll polling.
        last_nav=frame.locator('[aria-label="마지막 썸네일"]').filter(visible=True).first
        last_nav.click()
        first_nav=frame.locator('[aria-label="처음 썸네일"]').filter(visible=True).first
        first_nav.wait_for();first_nav.click()
        next_nav.wait_for()
        page.screenshot(path=str(D/'thumbnail-overlay.png'))
        mark('actual WPF-inspired overlay navigation endpoints')
''')
p.write_text(s)
for p in root.rglob('*.xaml'):ET.parse(p)

# 122 r7: use the actual MMS CTabControl roles, not a generic single tab skin.
# Original: AnalysisWorkSpaceView -> CTabControlReportStyle (fixed 44px report-type navigation);
# AnalysisView -> RemoveTabStyle (closable cached documents);
# MeasureReportView -> ResultTabStyle (result panels). Do not invent result tabs where the lab uses simultaneous maps.
theme=root/(P+'MmsWebLab/LabTheme.xaml')
s=theme.read_text()
a=s.index('    <Style TargetType="TabItem">');b=s.index('    <PathGeometry x:Key="TabCloseGeometry">',a)
s=s[:a]+'''    <!-- Separate navigation, closable analysis documents and content layout.
         OpenSilver named native parts preserve selected state, keyboard and header content. -->
    <PathGeometry x:Key="WorkspaceSearchIcon">
        <PathFigure StartPoint="1,1" IsClosed="True"><LineSegment Point="12,1"/><LineSegment Point="12,12"/><LineSegment Point="1,12"/></PathFigure>
        <PathFigure StartPoint="4,4"><LineSegment Point="9,4"/></PathFigure>
        <PathFigure StartPoint="4,7"><LineSegment Point="9,7"/></PathFigure>
        <PathFigure StartPoint="4,10"><LineSegment Point="7,10"/></PathFigure>
        <PathFigure StartPoint="11,11"><LineSegment Point="16,16"/></PathFigure>
    </PathGeometry>
    <PathGeometry x:Key="WorkspaceReportIcon">
        <PathFigure StartPoint="1,1" IsClosed="True"><LineSegment Point="15,1"/><LineSegment Point="15,15"/><LineSegment Point="1,15"/></PathFigure>
        <PathFigure StartPoint="4,12"><LineSegment Point="4,8"/></PathFigure>
        <PathFigure StartPoint="8,12"><LineSegment Point="8,4"/></PathFigure>
        <PathFigure StartPoint="12,12"><LineSegment Point="12,6"/></PathFigure>
    </PathGeometry>
    <Style x:Key="WorkspacePageTabStyle" TargetType="TabItem">
        <Setter Property="Height" Value="44"/>
        <Setter Property="Padding" Value="14,8"/>
        <Setter Property="FontFamily" Value="Segoe UI"/>
        <Setter Property="FontSize" Value="13"/>
        <Setter Property="Template">
            <Setter.Value>
                <ControlTemplate TargetType="TabItem">
                    <Grid>
                        <VisualStateManager.VisualStateGroups>
                            <VisualStateGroup x:Name="CommonStates">
                                <VisualState x:Name="Normal"/>
                                <VisualState x:Name="MouseOver"><Storyboard><DoubleAnimation Storyboard.TargetName="PageHover" Storyboard.TargetProperty="Opacity" To="1" Duration="0:0:0"/></Storyboard></VisualState>
                                <VisualState x:Name="Disabled"><Storyboard><DoubleAnimation Storyboard.TargetName="TemplateTopUnselected" Storyboard.TargetProperty="Opacity" To="0.45" Duration="0:0:0"/></Storyboard></VisualState>
                            </VisualStateGroup>
                            <VisualStateGroup x:Name="SelectionStates"><VisualState x:Name="Selected"/><VisualState x:Name="Unselected"/></VisualStateGroup>
                            <VisualStateGroup x:Name="FocusStates">
                                <VisualState x:Name="Focused"><Storyboard><DoubleAnimation Storyboard.TargetName="FocusVisualElement" Storyboard.TargetProperty="Opacity" To="1" Duration="0:0:0"/></Storyboard></VisualState>
                                <VisualState x:Name="Unfocused"/>
                            </VisualStateGroup>
                        </VisualStateManager.VisualStateGroups>
                        <Grid x:Name="TemplateTopSelected" Visibility="Collapsed">
                            <Border Background="#EAF3FA" CornerRadius="4,4,0,0"/>
                            <Border Height="3" VerticalAlignment="Bottom" Background="{StaticResource LabAccent}"/>
                            <ContentControl x:Name="HeaderTopSelected" Margin="{TemplateBinding Padding}" VerticalAlignment="Center" IsTabStop="False" FontWeight="Bold"/>
                        </Grid>
                        <Grid x:Name="TemplateTopUnselected" Visibility="Collapsed">
                            <Border Background="White"/>
                            <Border x:Name="PageHover" Background="#F0F4F8" CornerRadius="4" Opacity="0"/>
                            <ContentControl x:Name="HeaderTopUnselected" Margin="{TemplateBinding Padding}" VerticalAlignment="Center" IsTabStop="False" Opacity="0.78"/>
                        </Grid>
                        <Border x:Name="FocusVisualElement" BorderBrush="{StaticResource LabAccent}" BorderThickness="1" Margin="2" Opacity="0" IsHitTestVisible="False"/>
                    </Grid>
                </ControlTemplate>
            </Setter.Value>
        </Setter>
    </Style>
    <DataTemplate x:Key="SearchWorkspaceHeader">
        <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
            <Path Data="{StaticResource WorkspaceSearchIcon}" Stroke="#27618A" StrokeThickness="1.5" Width="17" Height="17" Stretch="Uniform" Margin="0,0,8,0"/>
            <TextBlock Text="{Binding Mode=OneTime}" FontWeight="SemiBold" VerticalAlignment="Center"/>
        </StackPanel>
    </DataTemplate>
    <DataTemplate x:Key="AnalysisWorkspaceHeader">
        <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
            <Path Data="{StaticResource WorkspaceReportIcon}" Stroke="#27618A" StrokeThickness="1.5" Width="17" Height="17" Stretch="Uniform" Margin="0,0,8,0"/>
            <TextBlock Text="{Binding Mode=OneTime}" FontWeight="SemiBold" VerticalAlignment="Center"/>
        </StackPanel>
    </DataTemplate>
    <!-- AnalysisView / RemoveTabStyle: a quiet inactive document, a distinct active
         document joined to the content surface, plus a reusable close template. -->
    <Style x:Key="ReportTabItemStyle" TargetType="controls:CachedTabItem">
        <Setter Property="Height" Value="36"/>
        <Setter Property="Background" Value="#E9EEF3"/>
        <Setter Property="Foreground" Value="#334155"/>
        <Setter Property="Template">
            <Setter.Value>
                <ControlTemplate TargetType="controls:CachedTabItem">
                    <Grid>
                        <VisualStateManager.VisualStateGroups>
                            <VisualStateGroup x:Name="CommonStates">
                                <VisualState x:Name="Normal"/>
                                <VisualState x:Name="MouseOver"><Storyboard><DoubleAnimation Storyboard.TargetName="DocumentHover" Storyboard.TargetProperty="Opacity" To="1" Duration="0:0:0"/></Storyboard></VisualState>
                                <VisualState x:Name="Disabled"><Storyboard><DoubleAnimation Storyboard.TargetName="UnselectedBorder" Storyboard.TargetProperty="Opacity" To="0.45" Duration="0:0:0"/></Storyboard></VisualState>
                            </VisualStateGroup>
                            <VisualStateGroup x:Name="SelectionStates"><VisualState x:Name="Selected"/><VisualState x:Name="Unselected"/></VisualStateGroup>
                            <VisualStateGroup x:Name="FocusStates">
                                <VisualState x:Name="Focused"><Storyboard><DoubleAnimation Storyboard.TargetName="FocusVisualElement" Storyboard.TargetProperty="Opacity" To="1" Duration="0:0:0"/></Storyboard></VisualState>
                                <VisualState x:Name="Unfocused"/>
                            </VisualStateGroup>
                        </VisualStateManager.VisualStateGroups>
                        <Grid x:Name="TemplateTopSelected" Visibility="Collapsed" Background="White">
                            <Border BorderThickness="1,1,1,0" BorderBrush="#91A9BF" Background="White" CornerRadius="5,5,0,0"/>
                            <Border Height="3" VerticalAlignment="Top" Background="{StaticResource LabAccent}" CornerRadius="4,4,0,0"/>
                            <ContentControl x:Name="HeaderTopSelected" Margin="{TemplateBinding Padding}" VerticalAlignment="Center" FontWeight="SemiBold" IsTabStop="False"/>
                        </Grid>
                        <Grid x:Name="TemplateTopUnselected" Visibility="Collapsed">
                            <Border x:Name="UnselectedBorder" Background="#E9EEF3" BorderBrush="#D2DCE5" BorderThickness="1" CornerRadius="5,5,0,0"/>
                            <Border x:Name="DocumentHover" Background="#D9E7F2" Opacity="0" CornerRadius="5,5,0,0"/>
                            <ContentControl x:Name="HeaderTopUnselected" Margin="{TemplateBinding Padding}" VerticalAlignment="Center" IsTabStop="False" Opacity="0.84"/>
                        </Grid>
                        <Border x:Name="FocusVisualElement" BorderBrush="{StaticResource LabAccent}" BorderThickness="1" Margin="2" Opacity="0" IsHitTestVisible="False"/>
                    </Grid>
                </ControlTemplate>
            </Setter.Value>
        </Setter>
        <Setter Property="Padding" Value="10,3"/>
        <Setter Property="Margin" Value="0,0,3,0"/>
        <Setter Property="FontSize" Value="13"/>
        <Setter Property="FontFamily" Value="Segoe UI"/>
    </Style>
'''+s[b:]
a=s.index('    <Style x:Key="ScrollableReportTabs"');b=s.index('    <!-- ScrollViewer',a)
s=s[:a]+'''    <Style x:Key="TabRailButton" TargetType="controls:PathRepeatButton" BasedOn="{StaticResource NavigationStyle}">
        <Setter Property="Width" Value="26"/>
        <Setter Property="Height" Value="30"/>
        <Setter Property="Background" Value="#F2F6FA"/>
        <Setter Property="PathColor" Value="#39556D"/>
        <Setter Property="MouseOverColor" Value="#DCEAF4"/>
        <Setter Property="MousePressColor" Value="#C2D8E9"/>
        <Setter Property="PathBgOpacity" Value="1"/>
        <Setter Property="PathMargin" Value="8,9"/>
    </Style>
    <Style x:Key="ScrollableReportTabs" TargetType="controls:CachedTabControl">
        <Setter Property="Template">
            <Setter.Value>
                <ControlTemplate TargetType="controls:CachedTabControl">
                    <Grid x:Name="TemplateTop">
                        <Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/></Grid.RowDefinitions>
                        <Border Background="#F2F6FA" BorderBrush="#B8C9D8" BorderThickness="0,0,0,1" Padding="3,5,3,0">
                            <Grid>
                                <Grid.ColumnDefinitions><ColumnDefinition Width="Auto"/><ColumnDefinition Width="*"/><ColumnDefinition Width="Auto"/></Grid.ColumnDefinitions>
                                <StackPanel x:Name="HeaderLeftRail" Visibility="Collapsed" Orientation="Horizontal" VerticalAlignment="Center" Margin="0,0,3,0">
                                    <controls:PathRepeatButton x:Name="PART_HeaderFirst" Style="{StaticResource TabRailButton}" Data="{StaticResource NavigateFirst}" a11y:BrowserAccessibility.Name="처음 탭"/>
                                    <controls:PathRepeatButton x:Name="PART_HeaderPrevious" Style="{StaticResource TabRailButton}" Data="{StaticResource NavigatePrevious}" a11y:BrowserAccessibility.Name="이전 탭"/>
                                </StackPanel>
                                <ScrollViewer x:Name="HeaderScrollViewer" Grid.Column="1" HorizontalScrollBarVisibility="Hidden" VerticalScrollBarVisibility="Disabled" Padding="0">
                                    <TabPanel x:Name="TabPanelTop"/>
                                </ScrollViewer>
                                <StackPanel x:Name="HeaderRightRail" Grid.Column="2" Visibility="Collapsed" Orientation="Horizontal" VerticalAlignment="Center" Margin="3,0,0,0">
                                    <controls:PathRepeatButton x:Name="PART_HeaderNext" Style="{StaticResource TabRailButton}" Data="{StaticResource NavigateNext}" a11y:BrowserAccessibility.Name="다음 탭"/>
                                    <controls:PathRepeatButton x:Name="PART_HeaderLast" Style="{StaticResource TabRailButton}" Data="{StaticResource NavigateLast}" a11y:BrowserAccessibility.Name="마지막 탭"/>
                                </StackPanel>
                            </Grid>
                        </Border>
                        <Border Grid.Row="1" BorderBrush="#B8C9D8" BorderThickness="1,0,1,1" Background="{StaticResource LabSurface}">
                            <ContentPresenter x:Name="ContentTop"/>
                        </Border>
                    </Grid>
                </ControlTemplate>
            </Setter.Value>
        </Setter>
    </Style>
'''+s[b:]
# All panels and buttons share the same visual vocabulary. Preserve actual controls and bindings.
s=s.replace('<SolidColorBrush x:Key="LabPanel" Color="#E9EBF0" />','<SolidColorBrush x:Key="LabPanel" Color="#F1F5F9" />')
s=s.replace('<SolidColorBrush x:Key="LabBorder" Color="#BBC7D3" />','<SolidColorBrush x:Key="LabBorder" Color="#CDD8E2" />')
s=s.replace('<Setter Property="Padding" Value="10" />','<Setter Property="Padding" Value="12" />\n        <Setter Property="CornerRadius" Value="5" />',1)
a=s.index('    <Style TargetType="Button">');b=s.index('    <Style TargetType="ComboBox">',a)
part=s[a:b]
part=part.replace('<Border\n                        x:Name="BackgroundBorder"','<Grid x:Name="ButtonRoot">\n                    <Border\n                        x:Name="BackgroundBorder"')
part=part.replace('BorderThickness="{TemplateBinding BorderThickness}">','BorderThickness="{TemplateBinding BorderThickness}" CornerRadius="4"/>')
part=part.replace('                        <VisualStateManager.VisualStateGroups>','                        <VisualStateManager.VisualStateGroups>',1)
part=part.replace('Storyboard.TargetName="BackgroundBorder"','Storyboard.TargetName="ButtonHover"',1).replace('To="0.8"','To="0.08"',1)
i=part.index('<VisualState x:Name="Pressed">')
part=part[:i]+part[i:].replace('Storyboard.TargetName="BackgroundBorder"','Storyboard.TargetName="ButtonHover"',1).replace('To="0.65"','To="0.16"',1)
i=part.index('<VisualState x:Name="Disabled">')
part=part[:i]+part[i:].replace('Storyboard.TargetName="BackgroundBorder"','Storyboard.TargetName="ButtonRoot"',1)
part=part.replace('                        </VisualStateManager.VisualStateGroups>','''                            <VisualStateGroup x:Name="FocusStates">
                                <VisualState x:Name="Focused"><Storyboard><DoubleAnimation Storyboard.TargetName="ButtonFocus" Storyboard.TargetProperty="Opacity" To="1" Duration="0:0:0"/></Storyboard></VisualState>
                                <VisualState x:Name="Unfocused"/>
                            </VisualStateGroup>
                        </VisualStateManager.VisualStateGroups>
                        <Border x:Name="ButtonHover" Background="#164E78" Opacity="0" CornerRadius="4" IsHitTestVisible="False"/>''')
part=part.replace('                    </Border>\n                </ControlTemplate>','                        <Border x:Name="ButtonFocus" BorderBrush="#0C74C5" BorderThickness="1" Margin="2" CornerRadius="3" Opacity="0" IsHitTestVisible="False"/>\n                    </Grid>\n                </ControlTemplate>')
s=s[:a]+part+s[b:]
theme.write_text(s)
# Only show overflow navigation when the intrinsic header strip exceeds the available width.
# The state is calculated from the native scroll extent, not the number of tabs or an artificial maximum.
edit(P+'Demo.Web.Controls/CachedTabControl.cs','''        private FrameworkElement _headerPanel;''','''        private FrameworkElement _headerPanel;
        private FrameworkElement _headerLeftRail, _headerRightRail;''')
edit(P+'Demo.Web.Controls/CachedTabControl.cs','''            _headerPanel = GetTemplateChild("TabPanelTop") as FrameworkElement;
            _revealSelected = true;''','''            _headerPanel = GetTemplateChild("TabPanelTop") as FrameworkElement;
            _headerLeftRail = GetTemplateChild("HeaderLeftRail") as FrameworkElement;
            _headerRightRail = GetTemplateChild("HeaderRightRail") as FrameworkElement;
            _revealSelected = true;''')
edit(P+'Demo.Web.Controls/CachedTabControl.cs','''        private void OnLayoutUpdated(object sender, EventArgs e)
        {
            if (_headerScroll == null''','''        private void OnLayoutUpdated(object sender, EventArgs e)
        {
            UpdateHeaderNavigation();
            if (_headerScroll == null''')
edit(P+'Demo.Web.Controls/CachedTabControl.cs','''        private void Attach(TabWorkspace<ITabSession> workspace)''','''        private void UpdateHeaderNavigation()
        {
            if (_headerScroll == null || _headerLeftRail == null || _headerRightRail == null ||
                _headerScroll.ViewportWidth <= 0 || ActualWidth <= 0) return;
            // The comparison uses the entire available strip, excluding permanent outer padding.
            // It cannot become stuck in an overflow layout merely because the buttons consume space.
            double available = Math.Max(0, ActualWidth - 6);
            var visibility = _headerScroll.ExtentWidth > available + 1
                ? Visibility.Visible : Visibility.Collapsed;
            if (_headerLeftRail.Visibility != visibility) _headerLeftRail.Visibility = visibility;
            if (_headerRightRail.Visibility != visibility) _headerRightRail.Visibility = visibility;
        }

        private void Attach(TabWorkspace<ITabSession> workspace)''')
# Fixed workspace-level navigation and separate closable documents.
edit(P+'MmsWebLab/MainPage.xaml','''            <TabItem Header="CDU 검색 및 미리보기">''','''            <TabItem Header="CDU 검색 및 미리보기" Style="{StaticResource WorkspacePageTabStyle}" HeaderTemplate="{StaticResource SearchWorkspaceHeader}">''')
edit(P+'MmsWebLab/MainPage.xaml','''            <TabItem Header="분석 Report">''','''            <TabItem Header="분석 Report" Style="{StaticResource WorkspacePageTabStyle}" HeaderTemplate="{StaticResource AnalysisWorkspaceHeader}">''')
p=root/(P+'MmsWebLab/MainPage.xaml');s=p.read_text()
a=s.index('                    <WrapPanel Orientation="Horizontal" Margin="0,0,0,8">');b=s.index('                    <StackPanel Grid.Row="1"',a)
s=s[:a]+'''                    <Border Background="#F5F8FB" BorderBrush="{StaticResource LabBorder}" BorderThickness="1" CornerRadius="5" Padding="8" Margin="0,0,0,8">
                        <StackPanel>
                            <TextBlock Text="REPORT WORKSPACE" Foreground="{StaticResource LabMuted}" FontSize="11" FontWeight="Bold" Margin="2,0,0,4"/>
                            <WrapPanel Orientation="Horizontal">
                                <StackPanel Orientation="Horizontal" Margin="0,2,10,4">
                                    <ComboBox Width="88" a11y:BrowserAccessibility.Name="Report 계측 데이터 개수"
                                        ItemsSource="{Binding Counts, Mode=OneTime}" SelectedItem="{Binding DataCount, Mode=TwoWay}"/>
                                    <Button Content="Report 추가" Command="{Binding AddCommand, Mode=OneWay}" Margin="4,0"
                                        Background="{StaticResource LabAccent}" Foreground="{StaticResource LabAccentText}"/>
                                    <Button Content="재사용" Command="{Binding ReopenCommand, Mode=OneWay}"/>
                                </StackPanel>
                                <StackPanel Orientation="Horizontal" Margin="0,2,10,4">
                                    <TextBlock Text="순서" VerticalAlignment="Center" Margin="0,0,5,0" Foreground="{StaticResource LabMuted}"/>
                                    <Button Content="←" Width="30" a11y:BrowserAccessibility.Name="선택 탭 왼쪽 이동" Command="{Binding MoveLeftCommand, Mode=OneWay}"/>
                                    <Button Content="→" Width="30" Margin="3,0" a11y:BrowserAccessibility.Name="선택 탭 오른쪽 이동" Command="{Binding MoveRightCommand, Mode=OneWay}"/>
                                    <TextBlock Text="탭 이동" Margin="7,0,4,0" VerticalAlignment="Center" Foreground="{StaticResource LabMuted}"/>
                                    <ComboBox Width="140" MaxDropDownHeight="180" a11y:BrowserAccessibility.Name="Report 탭 이동" ItemsSource="{Binding Workspace.Items, Mode=OneTime}"
                                        DisplayMemberPath="Title" a11y:BrowserAccessibility.Value="{Binding SelectedEntry.Title, Mode=OneWay}" SelectedItem="{Binding SelectedEntry, Mode=TwoWay}"/>
                                </StackPanel>
                                <StackPanel Orientation="Horizontal" Margin="0,2,0,4">
                                    <Button Content="선택 탭 닫기" Command="{Binding CloseCommand, Mode=OneWay}"/>
                                    <Button Content="다른 탭 닫기" Command="{Binding CloseOthersCommand, Mode=OneWay}" Margin="4,0"/>
                                    <Button Content="전체 닫기" Command="{Binding CloseAllCommand, Mode=OneWay}"/>
                                </StackPanel>
                            </WrapPanel>
                        </StackPanel>
                    </Border>
'''+s[b:]
s=s.replace('                        <local:CachedReportTabControl.TabHeaderTemplate>\n                            <DataTemplate>\n                                <ContentControl Content="{Binding Mode=OneWay}" ContentTemplate="{StaticResource ReportTabHeaderTemplate}"/>\n                            </DataTemplate>\n                        </local:CachedReportTabControl.TabHeaderTemplate>','                        <local:CachedReportTabControl.TabHeaderTemplate>\n                            <DataTemplate>\n                                <ContentControl Content="{Binding Mode=OneWay}" ContentTemplate="{StaticResource ReportTabHeaderTemplate}"/>\n                            </DataTemplate>\n                        </local:CachedReportTabControl.TabHeaderTemplate>')
p.write_text(s)
# Consistent map toolbars: the zoom readout has a dedicated row rather than wrapping unpredictably.
edit(P+'Demo.Web.Visualization/MapView.xaml','''            <TextBlock x:Name="ZoomPercent" Text="100%" VerticalAlignment="Center" Margin="4,0"/>
        </WrapPanel>''','''        </WrapPanel>
        <TextBlock x:Name="ZoomPercent" Text="100%" FontSize="11" Foreground="{StaticResource LabMuted}" HorizontalAlignment="Right" Margin="0,3,4,0"/>''')
# Group filter actions and map settings using shared panel chrome without changing their binding contracts.
p=root/(P+'MmsWebLab/ReportView.xaml');s=p.read_text()
s=s.replace('        <StackPanel Margin="0,0,0,8">\n            <WrapPanel','        <StackPanel Margin="0,0,0,8">\n            <Border Background="#F5F8FB" BorderBrush="{StaticResource LabBorder}" BorderThickness="1" CornerRadius="5" Padding="8" Margin="0,0,0,6">\n            <StackPanel>\n            <TextBlock Text="계측 데이터 · 필터와 선택" FontWeight="SemiBold" Foreground="{StaticResource LabMuted}" FontSize="12" Margin="0,0,0,5"/>\n            <WrapPanel',1)
needle='''            <WrapPanel Orientation="Horizontal" Margin="0,0,0,6">
                <TextBlock Text="맵 모드"'''
assert s.count(needle)==1
s=s.replace(needle,'''            <Border Height="1" Background="#DCE5ED" Margin="0,3,0,6"/>
            <TextBlock Text="맵 표시 · 시각화 옵션" FontWeight="SemiBold" Foreground="{StaticResource LabMuted}" FontSize="12" Margin="0,0,0,5"/>
            <WrapPanel Orientation="Horizontal" Margin="0,0,0,6">
                <TextBlock Text="맵 모드"''')
needle='''            <Border
                Background="{StaticResource LabPanel}"
                BorderBrush="{StaticResource LabBorder}"'''
assert s.count(needle)>=1
s=s.replace(needle,'''            </StackPanel>
            </Border>
            <Border
                CornerRadius="4"
                Background="#EAF3FA"
                BorderBrush="#BCD3E5"''',1)
p.write_text(s)
edit(P+'MmsWebLab.Browser/wwwroot/index.html','122-candidate','122-r7-candidate',3)
# Code review: record actual original roles and implementation decisions, not a styling equivalence claim.
with zipfile.ZipFile(ov) as z: files={n:z.read(n) for n in z.namelist()}
architecture=json.loads(files['mms/assets/architecture.json'])
review_data=json.loads(files['mms/assets/code-reviews.json'])
reviews7={
'Demo.Web.Controls/CachedTabControl.cs':('탭 역할과 수명 경계','private void UpdateHeaderNavigation()','원본 AnalysisView의 RemoveTabStyle과 CTabControl/TabHorizontalScrollViewer: 헤더 탐색과 선택·View 캐시를 분리한다. 웹에서는 native scroll extent로 overflow를 판단하고 버튼을 필요한 경우에만 보여준다. 원본 ViewType 생성 및 SafetySelectedIndex의 의도를 Workspace와 실제 선택/캐시 계약으로 보존하며, 원본의 Dispatcher·RoutedEvent 구현을 그대로 복사한 것은 아니다.'),
'Demo.Web.Controls/CachedTabHeader.cs':('헤더 표시 데이터와 닫기 권한','public CachedTabHeader(','원본 CTabItem의 IsButtonVisible, ButtonTemplate 및 Header 표현을 참고한다. 웹 헤더는 Title/Key/CloseVisibility/Command로 표시와 업무를 분리하고 고정 탭은 닫기 버튼을 생성하지 않는다.'),
'MmsWebLab/LabTheme.xaml':('탭 유형별 ControlTemplate','x:Key="WorkspacePageTabStyle"','원본 TabStyle.xaml은 44px의 CTabControlReportStyle(Report 유형·홈), RemoveTabStyle(닫을 수 있는 작업 탭), ResultTabStyle(결과 탭), 텍스트·비삭제 변형을 구분한다. 웹의 상위 CDU/Report 이동은 아이콘과 선택 표시가 있는 고정 내비게이션, 내부 Report는 닫기 가능한 문서 탭, 분석 패널은 동시 표시 구성이다. OpenSilver native template parts 및 VSM을 사용하며 WPF Trigger와 실제 결과 탭 전체를 재현했다고 주장하지 않는다.'),
'MmsWebLab/MainPage.xaml':('상위 화면과 분석 문서 구분','x:Name="WorkspacePages"','AnalysisWorkSpaceView의 상위 기능 탭과 AnalysisView의 다중 Report를 분리하는 원본 구조를 참고한다. 웹에서는 고정 CDU/Report 이동과 실제 지연 실체화되는 문서 탭을 구분하고 생성/재사용, 순서/이동, 닫기 명령을 그룹화한다.'),
'MmsWebLab/ReportView.xaml':('분석 도구와 결과 화면의 구성','Text="계측 데이터 · 필터와 선택"','MeasureReportView의 결과 컨트롤과 공통 스타일의 역할을 참고한다. 현재 웹 시연은 WaferMap·DieMap·차트·상세·썸네일의 관계를 함께 보여주므로 가짜 탭을 추가하지 않는다. 필터·선택과 표시 옵션을 구분하고 동일 데이터와 선택 계약을 유지한다.')}
for rel,(title,anchor,desc) in reviews7.items():
    lines=(root/'projects'/rel).read_text().splitlines()
    hits=[i+1 for i,l in enumerate(lines) if anchor in l]
    assert len(hits)==1,(rel,anchor,hits)
    key='review-'+rel
    review_data[rel]={'title':title,'description':desc,'inspect':key}
    architecture[key]={'title':title,'type':'구현 코드 리뷰','desc':desc,'refs':[{'file':rel,'line':hits[0],'anchor':anchor}],'source':'web','graph':'assemblies'}
for item in architecture.values():
    if item.get('source')!='web':continue
    for ref in item['refs']:
        lines=(root/'projects'/ref['file']).read_text().splitlines()
        old=ref['line']
        if 0<old<=len(lines) and ref['anchor'] in lines[old-1]:continue
        matches=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l]
        assert matches,(ref['file'],ref['anchor'])
        ref['line']=min(matches,key=lambda i:abs(i-old))
files['mms/assets/code-reviews.json']=json.dumps(review_data,ensure_ascii=False).encode()
files['mms/assets/architecture.json']=json.dumps(architecture,ensure_ascii=False,separators=(',',':')).encode()
# Keep the editorial portfolio intact, but the embedded technical client receives a dedicated product surface.
files['mms/assets/portfolio.css']+=b'\n#lab-page .wasm-shell{border:1px solid #cbd7e2;border-radius:8px!important;background:white;box-shadow:0 6px 20px #1836500d}#lab-page .wasm-toolbar{background:#f2f6fa;border-bottom:1px solid #d4e0ea;padding:12px 16px;color:#23384b;border-radius:8px 8px 0 0}#lab-page .wasm-toolbar button{border-radius:4px!important;border-color:#c4d2df;background:white;color:#28445c}#lab-page .wasm-toolbar button:hover{background:#e5eff7}#lab-page .wasm-host{background:white;border-radius:0 0 8px 8px}#lab-page .wasm-host iframe{border:0}\n'
with zipfile.ZipFile(ov,'w',zipfile.ZIP_DEFLATED) as z:
    for name,raw in files.items():z.writestr(name,raw)
# Actual visual regression: test real vector rail geometry, fixed navigation vs document header,
# no overflow rail for one report, all header titles accessible after scrolling, and preserve selection.
p=integration/'browser.py';s=p.read_text()
old="first=loc('Report-6');last=loc('Report-17');end=loc('›|');begin=loc('|‹')"
assert s.count(old)==1
s=s.replace(old,"first=loc('Report-6');last=loc('Report-17');end=frame.locator('[aria-label=\"마지막 탭\"]').filter(visible=True);begin=frame.locator('[aria-label=\"처음 탭\"]').filter(visible=True)")
needle="        click('Report 열기 / 재사용');wait(r'전체 640 / 선택 0 / 제외 0',True)"
assert s.count(needle)==1
s=s.replace(needle,needle+'''
        for _ in range(30):
            if not frame.locator('[aria-label="마지막 탭"]').filter(visible=True).count():break
            page.wait_for_timeout(100)
        else:raise AssertionError('overflow navigation visible for one report')
        assert loc('CDU 검색 및 미리보기').is_visible() and loc('분석 Report').is_visible()
        assert frame.locator('[aria-label="탭 닫기"]').filter(visible=True).count()==1
        loc('분석 Report').scroll_into_view_if_needed()
        page.screenshot(path=str(D/'workspace-document-header.png'))
        mark('fixed workspace header and distinct closable document; no unnecessary overflow rail')
''')
p.write_text(s)
compile(s,str(p),'exec')
for p in root.rglob('*.xaml'):ET.parse(p)

# 122 r8: complete the original AnalysisView empty state and distinguish missing image metadata.
p=root/(P+'MmsWebLab/AnalysisWorkspaceViewModel.cs');s=p.read_text()
s=s.replace('using System.Windows.Input;','using System.Windows.Input;\nusing System.Windows;')
assert s.count('OnPropertyChanged(nameof(ReportStatus))')==6
s=s.replace('OnPropertyChanged(nameof(ReportStatus))','NotifyReportPresentation()')
anchor='        public int[] Counts'
assert s.count(anchor)==1
s=s.replace(anchor,'''        // Empty-state UI is derived from the real workspace, not a second tab state store.
        public Visibility ReportTabsVisibility => Workspace.Items.Count == 0 ? Visibility.Collapsed : Visibility.Visible;
        public Visibility ReportEmptyVisibility => Workspace.Selected == null ? Visibility.Visible : Visibility.Collapsed;
        public string ReportEmptyTitle => Workspace.Items.Count == 0 ? "새 분석 Report를 시작하세요" : "등록된 Report 탭을 선택하세요";
        public string ReportEmptyMessage => Workspace.Items.Count == 0
            ? "CDU 검색 결과에서 Report를 열거나, 위에서 계측 데이터 개수를 선택해 Report를 추가하세요."
            : "선택한 탭의 분석 데이터와 View를 처음 생성합니다. 이미 열린 Report는 기존 View와 상태를 재사용합니다.";

'''+anchor)
anchor='        private void OnSelectionChanged()'
assert s.count(anchor)==1
s=s.replace(anchor,'''        private void NotifyReportPresentation() => ResourceCleanup.RunAll(
            () => OnPropertyChanged(nameof(ReportStatus)),
            () => OnPropertyChanged(nameof(ReportTabsVisibility)),
            () => OnPropertyChanged(nameof(ReportEmptyVisibility)),
            () => OnPropertyChanged(nameof(ReportEmptyTitle)),
            () => OnPropertyChanged(nameof(ReportEmptyMessage)));

'''+anchor)
p.write_text(s)
p=root/(P+'MmsWebLab/MainPage.xaml');s=p.read_text()
old='''                    <Grid.RowDefinitions>
                        <RowDefinition Height="Auto"/>
                        <RowDefinition Height="Auto"/>
                        <RowDefinition Height="Auto"/>
                    </Grid.RowDefinitions>'''
assert s.count(old)==1
s=s.replace(old,old.replace('                    </Grid.RowDefinitions>','                        <RowDefinition Height="Auto"/>\n                    </Grid.RowDefinitions>'))
old='''                        x:Name="ReportTabs"
                        Style="{StaticResource ScrollableReportTabs}"'''
assert s.count(old)==1
s=s.replace(old,'''                        x:Name="ReportTabs"
                        Visibility="{Binding ReportTabsVisibility, Mode=OneWay}"
                        Style="{StaticResource ScrollableReportTabs}"''')
old='''                    </local:CachedReportTabControl>
                </Grid>'''
assert s.count(old)==1
s=s.replace(old,'''                    </local:CachedReportTabControl>
                    <Border Grid.Row="3" Visibility="{Binding ReportEmptyVisibility, Mode=OneWay}"
                            Background="#F7FAFC" BorderBrush="{StaticResource LabBorder}" BorderThickness="1"
                            CornerRadius="5" Margin="0,5,0,0" Padding="22,30">
                        <StackPanel MaxWidth="500" HorizontalAlignment="Center">
                            <Border Background="#E6F0F8" CornerRadius="8" Width="46" Height="46" HorizontalAlignment="Center" Margin="0,0,0,12">
                                <Path Data="{StaticResource WorkspaceReportIcon}" Stroke="#27618A" StrokeThickness="1.5" Width="24" Height="24" Stretch="Uniform" HorizontalAlignment="Center" VerticalAlignment="Center"/>
                            </Border>
                            <TextBlock Text="{Binding ReportEmptyTitle, Mode=OneWay}" FontSize="16" FontWeight="SemiBold" TextWrapping="Wrap" TextAlignment="Center"/>
                            <TextBlock Text="{Binding ReportEmptyMessage, Mode=OneWay}" Foreground="{StaticResource LabMuted}" TextWrapping="Wrap" TextAlignment="Center" Margin="0,7,0,0"/>
                        </StackPanel>
                    </Border>
                </Grid>''')
p.write_text(s)
edit(P+'Demo.Web.Imaging/MeasureDataInfo.cs','''        public string ImageCaption => $"{CDText} · {PatternName}";''','''        public string ImageCaption => NoImageInfo ? $"{CDText} · 이미지 없음" : $"{CDText} · {PatternName}";''')
edit(P+'Demo.Web.Imaging/ThumbnailCell.xaml','''                <RowDefinition Height="90"/>
                <RowDefinition Height="Auto"/>
                <RowDefinition Height="Auto"/>''','''                <RowDefinition Height="90"/>
                <RowDefinition Height="28"/>
                <RowDefinition Height="Auto"/>''')
edit(P+'Demo.Web.Imaging/ThumbnailCell.xaml','''Text="{Binding ImageCaption, Mode=OneWay}" FontSize="10" TextWrapping="Wrap"''','''Text="{Binding ImageCaption, Mode=OneWay}" FontSize="10" TextWrapping="Wrap" VerticalAlignment="Center"''')
edit(P+'MmsWebLab.Browser/wwwroot/index.html','122-r7-candidate','122-r8-candidate',3)
# Fix the review wording: a collapsed button may still exist as a template element.
with zipfile.ZipFile(ov) as z: files={n:z.read(n) for n in z.namelist()}
architecture=json.loads(files['mms/assets/architecture.json']);review_data=json.loads(files['mms/assets/code-reviews.json'])
for name in ['Demo.Web.Controls/CachedTabHeader.cs']:
    review_data[name]['description']=review_data[name]['description'].replace('닫기 버튼을 생성하지 않는다','닫기 버튼을 표시하지 않는다')
    architecture['review-'+name]['desc']=review_data[name]['description']
extra={
'MmsWebLab/AnalysisWorkspaceViewModel.cs':('빈 화면과 실제 상태 연결','public Visibility ReportEmptyVisibility','원본 AnalysisView는 Panels.Count가 0일 때 보고서 작성 배경을 보여준다. 웹에서는 동일한 목적을 실제 Workspace.Items 및 Selected에 연결한 Empty State로 표현한다. 헤더 등록과 View 실체화의 차이를 직접 안내하고 별도 화면 상태 저장소를 만들지 않는다.'),
'Demo.Web.Imaging/MeasureDataInfo.cs':('이미지 정보와 실제 리소스 구분','public string ImageCaption','원본의 이미지 정보 없는 계측 항목과 표시용 이미지를 구분하는 계약을 참조한다. 시연의 합성 이미지가 없는 ID는 명시적으로 이미지 없음으로 표현하고 원본 버튼을 비활성화한다. 실제 회사 이미지가 아니라 합성 메타데이터 검증이다.')}
for rel,(title,anchor,desc) in extra.items():
    lines=(root/'projects'/rel).read_text().splitlines()
    hits=[i+1 for i,l in enumerate(lines) if anchor in l]
    assert len(hits)==1,(rel,anchor,hits)
    key='review-'+rel
    review_data[rel]={'title':title,'description':desc,'inspect':key}
    architecture[key]={'title':title,'type':'구현 코드 리뷰','desc':desc,'refs':[{'file':rel,'line':hits[0],'anchor':anchor}],'source':'web','graph':'assemblies'}
for item in architecture.values():
    if item.get('source')!='web':continue
    for ref in item['refs']:
        lines=(root/'projects'/ref['file']).read_text().splitlines()
        old=ref['line']
        if 0<old<=len(lines) and ref['anchor'] in lines[old-1]:continue
        matches=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l]
        assert matches,(ref['file'],ref['anchor'])
        ref['line']=min(matches,key=lambda i:abs(i-old))
files['mms/assets/code-reviews.json']=json.dumps(review_data,ensure_ascii=False).encode()
files['mms/assets/architecture.json']=json.dumps(architecture,ensure_ascii=False,separators=(',',':')).encode()
with zipfile.ZipFile(ov,'w',zipfile.ZIP_DEFLATED) as z:
    for name,raw in files.items():z.writestr(name,raw)
p=integration/'browser.py';s=p.read_text()
anchor="        for _ in range(12): click('Report 추가')\n        wait(r'열린 Report 12 / 생성된 세션 0',True)"
assert s.count(anchor)==1
s=s.replace(anchor,'''        wait('새 분석 Report를 시작하세요')
        loc('새 분석 Report를 시작하세요').scroll_into_view_if_needed()
        page.screenshot(path=str(D/'workspace-empty.png'))
        for _ in range(12): click('Report 추가')
        wait(r'열린 Report 12 / 생성된 세션 0',True)
        wait('등록된 Report 탭을 선택하세요')
        loc('등록된 Report 탭을 선택하세요').scroll_into_view_if_needed()
        page.screenshot(path=str(D/'workspace-lazy.png'))
        mark('actual empty workspace and unselected lazy headers have distinct visible guidance')''')
anchor="        mark('actual WPF-inspired overlay navigation endpoints')"
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'''
        assert frame.get_by_text(re.compile(r'^[0-9.]+ · 이미지 없음$')).filter(visible=True).count()>0
        mark('missing image metadata is distinguished from generated image pattern')
''')
p.write_text(s);compile(s,str(p),'exec')
for p in root.rglob('*.xaml'):ET.parse(p)

# 122 r9: distinguish measurement weakness (orange center) from user selection (purple ring).
# No change to measurement/selection identity or reference coverage. Leave PNG packing probe independent.
edit(P+'Demo.Web.Visualization/MapSelectionRaster.cs','0xf2aa35u','0x7c3aedu')
edit(P+'Demo.Web.Visualization/DistributionPlot.cs','0xd9a83cu','0x7c3aedu')
edit(P+'MmsWebLab/ReportView.xaml','''                <TextBlock Text="○ 일반 계측 위치   ● 주황색: 합성 주의 위치 (Weak point)"
                           Foreground="{StaticResource LabMuted}" TextWrapping="Wrap" Margin="4"/>''','''                <StackPanel Orientation="Horizontal" VerticalAlignment="Center" Margin="4">
                    <Ellipse Width="7" Height="7" Stroke="#536879" StrokeThickness="1.5" VerticalAlignment="Center" Margin="0,0,4,0"/>
                    <TextBlock Text="일반 계측 위치" Foreground="{StaticResource LabMuted}" VerticalAlignment="Center"/>
                </StackPanel>
                <StackPanel Orientation="Horizontal" VerticalAlignment="Center" Margin="4">
                    <Ellipse Width="9" Height="9" Fill="#F7B75C" Stroke="#963C23" StrokeThickness="1.5" VerticalAlignment="Center" Margin="0,0,4,0"/>
                    <TextBlock Text="합성 주의 위치 (Weak point)" Foreground="{StaticResource LabMuted}" VerticalAlignment="Center"/>
                </StackPanel>
                <StackPanel Orientation="Horizontal" VerticalAlignment="Center" Margin="4">
                    <Ellipse Width="10" Height="10" Stroke="#7C3AED" StrokeThickness="2" VerticalAlignment="Center" Margin="0,0,4,0"/>
                    <TextBlock Text="보라색 테두리: 선택" Foreground="{StaticResource LabMuted}" VerticalAlignment="Center"/>
                </StackPanel>''')
edit(P+'MmsWebLab/ChartPanelView.xaml','''<TextBlock Text="한 픽셀에 밀집된 계측값도 전체 ID를 보존합니다. 점 / 영역 / Ctrl 선택"''','''<TextBlock Text="한 픽셀에 밀집된 계측값도 전체 ID를 보존합니다. 점 / 영역 / Ctrl 선택 · 보라색: 선택"''')
edit(P+'MmsWebLab/AnalysisWorkspaceViewModel.cs',''' / 생성된 세션 {Workspace.Items.Count(entry => entry.IsRealized)} / {_error}";''',''' / 생성된 세션 {Workspace.Items.Count(entry => entry.IsRealized)}" +
            (string.IsNullOrEmpty(_error) ? string.Empty : $" / {_error}");''')
edit(P+'MmsWebLab.Browser/wwwroot/index.html','122-r8-candidate','122-r9-candidate',3)
edit('verification/CoreTests/Program.cs','selected ? unchecked((int)0xff35aaf2u) : 0','selected ? unchecked((int)0xffed3a7cu) : 0')
# Verify actual decoded layers in browser, including the weak-point color that exists independently of selection.
for name in ('browser.py','gesture.py'):
    p=integration/name;s=p.read_text()
    for old in ('p[n]===242&&p[n+1]===170&&p[n+2]===53','p[n]===217&&p[n+1]===168&&p[n+2]===60'):
        assert s.count(old)==1,(name,old)
        s=s.replace(old,'p[n]===124&&p[n+1]===58&&p[n+2]===237')
    if name=='browser.py':
        s=s.replace('let map=false,chart=false;','let map=false,chart=false,weak=false;')
        s=s.replace('if(w===256&&p[n]===124','if(w===256&&p[n]===247&&p[n+1]===183&&p[n+2]===92&&p[n+3]===255)weak=true;if(w===256&&p[n]===124')
        s=s.replace('return {map,chart}}','return {map,chart,weak}}')
        s=s.replace("if colors['map'] and colors['chart']:break","if colors['map'] and colors['chart'] and colors['weak']:break")
        s=s.replace("mark('actual decoded map and chart correct RGBA selection colors')","mark('actual decoded map and chart purple selection; independent orange weak location')")
    p.write_text(s);compile(s,str(p),'exec')
# Keep review/source references exact after legend and status line changes.
with zipfile.ZipFile(ov) as z: files={n:z.read(n) for n in z.namelist()}
architecture=json.loads(files['mms/assets/architecture.json'])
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
with zipfile.ZipFile(ov,'w',zipfile.ZIP_DEFLATED) as z:
    for name,raw in files.items():z.writestr(name,raw)
for p in root.rglob('*.xaml'):ET.parse(p)

# Complete the final review corrections: actual CD-axis grid and project navigation restore.
# The y coordinate in DistributionIndex is 25+(36-CD)*22.5, so 2 CD units =45 px.
edit(P+'Demo.Web.Visualization/DistributionPlot.cs','for (int y = 25; y <= 205; y += 36)','for (int y = 25; y <= 205; y += 45)')
with zipfile.ZipFile(ov) as z: files={n:z.read(n) for n in z.namelist()}
js=files['mms/assets/portfolio.js'].decode()
old="""        function applyFilter(){
          const q=filter.value.trim().toLowerCase();let visible=0;"""
new="""        let beforeFilter=null;
        function applyFilter(){
          const q=filter.value.trim().toLowerCase(), filtering=!!q||reviewOnly.checked;
          const folders=[...byId('web-code-files').querySelectorAll('.project-node,.folder-node')];
          if(filtering&&beforeFilter===null)beforeFilter=new Map(folders.map(folder=>[folder,folder.open]));
          let visible=0;"""
assert js.count(old)==1
js=js.replace(old,new)
old="""          for(const folder of [...byId('web-code-files').querySelectorAll('.project-node,.folder-node')].reverse()){
            folder.hidden=![...folder.querySelectorAll('.code-file')].some(file=>!file.hidden);
            if((q||reviewOnly.checked)&&!folder.hidden)folder.open=true;
          }"""
new="""          for(const folder of folders.reverse()){
            folder.hidden=![...folder.querySelectorAll('.code-file')].some(file=>!file.hidden);
            if(filtering&&!folder.hidden)folder.open=true;
            else if(!filtering&&beforeFilter!==null)folder.open=beforeFilter.get(folder)??false;
          }
          if(!filtering)beforeFilter=null;"""
assert js.count(old)==1
js=js.replace(old,new)
files['mms/assets/portfolio.js']=js.encode()
with zipfile.ZipFile(ov,'w',zipfile.ZIP_DEFLATED) as z:
    for name,raw in files.items():z.writestr(name,raw)
p=integration/'browser.py';s=p.read_text()
old="        page.locator('#source-review-only').check()"
assert s.count(old)==1
s=s.replace(old,"        initial_tree=page.locator('#web-code-files .project-node,#web-code-files .folder-node').evaluate_all('(nodes)=>nodes.map(n=>n.open)')\n"+old)
old="        page.locator('#source-review-only').uncheck()"
assert s.count(old)==1
s=s.replace(old,old+"\n        assert page.locator('#web-code-files .project-node,#web-code-files .folder-node').evaluate_all('(nodes)=>nodes.map(n=>n.open)')==initial_tree")
old="        mark('actual decoded map and chart purple selection; independent orange weak location')"
assert s.count(old)==1
s=s.replace(old,old+'''
        # Read actual base chart PNG, not CSS or a synthetic chart image.
        grid_rows=frame.locator('body').evaluate("""async ()=>{for(const img of document.images){if(img.naturalWidth!==920||img.naturalHeight!==230||!img.src.startsWith('data:image/png'))continue;await img.decode();const c=document.createElement('canvas');c.width=920;c.height=230;const ctx=c.getContext('2d');ctx.drawImage(img,0,0);const p=ctx.getImageData(0,0,920,230).data;const rows=[];for(let y=0;y<230;y++){let count=0;for(let x=35;x<905;x++){const n=(y*920+x)*4;if(p[n]===213&&p[n+1]===215&&p[n+2]===201&&p[n+3]===255)count++;}if(count>500)rows.push(y);}if(rows.length)return rows;}return [];}""")
        assert grid_rows==[25,70,115,160,205],grid_rows
        mark('actual chart grid coincides with CD ticks 36,34,32,30,28')
''')
p.write_text(s);compile(s,str(p),'exec')

# Exact modified input snapshots.
for folder,dest in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(folder).as_posix())
print('PATCH122_COMPLETE',flush=True)
