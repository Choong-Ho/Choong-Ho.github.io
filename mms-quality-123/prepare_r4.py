from pathlib import Path
import sys,zipfile,json,re,hashlib,xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[];added=[]
def edit(rel,replacements):
    f=p/rel;s=f.read_text()
    for a,b in replacements:
        assert s.count(a)==1,(rel,a,s.count(a));s=s.replace(a,b,1)
    f.write_text(s);changed.append(rel)
    if f.suffix in ('.xaml','.csproj'):ET.fromstring(s)
# Same color transfer functions for the numerical map and its legend. No new raster on legend changes.
edit('Demo.Web.Core/RasterColor.cs',[
    ('namespace IndependentDemo.Core','using System;\nusing System.Runtime.CompilerServices;\n\nnamespace IndependentDemo.Core'),
    ('        public static int Rgba(uint red, uint green, uint blue, uint alpha = 255)', '''        // t is normalized by the caller. The legend uses the same transfer functions as the raster.
        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        public static int Heat(double t) => Rgba((uint)(50 + 200 * t),
            (uint)(180 + 40 * Math.Sin(t * Math.PI) - 90 * t), (uint)(125 * (1 - t)));

        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        public static int Cdu(double t, bool blue) => Rgba(
            blue ? (byte)(20 + 190 * t) : (byte)(35 + 210 * t),
            blue ? (byte)(30 + 185 * t) : (byte)(150 + 45 * Math.Sin(t * Math.PI)),
            blue ? (byte)(110 + 145 * t) : (byte)(220 - 165 * t));

        public static int Rgba(uint red, uint green, uint blue, uint alpha = 255)''')])
edit('Demo.Web.Core/CduField.cs', [('''                uint b = blue ? (byte)(110 + 145 * t) : (byte)(220 - 165 * t);
                uint g = blue ? (byte)(30 + 185 * t) : (byte)(150 + 45 * Math.Sin(t * Math.PI));
                uint r = blue ? (byte)(20 + 190 * t) : (byte)(35 + 210 * t);
                pixels[i] = RasterColor.Rgba(r, g, b);''','''                pixels[i] = RasterColor.Cdu(t, blue);''')])
edit('Demo.Web.Visualization/WaferMapViewModel.cs', [('''            uint r = (uint)(50 + 200 * t);
            uint g = (uint)(180 + 40 * Math.Sin(t * Math.PI) - 90 * t);
            uint b = (uint)(125 * (1 - t));
            return RasterColor.Rgba(r, g, b);''','''            return RasterColor.Heat(t);''')])
# One resource converter, immutable-by-contract shared brushes. 17 stops approximate the continuous transfer function.
f=p/'Demo.Web.Visualization/ColorScaleBrushConverter.cs'
assert not f.exists()
f.write_text('''using System;
using System.Collections.Generic;
using System.Globalization;
using System.Windows;
using System.Windows.Data;
using System.Windows.Media;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // 범례는 실제 래스터의 색상 변환을 샘플링한다. View 자원만 캐시하며 모델이나 픽셀 버퍼는 소유하지 않는다.
    public sealed class ColorScaleBrushConverter : IValueConverter
    {
        #region Fields
        private readonly Dictionary<string, Brush> _brushes = new Dictionary<string, Brush>();
        #endregion

        #region Methods
        public object Convert(object value, Type targetType, object parameter, CultureInfo culture)
        {
            string palette = value as string;
            if (palette == "CDU") palette = "Thermal";
            if (palette != "Heat" && palette != "Thermal" && palette != "Blue") return null;
            if (_brushes.TryGetValue(palette, out var existing)) return existing;

            var brush = new LinearGradientBrush
            {
                StartPoint = new Point(0, 0.5),
                EndPoint = new Point(1, 0.5)
            };
            for (int i = 0; i <= 16; i++)
            {
                double t = i / 16.0;
                int color = palette == "Heat" ? RasterColor.Heat(t) : RasterColor.Cdu(t, palette == "Blue");
                brush.GradientStops.Add(new GradientStop
                {
                    Offset = t,
                    Color = Color.FromArgb(255, (byte)(color & 255), (byte)((color >> 8) & 255), (byte)((color >> 16) & 255))
                });
            }
            _brushes.Add(palette, brush);
            return brush;
        }

        public object ConvertBack(object value, Type targetType, object parameter, CultureInfo culture) =>
            throw new NotSupportedException();
        #endregion
    }
}
''');added.append('Demo.Web.Visualization/ColorScaleBrushConverter.cs')
edit('Demo.Web.Visualization/Demo.Web.Visualization.csproj',[('    <Compile Include="MapLabelLayout.cs" />','    <Compile Include="ColorScaleBrushConverter.cs" />\n    <Compile Include="MapLabelLayout.cs" />')])
edit('MmsWebLab/LabTheme.xaml',[('xmlns:imaging="clr-namespace:MmsWebLab;assembly=Demo.Web.Imaging">','xmlns:imaging="clr-namespace:MmsWebLab;assembly=Demo.Web.Imaging"\n                    xmlns:viz="clr-namespace:MmsWebLab;assembly=Demo.Web.Visualization">'),('    <SolidColorBrush x:Key="LabInk"','    <viz:ColorScaleBrushConverter x:Key="ColorScaleBrush" />\n    <SolidColorBrush x:Key="LabInk"'),('    <Style x:Key="LabSectionHeader"','''    <Style x:Key="LabColorScale" TargetType="Border">
        <Setter Property="Width" Value="124" />
        <Setter Property="Height" Value="10" />
        <Setter Property="BorderBrush" Value="{StaticResource LabBorder}" />
        <Setter Property="BorderThickness" Value="1" />
        <Setter Property="VerticalAlignment" Value="Center" />
        <Setter Property="Margin" Value="6,0" />
    </Style>
    <Style x:Key="LabSectionHeader"''')])
# Consolidate map range editing; remove hidden two-preset state and display real applied values.
edit('MmsWebLab/ReportMapCoordinator.cs',[('        private bool _wide;\n',''),('''        public void ChangeRange()
        {
            if (_lifecycle.IsClosed)
            {
                return;
            }

            _wide = !_wide;
            ApplyPresentation(map => map.Colorize(_wide ? 25 : 27, _wide ? 37 : 34));
        }

''','')])
edit('MmsWebLab/ReportSession.cs',[
    ('        public int MapResolution','        public Visibility ColorRangeVisibility => MapMode == "Heat" || MapMode == "CDU"\n            ? Visibility.Visible : Visibility.Collapsed;\n\n        public int MapResolution'),
    ('                    () => OnPropertyChanged(nameof(MapMode)));','                    () => OnPropertyChanged(nameof(MapMode)),\n                    () => OnPropertyChanged(nameof(ColorRangeVisibility)));'),
    ('        private ICommand _rangeCommand;\n        public ICommand RangeCommand => _rangeCommand ??= CreateCommand(_maps.ChangeRange);\n\n',''),
    ('                    () => OnPropertyChanged(nameof(MapMode)),\n                    () => OnPropertyChanged(nameof(MapDigits)),','                    () => OnPropertyChanged(nameof(MapMode)),\n                    () => OnPropertyChanged(nameof(ColorRangeVisibility)),\n                    () => OnPropertyChanged(nameof(MapDigits)),'),
    ('                    () => OnPropertyChanged(nameof(MapResolution)));\n            });','                    () => OnPropertyChanged(nameof(MapResolution)));\n            }, height: 400);')])
edit('MmsWebLab/ReportView.xaml',[
    ('Content="맵·차트 선택에 따라 목록 구성"','Content="맵·차트 선택으로 썸네일 좁히기"'),
    ('                <Button Content="색상 범위 변경" Command="{Binding RangeCommand, Mode=OneWay}"/>\n',''),
    ('Content="공통 Dialog로 표시 옵션 변경"','Content="맵 표시 설정" a11y:BrowserAccessibility.Name="맵 표시 설정"'),
    ('            <TextBlock Text="맵에서 위치를 클릭하거나 드래그해 선택합니다. 이동 및 영역 확대 모드는 각 맵에서 변경할 수 있습니다."','''            <WrapPanel Orientation="Horizontal" Margin="2,0,0,6" Visibility="{Binding ColorRangeVisibility, Mode=OneWay}">
                <TextBlock Text="CD 색상 범위" Style="{StaticResource LabMetricLabel}" Margin="0,0,8,0"/>
                <TextBlock Text="{Binding Map.Options.Minimum, Mode=OneWay}" VerticalAlignment="Center" a11y:BrowserAccessibility.Name="맵 적용 최소"/>
                <Border Style="{StaticResource LabColorScale}" Background="{Binding MapMode, Mode=OneWay, Converter={StaticResource ColorScaleBrush}}"/>
                <TextBlock Text="{Binding Map.Options.Maximum, Mode=OneWay}" VerticalAlignment="Center" a11y:BrowserAccessibility.Name="맵 적용 최대"/>
            </WrapPanel>
            <TextBlock Text="클릭·드래그로 선택, Ctrl로 추가/해제, Wafer 더블클릭으로 Die 이동. Image 모드에서 Wafer Ctrl+클릭은 원본 보기입니다."'''),
    ('            <WrapPanel Orientation="Horizontal" Margin="0,0,0,2">','''            <TextBlock Text="휠로 확대·축소, Shift+드래그로 이동. 각 맵의 영역 확대 모드에서 범위를 드래그할 수 있습니다."
                       Style="{StaticResource LabHint}" Margin="2,0,0,4"/>
            <WrapPanel Orientation="Horizontal" Margin="0,0,0,2">'''),
    ('<TextBlock Text="Job별 썸네일 · 수직 Standard / 수평 Recycling"','<TextBlock Text="Job별 썸네일"'),
    ('Content="재조회"','Content="썸네일 새로고침"'),
    ('Text="이미지를 클릭해 선택하고 더블클릭하거나 원본 버튼으로 확대합니다. Ctrl·Shift 선택과 좌우 스크롤을 지원합니다."','Text="이미지 클릭으로 선택, Ctrl·Shift로 추가/범위 선택, 더블클릭 또는 원본 버튼으로 확대합니다. 맵·차트 선택이 없으면 현재 필터의 썸네일을 표시합니다. 새로고침은 썸네일 캐시를 비우고 다시 요청합니다."')])
# Remove duplicated visibility on the children: the parent owns the Lot visibility.
f=p/'MmsWebLab/ReportView.xaml';s=f.read_text();s,n=re.subn(r'                                    Visibility="\{Binding Lot[AB]Visibility, Mode=OneWay\}"\n','',s);assert n==4,n
# Correct existing indentation in the header section; do not rewrite the entire XAML or reorder resources.
a=s.index('            <StackPanel>\n            <TextBlock Text="계측 데이터');b=s.index('            </StackPanel>\n            </Border>',a)
block=s[a:b].splitlines(True);s=s[:a]+''.join(('    '+l if i==0 else '        '+l if l.strip() else l) for i,l in enumerate(block))+s[b:];s=s.replace('            </StackPanel>\n            </Border>','                </StackPanel>\n            </Border>',1)
f.write_text(s);ET.fromstring(s)
# Applied values, not the unsaved edit buffer, are shown on the preview scale.
edit('MmsWebLab/LotVariablePreviewModel.cs',[
    ('        private string _rangeError;','        public double AppliedMinimum => _minimum;\n\n        public double AppliedMaximum => _maximum;\n\n        private string _rangeError;'),
    ('            _minimum = min;\n            _maximum = max;\n            RangeError = null;','''            if (_minimum == min && _maximum == max)
            {
                RangeError = null;
                return;
            }

            _minimum = min;
            _maximum = max;
            // The edited text and committed values are separate. Existing render/update path remains authoritative.
            RangeError = null;
            OnPropertyChanged(nameof(AppliedMinimum));
            OnPropertyChanged(nameof(AppliedMaximum));''')])
edit('MmsWebLab/PreviewWorkspaceView.xaml',[
    ('        <Border Style="{StaticResource LabSectionHeader}" Margin="0,0,0,4">\n            <TextBlock Text="CDU 미리보기"','''        <WrapPanel Orientation="Horizontal" Margin="0,0,0,8">
            <TextBlock Text="적용된 CD 색상 범위" Style="{StaticResource LabMetricLabel}" Margin="0,0,8,0"/>
            <TextBlock Text="{Binding AppliedMinimum, Mode=OneWay}" VerticalAlignment="Center" a11y:BrowserAccessibility.Name="CDU 적용 최소"/>
            <Border Style="{StaticResource LabColorScale}" Background="{Binding Palette, Mode=OneWay, Converter={StaticResource ColorScaleBrush}}"/>
            <TextBlock Text="{Binding AppliedMaximum, Mode=OneWay}" VerticalAlignment="Center" a11y:BrowserAccessibility.Name="CDU 적용 최대"/>
        </WrapPanel>
        <Border Style="{StaticResource LabSectionHeader}" Margin="0,0,0,4">
            <TextBlock Text="CDU 미리보기"''')])
# Preserve map coordinate calculations; camera endpoints and no-op detection stay inside the View.
edit('Demo.Web.Core/MapCamera.cs',[('        #region Methods','        public const double MinimumScale = 1;\n        public const double MaximumScale = 8;\n\n        #region Methods'),('Math.Max(1, Math.Min(8, scale * multiplier))','Math.Max(MinimumScale, Math.Min(MaximumScale, scale * multiplier))')])
edit('Demo.Web.Visualization/MapView.xaml',[
    ('    x:Class="MmsWebLab.MapView"','    xmlns:i="clr-namespace:System.Windows.Interactivity;assembly=OpenSilver.Interactivity"\n    xmlns:ei="clr-namespace:Microsoft.Expression.Interactivity.Core;assembly=OpenSilver.Expression.Interactions"\n    x:Class="MmsWebLab.MapView"'),
    ('''        <WrapPanel Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,0,0,3">
            <Button Content="−" a11y:BrowserAccessibility.Name="맵 축소" Click="ZoomOutClick" />
            <Button
                Content="+" a11y:BrowserAccessibility.Name="맵 확대"
                Margin="4,0" Click="ZoomInClick" />
            <Button Content="맵 초기화" Click="ResetClick" />
            <ComboBox x:Name="ModeSelector" Width="112" Margin="4,0" SelectedIndex="0"
                      a11y:BrowserAccessibility.Name="맵 조작 모드">
                <ComboBoxItem Content="선택"/>
                <ComboBoxItem Content="이동"/>
                <ComboBoxItem Content="영역 확대"/>
            </ComboBox>
        </WrapPanel>
        <TextBlock x:Name="ZoomPercent" Text="100%" Style="{StaticResource LabMetricLabel}" HorizontalAlignment="Right" Margin="0,0,4,0"/>''','''        <StackPanel HorizontalAlignment="Center" Margin="0,0,0,4">
            <StackPanel Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,0,0,4">
                <ComboBox x:Name="ModeSelector" Width="112" SelectedIndex="0" a11y:BrowserAccessibility.Name="맵 조작 모드">
                    <ComboBoxItem Content="선택"/>
                    <ComboBoxItem Content="이동"/>
                    <ComboBoxItem Content="영역 확대"/>
                </ComboBox>
                <TextBlock x:Name="ZoomPercent" Text="100%" Style="{StaticResource LabMetricLabel}" MinWidth="48" TextAlignment="Right" Margin="8,0,0,0"/>
            </StackPanel>
            <StackPanel Orientation="Horizontal" HorizontalAlignment="Center">
                <Button x:Name="ZoomOutButton" Content="−" Width="30" a11y:BrowserAccessibility.Name="맵 축소" IsEnabled="False">
                    <i:Interaction.Triggers>
                        <i:EventTrigger EventName="Click">
                            <ei:CallMethodAction TargetObject="{Binding ElementName=MapRoot, Mode=OneWay}" MethodName="ZoomOut"/>
                        </i:EventTrigger>
                    </i:Interaction.Triggers>
                </Button>
                <Button x:Name="ZoomInButton" Content="+" Width="30" Margin="4,0" a11y:BrowserAccessibility.Name="맵 확대" IsEnabled="False">
                    <i:Interaction.Triggers>
                        <i:EventTrigger EventName="Click">
                            <ei:CallMethodAction TargetObject="{Binding ElementName=MapRoot, Mode=OneWay}" MethodName="ZoomIn"/>
                        </i:EventTrigger>
                    </i:Interaction.Triggers>
                </Button>
                <Button x:Name="ResetButton" Content="맵 초기화" a11y:BrowserAccessibility.Name="맵 초기화" IsEnabled="False">
                    <i:Interaction.Triggers>
                        <i:EventTrigger EventName="Click">
                            <ei:CallMethodAction TargetObject="{Binding ElementName=MapRoot, Mode=OneWay}" MethodName="Reset"/>
                        </i:EventTrigger>
                    </i:Interaction.Triggers>
                </Button>
            </StackPanel>
        </StackPanel>''')])
edit('Demo.Web.Visualization/MapView.xaml.cs',[
    ('using System.ComponentModel;','using System.ComponentModel;\nusing System.Diagnostics.CodeAnalysis;'),
    ('        public MapView()','''        [DynamicDependency(nameof(ZoomIn), typeof(MapView))]
        [DynamicDependency(nameof(ZoomOut), typeof(MapView))]
        [DynamicDependency(nameof(Reset), typeof(MapView))]
        public MapView()'''),
    ('                Attach();\n                if (_attached == null)','                Attach();\n                UpdateCameraState();\n                if (_attached == null)'),
    ('            Refresh(null, null);','            Refresh(null, null);\n            if (_loaded) UpdateCameraState();'),
    ('                Translation.X += point.X - _last.X;\n                Translation.Y += point.Y - _last.Y;\n                ClampPan();\n                QueueLabels();','                MoveCamera(point.X - _last.X, point.Y - _last.Y);'),
    ('                Translation.X += end.X - _last.X;\n                Translation.Y += end.Y - _last.Y;\n                ClampPan();\n                QueueLabels();','                MoveCamera(end.X - _last.X, end.Y - _last.Y);'),
    ('        private void ZoomInClick(object sender, RoutedEventArgs e) => ZoomIn();\n\n        private void ZoomOutClick(object sender, RoutedEventArgs e) => ZoomOut();\n\n        private void ResetClick(object sender, RoutedEventArgs e) => Reset();\n\n',''),
    ('        public void Reset()\n        {\n            CancelInput();\n            Scale.ScaleX = Scale.ScaleY = 1;\n            Translation.X = Translation.Y = 0;\n            UpdateZoomText();\n            RenderLabels();\n        }','''        public void Reset()
        {
            CancelInput();
            SetCamera(MapCamera.MinimumScale, 0, 0);
        }

        // 확대하지 않은 맵을 이동하거나 한계에서 반복 확대해도 라벨을 다시 만들지 않는다.
        private void MoveCamera(double dx, double dy)
        {
            double x = MapCamera.ClampOffset(_size, Scale.ScaleX, Translation.X + dx);
            double y = MapCamera.ClampOffset(_size, Scale.ScaleY, Translation.Y + dy);
            if (x == Translation.X && y == Translation.Y) return;
            Translation.X = x;
            Translation.Y = y;
            QueueLabels();
        }'''),
    ('''            Translation.X = camera.X;
            Translation.Y = camera.Y;
            Scale.ScaleX = Scale.ScaleY = camera.Scale;
            UpdateZoomText();
            RenderLabels();
        }

        private void UpdateZoomText() => ZoomPercent.Text = $"{Scale.ScaleX * 100:0}%";''','''            SetCamera(camera.Scale, camera.X, camera.Y);
        }

        private void SetCamera(double scale, double x, double y)
        {
            if (Scale.ScaleX == scale && Translation.X == x && Translation.Y == y) return;
            Translation.X = x;
            Translation.Y = y;
            if (Scale.ScaleX != scale) Scale.ScaleX = Scale.ScaleY = scale;
            UpdateCameraState();
            RenderLabels();
        }

        // View의 실제 변환이 유일한 카메라 상태다. ViewModel 명령/상태를 추가하지 않는다.
        private void UpdateCameraState()
        {
            if (ZoomPercent == null) return;
            double scale = Scale.ScaleX;
            ZoomPercent.Text = $"{scale * 100:0}%";
            bool attached = _loaded && _attached != null;
            ZoomInButton.IsEnabled = attached && scale < MapCamera.MaximumScale;
            ZoomOutButton.IsEnabled = attached && scale > MapCamera.MinimumScale;
            ResetButton.IsEnabled = attached && scale > MapCamera.MinimumScale;
        }''')])
# Input validation feedback tied to the same boolean used for Command availability.
edit('MmsWebLab/MapOptionsDialogViewModel.cs',[
    ('using System.ComponentModel;\n',''),('using System.Reactive.Linq;\n',''),('using System.Windows.Input;','using System.Windows.Input;\nusing System.Runtime.CompilerServices;\nusing IndependentDemo.Core;'),
    ('set => SetPropertyChanged(ref _minimumText, value);','set => SetRangeText(ref _minimumText, value);'),('set => SetPropertyChanged(ref _maximumText, value);','set => SetRangeText(ref _maximumText, value);'),
    ('        public double Minimum =>','        private string _rangeError;\n        public string RangeError => _rangeError;\n\n        public double Minimum =>'),
    ('CreateCommand(Confirm, ObserveValidRange())','CreateCommand(Confirm, ObserveAvailability(nameof(RangeError), () => RangeError == null))'),
    ('base(typeof(MapOptionsDialogView), "Map display options")','base(typeof(MapOptionsDialogView), "맵 표시 설정")'),
    ('            _resolution = resolution;\n        }','            _resolution = resolution;\n            _rangeError = GetRangeError();\n        }'),
    ('''        // 입력값 변경을 관찰하여 유효한 범위에서만 확인 명령을 활성화한다.
        private IObservable<bool> ObserveValidRange()
        {
            return Observable.FromEventPattern<PropertyChangedEventHandler, PropertyChangedEventArgs>(
                    handler => PropertyChanged += handler,
                    handler => PropertyChanged -= handler)
                .Select(_ => IsValidRange())
                .StartWith(IsValidRange())
                .DistinctUntilChanged();
        }

        private bool IsValidRange()
        {
            return double.TryParse(MinimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var min) &&
                double.TryParse(MaximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var max) &&
                double.IsFinite(min) && double.IsFinite(max) && min < max;
        }''','''        // 입력 편집 시 한 번 검증하고 오류 표시와 CanExecute가 같은 결과를 사용한다.
        private void SetRangeText(ref string field, string value, [CallerMemberName] string propertyName = null)
        {
            if (field == value) return;
            field = value;
            string previous = _rangeError;
            _rangeError = GetRangeError();
            if (previous == _rangeError)
            {
                OnPropertyChanged(propertyName);
                return;
            }
            ResourceCleanup.RunAll(() => OnPropertyChanged(propertyName), () => OnPropertyChanged(nameof(RangeError)));
        }

        private string GetRangeError()
        {
            if (!double.TryParse(MinimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var min) ||
                !double.TryParse(MaximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var max) ||
                !double.IsFinite(min) || !double.IsFinite(max)) return "유한한 숫자를 입력하세요.";
            return min < max ? null : "최소값은 최대값보다 작아야 합니다.";
        }''')])
edit('MmsWebLab/MapOptionsDialogView.xaml',[
    ('            Text="맵 표시 설정"','            Text="표시 옵션"'),('        <TextBlock Text="보간 해상도"','        <TextBlock Text="{Binding RangeError, Mode=OneWay}" Style="{StaticResource LabHint}" Foreground="{StaticResource LabError}" MinHeight="17" Margin="0,3,0,0"/>\n        <TextBlock Text="보간 해상도"'),('Content="확인" Command=','Content="확인" a11y:BrowserAccessibility.Name="맵 설정 확인" Command='),('Content="취소"\n','Content="취소" a11y:BrowserAccessibility.Name="맵 설정 취소"\n')])
# Source explorer anchors must reflect the actual build, including the new file.
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines();hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
for file,title,desc,anchor in [
    ('Demo.Web.Visualization/ColorScaleBrushConverter.cs','색상 범례와 실제 래스터의 일치','Heat와 CDU의 색상 변환을 RasterColor에서 공유한다. XAML 범례는 실제 변환의 17개 표본을 사용하고 팔레트별 Brush를 재사용한다. 범위 값 변경은 수치 레이블에만 전달되며 범례용 이미지나 모델을 생성하지 않는다.','public object Convert('),
    ('Demo.Web.Visualization/MapView.xaml.cs','카메라의 View 책임과 탐색 경계','실제 Scale/Translate가 카메라 상태의 유일한 근거다. 버튼은 XAML Interaction에서 View 메서드를 호출하고 확대 한계에서 작업을 비활성화한다. 변화 없는 이동은 라벨 재배치를 요청하지 않는다.','private void SetCamera('),
    ('MmsWebLab/MapOptionsDialogViewModel.cs','편집값 검증과 실행 조건','범위 입력이 변경될 때만 오류 상태를 계산한다. 오류 메시지와 확인 Command의 CanExecute가 같은 상태를 사용한다. 확정 이전에는 Report의 맵에 변경을 적용하지 않는다.','private void SetRangeText(')]:
    lines=(p/file).read_text().splitlines();line=next(i+1 for i,l in enumerate(lines) if anchor in l)
    key='review-'+file;reviews[file]={'title':title,'description':desc,'inspect':key};a[key]={'title':title,'type':'코드 리뷰','desc':desc,'source':'web','refs':[{'file':file,'line':line,'anchor':anchor}]}
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
    for n in added:out.write(p/n,'projects/'+n)
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2));z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R4_PRODUCT_FILES',changed,'ADDED',added,flush=True)
