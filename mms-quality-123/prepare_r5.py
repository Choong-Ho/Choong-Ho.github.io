from pathlib import Path
import sys,zipfile,json,xml.etree.ElementTree as ET,re
base,root,site,overlay=map(Path,sys.argv[1:5]); root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[];added=[]
def edit(rel,replacements):
    f=root/rel;s=f.read_text()
    for a,b in replacements:
        assert s.count(a)==1,(rel,a,s.count(a));s=s.replace(a,b,1)
    f.write_text(s);changed.append(rel)
    if f.suffix in ('.xaml','.csproj'):ET.fromstring(s)
def project(rel,replacements):edit('projects/'+rel,replacements)
# Require a finite positive denominator in both the rendering boundary and the editor.
project('Demo.Web.Core/RasterColor.cs', [('        public static int FromRgb', '''        public static bool IsValidRange(double minimum, double maximum) =>
            double.IsFinite(minimum) && double.IsFinite(maximum) && minimum < maximum && double.IsFinite(maximum - minimum);

        public static int FromRgb''')])
old='if (double.IsNaN(minimum) || double.IsInfinity(minimum) || double.IsNaN(maximum) || double.IsInfinity(maximum) || minimum >= maximum)'
project('Demo.Web.Core/CduField.cs',[(old,'if (!RasterColor.IsValidRange(minimum, maximum))')])
project('Demo.Web.Visualization/OptionViewModel.cs',[('using IndependentDemo.Foundation;','using IndependentDemo.Foundation;\nusing IndependentDemo.Core;'),(old,'if (!RasterColor.IsValidRange(minimum, maximum))')])
helper='''using System;
using System.Globalization;
using IndependentDemo.Core;

namespace MmsWebLab
{
    // Both editors validate once per text change. Keep parsed values separate from applied settings.
    internal readonly struct ColorRangeInput
    {
        public double Minimum { get; }
        public double Maximum { get; }
        public string Error { get; }
        public bool IsValid => Error == null;

        private ColorRangeInput(double minimum, double maximum, string error)
        {
            Minimum = minimum;
            Maximum = maximum;
            Error = error;
        }

        public static ColorRangeInput Parse(string minimumText, string maximumText)
        {
            if (!double.TryParse(minimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var minimum) ||
                !double.TryParse(maximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var maximum) ||
                !double.IsFinite(minimum) || !double.IsFinite(maximum))
                return new ColorRangeInput(0, 0, "유한한 숫자를 입력하세요.");

            if (minimum >= maximum)
                return new ColorRangeInput(minimum, maximum, "최소값은 최대값보다 작아야 합니다.");

            return new ColorRangeInput(minimum, maximum, RasterColor.IsValidRange(minimum, maximum)
                ? null : "색상 범위의 폭이 너무 큽니다.");
        }
    }
}
'''
(p/'MmsWebLab/ColorRangeInput.cs').write_text(helper);added.append('projects/MmsWebLab/ColorRangeInput.cs')
project('MmsWebLab/MmsWebLab.csproj',[('    <Compile Include="BrowserViewport.cs" />','    <Compile Include="ColorRangeInput.cs" />\n    <Compile Include="BrowserViewport.cs" />')])
project('MmsWebLab/MapOptionsDialogViewModel.cs',[
    ('''        private string _rangeError;
        public string RangeError => _rangeError;

        public double Minimum => double.Parse(MinimumText, CultureInfo.InvariantCulture);

        public double Maximum => double.Parse(MaximumText, CultureInfo.InvariantCulture);''','''        private ColorRangeInput _editedRange;
        public string RangeError => _editedRange.Error;

        public double Minimum => _editedRange.Minimum;

        public double Maximum => _editedRange.Maximum;'''),
    ('            _rangeError = GetRangeError();\n        }\n        #endregion','            _editedRange = ColorRangeInput.Parse(MinimumText, MaximumText);\n        }\n        #endregion'),
    ('''            ConfirmedOptions = (Mode, Digits, Resolution, Minimum, Maximum);''','''            if (!_editedRange.IsValid) return;
            ConfirmedOptions = (Mode, Digits, Resolution, Minimum, Maximum);'''),
    ('''            string previous = _rangeError;
            _rangeError = GetRangeError();
            if (previous == _rangeError)''','''            string previous = RangeError;
            _editedRange = ColorRangeInput.Parse(MinimumText, MaximumText);
            if (previous == RangeError)'''),
    ('''        private string GetRangeError()
        {
            if (!double.TryParse(MinimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var min) ||
                !double.TryParse(MaximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out var max) ||
                !double.IsFinite(min) || !double.IsFinite(max)) return "유한한 숫자를 입력하세요.";
            return min < max ? null : "최소값은 최대값보다 작아야 합니다.";
        }
''','')])
project('MmsWebLab/LotVariablePreviewModel.cs',[
    ('using System.Globalization;\n',''),('using System.Linq;','using System.Linq;\nusing System.Runtime.CompilerServices;'),
    ('        private double _minimum = 27, _maximum = 35;','        private double _minimum = 27, _maximum = 35;\n        private ColorRangeInput _editedRange = ColorRangeInput.Parse("27", "35");'),
    ('set => SetPropertyChanged(ref _minimumText, value);','set => SetRangeText(ref _minimumText, value);'),
    ('set => SetPropertyChanged(ref _maximumText, value);','set => SetRangeText(ref _maximumText, value);'),
    ('''        private string _rangeError;
        public string RangeError
        {
            get => _rangeError;
            private set => SetPropertyChanged(ref _rangeError, value);
        }''','''        public string RangeError => _editedRange.Error;
        public bool CanApplyRange => _editedRange.IsValid &&
            (_editedRange.Minimum != _minimum || _editedRange.Maximum != _maximum);'''),
    ('CreateCommand(ApplyRange);','CreateCommand(ApplyRange, ObserveAvailability(nameof(CanApplyRange), () => CanApplyRange));'),
    ('''        private void ApplyRange()
        {
            if (!double.TryParse(MinimumText, NumberStyles.Float, CultureInfo.InvariantCulture, out double min) ||
                !double.TryParse(MaximumText, NumberStyles.Float, CultureInfo.InvariantCulture, out double max) ||
                !double.IsFinite(min) || !double.IsFinite(max) || min >= max)
            {
                RangeError = "최소값은 최대값보다 작아야 합니다.";
                return;
            }

            if (_minimum == min && _maximum == max)
            {
                RangeError = null;
                return;
            }

            _minimum = min;
            _maximum = max;
            // The edited text and committed values are separate. Existing render/update path remains authoritative.
            RangeError = null;
            OnPropertyChanged(nameof(AppliedMinimum));
            OnPropertyChanged(nameof(AppliedMaximum));
            foreach (var map in _cache.VisibleMaps.ToArray())
            {
                map.Colorize(min, max);
            }

            QueueStatusUpdate();
        }''','''        private void SetRangeText(ref string field, string value, [CallerMemberName] string propertyName = null)
        {
            if (field == value) return;
            bool wasApplicable = CanApplyRange;
            string previousError = RangeError;
            field = value;
            _editedRange = ColorRangeInput.Parse(MinimumText, MaximumText);
            ResourceCleanup.RunAll(
                () => OnPropertyChanged(propertyName),
                () => { if (previousError != RangeError) OnPropertyChanged(nameof(RangeError)); },
                () => { if (wasApplicable != CanApplyRange) OnPropertyChanged(nameof(CanApplyRange)); });
        }

        private void ApplyRange()
        {
            if (!CanApplyRange) return;
            // Commit the already validated numeric values; do not rebuild for equivalent text edits.
            _minimum = _editedRange.Minimum;
            _maximum = _editedRange.Maximum;
            ResourceCleanup.RunAll(
                () => OnPropertyChanged(nameof(AppliedMinimum)),
                () => OnPropertyChanged(nameof(AppliedMaximum)),
                () => OnPropertyChanged(nameof(CanApplyRange)),
                () =>
                {
                    foreach (var map in _cache.VisibleMaps.ToArray())
                        map.Colorize(_minimum, _maximum);
                },
                QueueStatusUpdate);
        }''')])
# Group labels with their field; the WrapPanel can only wrap at field-group boundaries.
project('MmsWebLab/LabTheme.xaml',[('    <Style x:Key="LabColorScale"','''    <Style x:Key="LabFieldGroup" TargetType="StackPanel">
        <Setter Property="Orientation" Value="Horizontal" />
        <Setter Property="Margin" Value="0,2,8,2" />
        <Setter Property="VerticalAlignment" Value="Center" />
    </Style>
    <Style x:Key="LabFieldLabel" TargetType="TextBlock">
        <Setter Property="VerticalAlignment" Value="Center" />
        <Setter Property="Margin" Value="0,0,6,0" />
    </Style>
    <Style x:Key="LabColorScale"''')])
def group_fields(rel,labels):
    f=p/rel;s=f.read_text()
    for label in labels:
        # Only complete direct label + input pair, preserve all bindings and accessibility metadata.
        pattern=r'(?m)^(?P<indent> +)<TextBlock Text="'+re.escape(label)+r'"[^\n]*/>\n(?P<input>(?P=indent)<(?:ComboBox|TextBox)\b[\s\S]*?\s*/>)'
        def substitute(m):
            i=m['indent'];control=m['input'];control=re.sub(r'\s+Margin="6,0"(?=\s*/>)','',control)
            return i+'<StackPanel Style="{StaticResource LabFieldGroup}">\n'+i+'    <TextBlock Text="'+label+'" Style="{StaticResource LabFieldLabel}" />\n'+'\n'.join('    '+l for l in control.splitlines())+'\n'+i+'</StackPanel>'
        s,n=re.subn(pattern,substitute,s);assert n==1,(rel,label,n)
    f.write_text(s);changed.append('projects/'+rel);ET.fromstring(s)
group_fields('MmsWebLab/ReportView.xaml',['Lot','Die','맵 모드','보간 해상도','표시 소수점','크기','지연(ms)'])
group_fields('MmsWebLab/PreviewWorkspaceView.xaml',['팔레트','최소','최대'])
group_fields('MmsWebLab/ChartPanelView.xaml',['Chart type'])
project('MmsWebLab/PreviewWorkspaceView.xaml',[('Content="색상 적용"','Content="색상 적용" a11y:BrowserAccessibility.Name="CDU 색상 적용"'),('''            <TextBlock
                Text="{Binding RangeError, Mode=OneWay}" TextWrapping="Wrap"
                Foreground="{StaticResource LabError}"
                Margin="4" />
        </WrapPanel>''','''        </WrapPanel>
        <TextBlock Text="{Binding RangeError, Mode=OneWay}" Style="{StaticResource LabHint}"
                   Foreground="{StaticResource LabError}" Margin="0,0,0,4" />''')])
project('MmsWebLab/MainPage.xaml',[('''데이터 개수를 선택하고 Report 추가를 누릅니다. 탭을 전환하면 이전 분석 상태가 유지됩니다.''','''데이터 개수를 선택하고 Report 추가 후 탭을 선택합니다. 탭을 전환하면 분석 상태가 유지됩니다. 재사용은 같은 Report를 다시 요청하는 동작이며 객체 관계 및 수명 보기에서 재사용 계수를 확인할 수 있습니다.''')])
# Independent core tests use same actual RasterColor validation and real rendering input.
edit('verification/CoreTests/Closure120Tests.cs',[('''        var a = new int[48*48];''','''        Check(RasterColor.IsValidRange(27, 35), "COLOR_RANGE_VALID");
        foreach (var range in new[] { (double.NaN, 35d), (27d, double.PositiveInfinity), (35d, 27d),
                                      (27d, 27d), (-double.MaxValue, double.MaxValue) })
        {
            Check(!RasterColor.IsValidRange(range.Item1, range.Item2), "COLOR_RANGE_INVALID");
            try
            {
                preview.ColorizeTo(new int[48*48], range.Item1, range.Item2);
                throw new InvalidOperationException("INVALID_COLOR_RANGE_ACCEPTED");
            }
            catch (ArgumentOutOfRangeException) { }
        }
        Console.WriteLine("CORE123_R5_COLOR_RANGE_PASS");
        var a = new int[48*48];''')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
def review(file,title,desc,anchors):
    key='review-'+file;reviews[file]={'title':title,'description':desc,'inspect':key}
    a[key]={'title':title,'type':'코드 리뷰','desc':desc,'source':'web','refs':[{'file':f,'line':1,'anchor':x} for f,x in anchors]}
review('MmsWebLab/LotVariablePreviewModel.cs','입력 검증과 실제 적용 조건','CDU 편집값은 변경 시 한 번만 파싱한다. 오류 또는 적용값과 동일한 범위에서는 ReactiveCommand의 CanExecute가 false이며 색상 계산을 하지 않는다. 실제 변경만 보이는 맵에 전달하고 비가시 캐시는 기존 지연 적용을 유지한다.', [('MmsWebLab/LotVariablePreviewModel.cs','public bool CanApplyRange'),('MmsWebLab/LotVariablePreviewModel.cs','private void ApplyRange()'),('MmsWebLab/ColorRangeInput.cs','public static ColorRangeInput Parse(')])
review('MmsWebLab/MapOptionsDialogViewModel.cs','편집값 검증과 실행 조건','CDU와 같은 ColorRangeInput 검증을 사용하여 편집값 변경 시 한 번만 파싱한다. 유한한 범위 폭까지 검증하고 확인 시 값 튜플로 확정 결과를 보존한다. View 분리 중 TwoWay 선택값이 초기화되어도 확정 설정은 유지한다.', [('MmsWebLab/MapOptionsDialogViewModel.cs','private void SetRangeText('),('MmsWebLab/MapOptionsDialogViewModel.cs','ConfirmedOptions = (Mode,'),('Demo.Web.Core/RasterColor.cs','public static bool IsValidRange(')])
review('MmsWebLab/ReportView.xaml','분석 도구와 결과 화면의 구성','MeasureReportView의 결과 컨트롤과 공통 스타일의 역할을 참고한다. 필터와 표시 옵션의 라벨·입력 컨트롤은 공통 필드 그룹으로 구성하여 좁은 화면에서도 같은 줄에 유지한다. 맵·차트·상세·썸네일은 동일한 데이터와 선택 계약을 유지한다.', [('MmsWebLab/ReportView.xaml','Text="계측 데이터 · 필터와 선택"'),('MmsWebLab/ReportView.xaml','<StackPanel Style="{StaticResource LabFieldGroup}">'),('MmsWebLab/LabTheme.xaml','x:Key="LabFieldGroup"')])
for v in a.values():
    if v.get('source')=='web':
        for ref in v['refs']:
            lines=(p/ref['file']).read_text().splitlines();hits=[i+1 for i,l in enumerate(lines) if ref['anchor'] in l];assert hits,ref
            ref['line']=min(hits,key=lambda i:abs(i-ref['line']))
with zipfile.ZipFile(base) as old,zipfile.ZipFile(root.parent/'mms110.zip','w',zipfile.ZIP_DEFLATED) as out:
    for n in old.namelist():
        if not n.endswith('/'):out.writestr(n,(root/n).read_bytes())
    for n in added:out.write(root/n,n)
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n in ['mms/index.html','mms/assets/portfolio.css','mms/assets/portfolio.js','mms/assets/assembly-projects.json']:z.write(site/n,n)
    z.writestr('mms/assets/architecture.json',json.dumps(a,ensure_ascii=False,indent=2));z.writestr('mms/assets/code-reviews.json',json.dumps(reviews,ensure_ascii=False,indent=2))
print('R5_PRODUCT_FILES',sorted(set(changed)), 'ADDED',added,flush=True)
