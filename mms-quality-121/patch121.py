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

# Count committed ownership transitions, not inferred GC collections.
f='projects/Demo.Web.Core/TabWorkspace.cs'
props=''.join(f'\n        public long {n}\n        {{\n            get;\n            private set;\n        }}\n' for n in ['HeadersAdded','SessionsCreated','SelectionsReused','HeadersRemoved','SessionsClosed'])
edit(f,'        public bool IsChanging => _mutating || _batch || _shutdown;', '        public bool IsChanging => _mutating || _batch || _shutdown;\n'+props+'\n        public int ClosingCount => _closing.Count;')
edit(f,'                _index.Add(key, entry);','                _index.Add(key, entry);\n                HeadersAdded++;',2)
edit(f,'                // Collection observers see a committed header.', '                SessionsCreated++;\n                // Collection observers see a committed header.')
edit(f,'                    entry.AttachSession(session);\n                }\n\n                SetSelected(entry);','''                    entry.AttachSession(session);
                    SessionsCreated++;
                }
                else
                {
                    SelectionsReused++;
                }

                SetSelected(entry);''')
edit(f,'                _index.Remove(entry.Key);','                _index.Remove(entry.Key);\n                HeadersRemoved++;')
edit(f,'                    await closing;','                    await closing;\n                    SessionsClosed++;')
f='projects/Demo.Web.Controls/CachedTabControl.cs'
edit(f,'        #endregion\n        #region Constructors','''        // 성공적으로 캐시에 연결/분리한 View만 누적한다.
        public long ViewsCreated
        {
            get;
            private set;
        }

        public long ViewsReleased
        {
            get;
            private set;
        }

        public int CachedViewCount
        {
            get
            {
                int count = 0;
                foreach (var tab in _tabs.Values)
                {
                    if (tab.Content is FrameworkElement)
                    {
                        count++;
                    }
                }

                return count;
            }
        }
        #endregion
        #region Constructors''')
edit(f,'        private static void ClearContent(TabItem tab)','        private void ClearContent(TabItem tab)')
edit(f,'                () => tab.Content = null);\n        }','''                () => tab.Content = null);
            if (view != null)
            {
                ViewsReleased++;
            }
        }''')
edit(f,'                        activeTab.Content = view;','                        activeTab.Content = view;\n                        ViewsCreated++;')
edit(f,'        protected abstract FrameworkElement CreateView(ITabSession session);','''        public bool HasCachedView(string key)
        {
            return _tabs.TryGetValue(key, out var tab) && tab.Content is FrameworkElement;
        }

        protected abstract FrameworkElement CreateView(ITabSession session);''')
f='projects/MmsWebLab/ReportMessageBus.cs'
edit(f,'        #region Methods\n        public IDisposable Subscribe','''        #region Properties
        public int ActiveSubscriptionCount => _subscriptions?.Count ?? 0;
        #endregion

        #region Methods
        public IDisposable Subscribe''')
f='projects/MmsWebLab/ReportSession.cs'
edit(f,'        public string ScopeStatus => $"Report GUID {CurrentGUID} / 구독 모듈 5";','''        internal MeasureWaferMapViewModel WaferModule => _waferModule;

        internal MeasureDieMapViewModel DieModule => _dieModule;

        internal int MessageSubscriptionCount => _bus?.ActiveSubscriptionCount ?? 0;''')
f='projects/MmsWebLab/ThumbnailGroupViewModel.cs'
edit(f,'        public int VisibleCount','''        // 선택 투영에서 숨겨진 Job도 소유권 검사에는 포함한다.
        internal IReadOnlyList<ThumbnailViewModel> OwnedGroups => _ordered;

        public int VisibleCount''')
f='projects/MmsWebLab/AnalysisWorkspaceViewModel.cs'
edit(f,'                Workspace.Open(selected.Key, () => throw new InvalidOperationException("Existing key must be reused."));','''                Workspace.Open(selected.Key, () => throw new InvalidOperationException("Existing key must be reused."));
                OnPropertyChanged(nameof(ReportStatus));''')
# Presentation-only inspector, visible on demand, no polling, reflection graph or retained report snapshots.
f='projects/MmsWebLab/MainPage.xaml'
edit(f,'''                        <RowDefinition Height="Auto"/>
                        <RowDefinition Height="Auto"/>
                    </Grid.RowDefinitions>''','''                        <RowDefinition Height="Auto"/>
                        <RowDefinition Height="Auto"/>
                        <RowDefinition Height="Auto"/>
                    </Grid.RowDefinitions>''')
edit(f,'''                    <local:CachedReportTabControl
''','''                    <StackPanel Grid.Row="1" Margin="0,0,0,8">
                        <WrapPanel>
                            <Button x:Name="InspectorToggle" Content="객체 관계 및 수명 보기"
                                    Click="OnInspectorToggle" Margin="0,0,6,0" />
                            <Button x:Name="InspectorRefresh" Content="현재 계수 갱신"
                                    Click="OnInspectorRefresh" Visibility="Collapsed" Margin="0,0,6,0" />
                            <Button x:Name="InspectorIdentifiers" Content="전체 GUID 보기"
                                    Click="OnInspectorIdentifiers" Visibility="Collapsed" />
                        </WrapPanel>
                        <Border x:Name="InspectorPanel" Visibility="Collapsed"
                                Background="{StaticResource LabPanel}" BorderBrush="{StaticResource LabBorder}"
                                BorderThickness="1" Padding="10" Margin="0,6,0,0">
                            <StackPanel>
                                <TextBlock Text="실행 중인 C# 객체 · 소유 관계와 메시지 범위"
                                           Style="{StaticResource SectionTitle}" />
                                <TextBlock Text="계수는 현재 Workspace 수명의 실제 등록·캐시 연결·분리·종료 성공 횟수입니다. GUID는 기본 8자리로 표시하며 전체 값을 확인할 수 있습니다. GC 수집 횟수가 아닙니다."
                                           Foreground="{StaticResource LabMuted}" TextWrapping="Wrap" Margin="0,0,0,6" />
                                <TextBlock x:Name="InspectorMetrics" TextWrapping="Wrap" FontWeight="SemiBold"
                                           Margin="0,0,0,8" />
                                <TextBlock x:Name="InspectorObjects" TextWrapping="Wrap" FontSize="12" />
                            </StackPanel>
                        </Border>
                    </StackPanel>
                    <local:CachedReportTabControl
''')
edit(f,'''                        Grid.Row="1"
                        CloseTabCommand''','''                        Grid.Row="2"
                        CloseTabCommand''')
f='projects/MmsWebLab/MainPage.xaml.cs'
edit(f,'        private FrameworkElement _diagnosticView;','''        private FrameworkElement _diagnosticView;
        private DeferredReportSession _inspectedSession;
        private bool _inspectorRefreshQueued;
        private bool _showFullIdentifiers;''')
edit(f,'            if (_workspace != null)\n            {\n                _workspace.PropertyChanged -= OnWorkspaceChanged;','''            ObserveInspectorSession(null);
            if (_workspace != null)
            {
                _workspace.PropertyChanged -= OnWorkspaceChanged;''')
edit(f,'''            if (args.PropertyName == nameof(AnalysisWorkspaceViewModel.SelectedPageIndex))
            {
                SendPreviewState();
            }
        }''','''            if (args.PropertyName == nameof(AnalysisWorkspaceViewModel.SelectedPageIndex))
            {
                SendPreviewState();
            }

            if (args.PropertyName == nameof(AnalysisWorkspaceViewModel.ReportStatus) ||
                args.PropertyName == nameof(AnalysisWorkspaceViewModel.SelectedEntry) ||
                args.PropertyName == nameof(AnalysisWorkspaceViewModel.SelectedPageIndex))
            {
                QueueInspectorRefresh();
            }
        }

        private void OnInspectorToggle(object sender, RoutedEventArgs args)
        {
            bool show = InspectorPanel.Visibility != Visibility.Visible;
            InspectorPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            InspectorRefresh.Visibility = InspectorPanel.Visibility;
            InspectorIdentifiers.Visibility = InspectorPanel.Visibility;
            InspectorToggle.Content = show ? "객체 관계 및 수명 숨기기" : "객체 관계 및 수명 보기";
            if (show)
            {
                RefreshInspector();
            }
            else
            {
                ObserveInspectorSession(null);
                _showFullIdentifiers = false;
                InspectorIdentifiers.Content = "전체 GUID 보기";
                InspectorMetrics.Text = string.Empty;
                InspectorObjects.Text = string.Empty;
            }
        }

        private void OnInspectorRefresh(object sender, RoutedEventArgs args) => RefreshInspector();

        private void OnInspectorIdentifiers(object sender, RoutedEventArgs args)
        {
            _showFullIdentifiers = !_showFullIdentifiers;
            InspectorIdentifiers.Content = _showFullIdentifiers ? "짧은 GUID 보기" : "전체 GUID 보기";
            RefreshInspector();
        }

        private void ObserveInspectorSession(DeferredReportSession next)
        {
            if (ReferenceEquals(next, _inspectedSession))
            {
                return;
            }

            if (_inspectedSession != null)
            {
                _inspectedSession.PropertyChanged -= OnInspectorSessionChanged;
            }

            _inspectedSession = next;
            if (next != null)
            {
                next.PropertyChanged += OnInspectorSessionChanged;
            }
        }

        private void OnInspectorSessionChanged(object sender, PropertyChangedEventArgs args)
        {
            if (args.PropertyName == nameof(DeferredReportSession.Report))
            {
                QueueInspectorRefresh();
            }
        }

        private void QueueInspectorRefresh()
        {
            if (_workspace == null || InspectorPanel.Visibility != Visibility.Visible || _inspectorRefreshQueued)
            {
                return;
            }

            // Workspace 통지 이후 실제 View 캐시도 동기화된 상태에서 읽는다.
            _inspectorRefreshQueued = true;
            Dispatcher.BeginInvoke(new Action(() =>
            {
                _inspectorRefreshQueued = false;
                RefreshInspector();
            }));
        }

        private void RefreshInspector()
        {
            if (_workspace == null || InspectorPanel.Visibility != Visibility.Visible ||
                _workspace.SelectedPageIndex != 1)
            {
                ObserveInspectorSession(null);
                return;
            }

            ObserveInspectorSession(_workspace.Workspace.Selected?.Session as DeferredReportSession);
            InspectorMetrics.Text = WorkspaceInspector.DescribeMetrics(_workspace, ReportTabs);
            InspectorObjects.Text = WorkspaceInspector.DescribeObjects(_workspace, ReportTabs, _showFullIdentifiers);
        }''')
install('projects/MmsWebLab/WorkspaceInspector.cs','WorkspaceInspector.cs')
edit('projects/MmsWebLab/MmsWebLab.csproj','    <Compile Include="MainPage.xaml.cs" />','    <Compile Include="MainPage.xaml.cs" />\n    <Compile Include="WorkspaceInspector.cs" />')
# Four remaining substantive types: role regions; no change in behavior.
for name in ['MeasureWaferMapViewModel','MeasureDieMapViewModel','LotStandardDataFinderViewModel']:
 f='projects/MmsWebLab/'+name+'.cs'
 edit(f,'        public '+name+'(', '        #region Constructors\n        public '+name+'(')
 if name=='LotStandardDataFinderViewModel':
  edit(f,'        protected override IEnumerable<StandardData> GetStandardDatas','        #endregion\n\n        #region Methods\n        protected override IEnumerable<StandardData> GetStandardDatas')
  edit(f,'            return GetCheckedConditions();\n        }','            return GetCheckedConditions();\n        }\n        #endregion')
 else:
  edit(f,'        public WaferMapViewModel Map\n','        #endregion\n\n        #region Properties\n        public WaferMapViewModel Map\n')
  edit(f,'        public WaferMapViewModel MapB\n        {\n            get;\n        }','        public WaferMapViewModel MapB\n        {\n            get;\n        }\n        #endregion')
  if name=='MeasureWaferMapViewModel':
   edit(f,'        public void RequestOriginalImage','        #region Methods\n        public void RequestOriginalImage')
   edit(f,'            RequestOriginal(row.Id, row.JobID);\n        }','            RequestOriginal(row.Id, row.JobID);\n        }\n        #endregion')
f='projects/MmsWebLab/CommonDialogService.cs'
edit(f,'        private readonly OwnedChildWindow _owner = new OwnedChildWindow();','        #region Fields\n        private readonly OwnedChildWindow _owner = new OwnedChildWindow();\n        #endregion')
edit(f,'        public void Show<T>','        #region Methods\n        public void Show<T>')
edit(f,'''                try { model.Dispose(); }
                catch (Exception cleanup) { throw new AggregateException(error, cleanup); }''','''                try
                {
                    model.Dispose();
                }
                catch (Exception cleanup)
                {
                    throw new AggregateException(error, cleanup);
                }

'''.rstrip('\n')+'\n')
edit(f,'            _owner.Dispose();\n        }','            _owner.Dispose();\n        }\n        #endregion')
# R07/#009 concrete counterexample: image resource status must not clip at narrow widths.
edit('projects/MmsWebLab/ReportView.xaml',
     '<TextBlock Text="{Binding ImageStatus, Mode=OneWay}" Margin="0,4"/>',
     '<TextBlock Text="{Binding ImageStatus, Mode=OneWay}" TextWrapping="Wrap" Margin="0,4"/>')

# Check the actual rendered glyph geometry, not merely document scrollWidth.
browser=integration/'browser.py'
code=browser.read_text()
anchor="        card=frame.locator('span.opensilver-inline')"
assert code.count(anchor)==1
test=r'''        status_layout=[]
        for width in (520,1050,1440):
            page.set_viewport_size({'width':width,'height':1100})
            status=frame.locator('span.opensilver-inline').filter(has_text=re.compile(r'^실체화 이미지 .* / 오류 [0-9,]+
edit('verification/build_candidate.sh','CANDIDATE120_BUILD_PASS','CANDIDATE121_BUILD_PASS')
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
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'120-r2-candidate',b'121-r3-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED120_PASS','INTEGRATED121_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH121_PASS',flush=True)
)).filter(visible=True).first
            status.wait_for(timeout=30000)
            status.scroll_into_view_if_needed()
            for _ in range(30):
                geometry=status.evaluate("""e=>{const box=e.closest('.opensilver-textblock'),b=box.getBoundingClientRect(),r=document.createRange();r.selectNodeContents(e);const lines=[...r.getClientRects()].filter(q=>q.width>0);return {text:e.textContent,box:{left:b.left,right:b.right,top:b.top,bottom:b.bottom},lines:lines.map(q=>({left:q.left,right:q.right,top:q.top,bottom:q.bottom})),wrap:getComputedStyle(box).whiteSpace,viewport:document.documentElement.clientWidth};}""")
                bounds=geometry['box']; lines=geometry['lines']
                fits=bool(lines) and all(q['left']>=bounds['left']-2 and q['right']<=min(bounds['right'],geometry['viewport'])+2 and q['top']>=bounds['top']-2 and q['bottom']<=bounds['bottom']+2 for q in lines)
                wrapped=width!=520 or len({round(q['top']) for q in lines})>1
                if fits and wrapped:break
                page.wait_for_timeout(100)
            status_layout.append({'width':width,'fits':fits,'wrapped':wrapped,'geometry':geometry})
            (D/'image-status-layout.json').write_text(json.dumps(status_layout,ensure_ascii=False,indent=2))
            page.screenshot(path=str(D/f'image-status-{width}.png'))
            assert fits and wrapped,(width,geometry)
        mark('actual resource status all glyphs fit at 520/1050/1440 widths; narrow text wraps')
'''
browser.write_text(code.replace(anchor,test+anchor))
edit('projects/MmsWebLab.Browser/wwwroot/index.html','120-r2-candidate','121-r3-candidate',3)
edit('verification/build_candidate.sh','CANDIDATE120_BUILD_PASS','CANDIDATE121_BUILD_PASS')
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
for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'120-r2-candidate',b'121-r3-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED120_PASS','INTEGRATED121_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH121_PASS',flush=True)
