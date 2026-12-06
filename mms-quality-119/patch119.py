from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
baseline='--baseline' in sys.argv
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:150],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
def region(file,start,end,new):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(start)==1 and s.count(end)==1,(file,start,end)
 a=s.index(start);b=s.index(end,a);p.write_text(s[:a]+new+s[b:],encoding='utf-8')
if not baseline:
 f='projects/Demo.Web.Core/TabWorkspace.cs'
 edit(f,'using System.Collections.ObjectModel;','using System.Collections.ObjectModel;\nusing System.Collections.Specialized;\nusing System.ComponentModel;')
 edit(f,'        private bool _mutating, _shutdown, _batch;','''        private bool _mutating, _shutdown, _batch;
        private bool _selectionDirty;
        private Task _shutdownTask;
        private readonly WorkspaceItems _notifications;''')
 edit(f,'            Items = new ReadOnlyObservableCollection<TabEntry<T>>(_items);','            _notifications = new WorkspaceItems(_items);\n            Items = _notifications;')
 edit(f,'                _items.Add(entry);','                _notifications.Change(() => _items.Add(entry));',2)
 edit(f,'''                _notifications.Change(() => _items.Add(entry));
                SetSelected(entry);''','''                // Collection observers see a committed header. Their failure
                // must not skip the remaining selection/activation boundary.
                ResourceCleanup.RunAll(
                    () => _notifications.Change(() => _items.Add(entry)),
                    () => SetSelected(entry));''')
 edit(f,'''            if (ReferenceEquals(Selected, entry))
            {
                return;
            }

            Selected = entry;
            if (!_batch)
            {
                SelectionChanged?.Invoke();
            }''','''            if (!ReferenceEquals(Selected, entry))
            {
                Selected = entry;
                _selectionDirty = true;
            }

            if (!_batch && _selectionDirty)
            {
                PublishSelection();
            }''')
 edit(f,'        public Task CloseAsync(string key)','''        private void PublishSelection()
        {
            // A failed View creation is retried by an explicit reselection
            // instead of treating a committed selection as synchronized.
            ResourceCleanup.RunNotifications(SelectionChanged);
            _selectionDirty = false;
        }

        public Task CloseAsync(string key)''')
 edit(f,'                _items.Move(_items.IndexOf(entry), targetIndex);','                _notifications.Change(() => _items.Move(_items.IndexOf(entry), targetIndex));')
 edit(f,'''        public async Task ShutdownAsync()
        {
            _verifyAccess();
            if (_mutating)
            {
                throw new InvalidOperationException("Reentrant workspace change.");
            }

            _shutdown = true;''','''        public Task ShutdownAsync()
        {
            _verifyAccess();
            if (_shutdownTask != null)
            {
                return _shutdownTask;
            }

            if (_mutating || _batch)
            {
                throw new InvalidOperationException("Reentrant workspace change.");
            }

            return ResourceCleanup.RunOnceAsync(ref _shutdownTask, ShutdownCoreAsync);
        }

        private async Task ShutdownCoreAsync()
        {
            _shutdown = true;''')
 edit(f,'            var previous = Selected;\n            var jobs','            var jobs')
 edit(f,'            if (!ReferenceEquals(previous, Selected))','            if (_selectionDirty)')
 edit(f,'                    SelectionChanged?.Invoke();','                    PublishSelection();')
 edit(f,'                    Releasing?.Invoke(entry);','''                    List<Exception> releaseErrors = null;
                    foreach (var release in Delegate.EnumerateInvocationList(Releasing))
                    {
                        try
                        {
                            release(entry);
                        }
                        catch (Exception error)
                        {
                            (releaseErrors ??= new List<Exception>()).Add(error);
                        }
                    }

                    ResourceCleanup.RethrowFailures(releaseErrors);''')
 edit(f,'                    _items.Remove(entry);','                    _notifications.Change(() => _items.Remove(entry));')
 edit(f,'            if (_mutating)\n            {\n                throw new InvalidOperationException("Reentrant workspace change.");\n            }','            if (_mutating || _batch)\n            {\n                throw new InvalidOperationException("Reentrant workspace change.");\n            }')
 # Preserve read-only collection contract but isolate every observer and postpone
 # exceptions until the source collection has delivered its full event sequence.
 edit(f,'''        #endregion
    }
}''','''        #endregion

        private sealed class WorkspaceItems : ReadOnlyObservableCollection<TabEntry<T>>
        {
            private List<Exception> _errors;

            protected override event NotifyCollectionChangedEventHandler CollectionChanged;
            protected override event PropertyChangedEventHandler PropertyChanged;

            public WorkspaceItems(ObservableCollection<TabEntry<T>> source) : base(source)
            {
            }

            public void Change(Action mutation)
            {
                try
                {
                    mutation();
                }
                catch (Exception error)
                {
                    (_errors ??= new List<Exception>()).Add(error);
                }
                finally
                {
                    var errors = _errors;
                    _errors = null;
                    ResourceCleanup.RethrowFailures(errors);
                }
            }

            protected override void OnCollectionChanged(NotifyCollectionChangedEventArgs args)
            {
                foreach (var observer in Delegate.EnumerateInvocationList(CollectionChanged))
                {
                    try
                    {
                        observer(this, args);
                    }
                    catch (Exception error)
                    {
                        (_errors ??= new List<Exception>()).Add(error);
                    }
                }
            }

            protected override void OnPropertyChanged(PropertyChangedEventArgs args)
            {
                foreach (var observer in Delegate.EnumerateInvocationList(PropertyChanged))
                {
                    try
                    {
                        observer(this, args);
                    }
                    catch (Exception error)
                    {
                        (_errors ??= new List<Exception>()).Add(error);
                    }
                }
            }
        }
    }
}''')
 edit(f,'''            try
            {
                if (entry.IsRealized)
                {
                    await entry.Session.CloseAsync();
                }
            }
            catch (Exception ex)
            {
                (errors ?? (errors = new List<Exception>())).Add(ex);
            }''','''            Task closing = null;
            try
            {
                if (entry.IsRealized)
                {
                    closing = entry.Session.CloseAsync();
                    await closing;
                }
            }
            catch (Exception error)
            {
                errors ??= new List<Exception>();
                if (closing?.IsFaulted == true)
                {
                    errors.AddRange(closing.Exception.InnerExceptions);
                }
                else
                {
                    errors.Add(error);
                }
            }''')
 edit(f,'''                    completion.TrySetException(errors);''','''                    // Await must preserve every independent failure, not only
                    // the first item of a multi-exception Task.
                    try
                    {
                        ResourceCleanup.RethrowFailures(errors);
                    }
                    catch (Exception error)
                    {
                        completion.TrySetException(error);
                    }''')
 f='projects/Demo.Web.Controls/CachedTabControl.cs'
 region(f,'        private void Attach(TabWorkspace<ITabSession> workspace)','        private void OnItemsChanged(','''        private void Attach(TabWorkspace<ITabSession> workspace)
        {
            if (_workspace == workspace)
            {
                return;
            }

            bool previous = _synchronizing;
            _synchronizing = true;
            try
            {
                ResourceCleanup.RunAll(DetachWorkspace, () =>
                {
                    if (workspace == null)
                    {
                        return;
                    }

                    _workspace = workspace;
                    workspace.SelectionChanged += Synchronize;
                    workspace.Releasing += Release;
                    ((INotifyCollectionChanged)workspace.Items).CollectionChanged += OnItemsChanged;
                    SelectionChanged += OnTabChanged;
                    Synchronize();
                });
            }
            finally
            {
                _synchronizing = previous;
            }
        }

        private void DetachWorkspace()
        {
            var workspace = _workspace;
            if (workspace == null)
            {
                return;
            }

            _workspace = null;
            workspace.SelectionChanged -= Synchronize;
            workspace.Releasing -= Release;
            ((INotifyCollectionChanged)workspace.Items).CollectionChanged -= OnItemsChanged;
            SelectionChanged -= OnTabChanged;
            var tabs = new List<TabItem>(_tabs.Values);
            _tabs.Clear();
            var actions = new List<Action>(tabs.Count + 1);
            foreach (var tab in tabs)
            {
                actions.Add(() => ClearContent(tab));
            }

            actions.Add(Items.Clear);
            ResourceCleanup.RunAll(actions.ToArray());
        }

        private static void ClearContent(TabItem tab)
        {
            var view = tab.Content as FrameworkElement;
            ResourceCleanup.RunAll(
                () => { if (view != null) view.DataContext = null; },
                () => tab.Content = null);
        }

''')
 edit(f,'''                    Items.RemoveAt(e.OldStartingIndex);
                    Items.Insert(e.NewStartingIndex, tab);
                    RefreshIndices();
                    var selected = _workspace.Selected;
                    SelectedItem = selected == null ? null : _tabs[selected.Key];
                    _revealSelected = true;''','''                    ResourceCleanup.RunAll(
                        () => Items.RemoveAt(e.OldStartingIndex),
                        () =>
                        {
                            if (!Items.Contains(tab))
                            {
                                Items.Insert(e.NewStartingIndex, tab);
                            }
                        },
                        RefreshIndices,
                        () =>
                        {
                            var selected = _workspace.Selected;
                            SelectedItem = selected == null ? null : _tabs[selected.Key];
                            _revealSelected = true;
                        });''')
 edit(f,'''                    if (_tabs.ContainsKey(entry.Key))
                    {
                        continue;
                    }''','''                    if (_tabs.TryGetValue(entry.Key, out var existing))
                    {
                        if (!Items.Contains(existing))
                        {
                            Items.Add(existing);
                        }

                        continue;
                    }''')
 edit(f,'''                    var view = CreateView(selected.Session);
                    view.DataContext = selected.Session;
                    activeTab.Content = view;''','''                    FrameworkElement view = null;
                    try
                    {
                        view = CreateView(selected.Session) ??
                            throw new InvalidOperationException("View factory returned null.");
                        view.DataContext = selected.Session;
                        activeTab.Content = view;
                    }
                    catch (Exception creation)
                    {
                        ResourceCleanup.RunAll(
                            () => { if (view != null) view.DataContext = null; },
                            () => activeTab.Content = null,
                            () => System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(creation).Throw());
                    }''')
 edit(f,'''                if (tab.Content is FrameworkElement view)
                {
                    view.DataContext = null;
                }

                tab.Content = null;
                Items.Remove(tab);
                _tabs.Remove(entry.Key);
                RefreshIndices();''','''                _tabs.Remove(entry.Key);
                ResourceCleanup.RunAll(
                    () => ClearContent(tab),
                    () => Items.Remove(tab),
                    RefreshIndices);''')
 # Preserve synchronization guard when Attach invokes Synchronize.
 edit(f,'''        private void Synchronize()
        {
            _synchronizing = true;''','''        private void Synchronize()
        {
            bool previous = _synchronizing;
            _synchronizing = true;''')
 edit(f,'''            finally
            {
                _synchronizing = false;
            }
        }

        private void Release(''','''            finally
            {
                _synchronizing = previous;
            }
        }

        private void Release(''')
 f='projects/MmsWebLab/DeferredReportView.xaml.cs'
 edit(f,'using System.ComponentModel;','using System;\nusing System.Collections.Generic;\nusing System.ComponentModel;\nusing IndependentDemo.Core;')
 edit(f,'        private ReportSession _displayed;','        private ReportSession _displayed;\n        private bool _refreshing;\n        private bool _refreshPending;')
 region(f,'        private void Refresh()','        #endregion\n    }\n}', '''        private void Refresh()
        {
            _refreshPending = true;
            if (_refreshing)
            {
                return;
            }

            _refreshing = true;
            List<Exception> errors = null;
            try
            {
                while (_refreshPending)
                {
                    _refreshPending = false;
                    try
                    {
                        RefreshCore();
                    }
                    catch (Exception error)
                    {
                        (errors ??= new List<Exception>()).Add(error);
                    }
                }
            }
            finally
            {
                _refreshing = false;
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        private void RefreshCore()
        {
            var report = _session?.Report;
            if (ReferenceEquals(_displayed, report) &&
                (report != null || ReportHost.Content == null))
            {
                return;
            }

            _displayed = null;
            var previous = ReportHost.Content as FrameworkElement;
            ResourceCleanup.RunAll(
                () => { if (previous != null) previous.DataContext = null; },
                () => ReportHost.Content = null,
                () =>
                {
                    if (report == null || !ReferenceEquals(report, _session?.Report))
                    {
                        return;
                    }

                    if (ReportHost.Content != null)
                    {
                        throw new InvalidOperationException("Previous Report view was not detached.");
                    }

                    FrameworkElement view = null;
                    try
                    {
                        view = new ReportView();
                        view.DataContext = report;
                        ReportHost.Content = view;
                        _displayed = report;
                    }
                    catch (Exception creation)
                    {
                        ResourceCleanup.RunAll(
                            () => { if (view != null) view.DataContext = null; },
                            () => ReportHost.Content = null,
                            () => System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(creation).Throw());
                    }
                },
                () => Status.Visibility = _displayed == null ? Visibility.Visible : Visibility.Collapsed);
        }
''')
 f='projects/MmsWebLab/AnalysisWorkspaceViewModel.cs'
 edit(f,'''                    SetPropertyChanged(ref _selectedPageIndex, value);
                    PreviewModel.SetActive(value == 0);
                    UpdateActiveReport();''','''                    _selectedPageIndex = value;
                    ResourceCleanup.RunAll(
                        () => OnPropertyChanged(nameof(SelectedPageIndex)),
                        () => PreviewModel.SetActive(_selectedPageIndex == 0),
                        UpdateActiveReport);''')
 edit(f,'''            UpdateActiveReport();
            OnPropertyChanged(nameof(ReportStatus));
            OnPropertyChanged(nameof(SelectedEntry));''','''            ResourceCleanup.RunAll(
                UpdateActiveReport,
                () => OnPropertyChanged(nameof(ReportStatus)),
                () => OnPropertyChanged(nameof(SelectedEntry)));''')
 edit(f,'''            _active?.SetActive(false);
            _active = next;
            _active?.SetActive(true);''','''            var previous = _active;
            _active = next;
            ResourceCleanup.RunAll(
                () => previous?.SetActive(false),
                () =>
                {
                    if (!_shuttingDown && ReferenceEquals(_active, next))
                    {
                        next?.SetActive(true);
                    }
                });''')
 edit('projects/MmsWebLab/MainPage.xaml.cs','using System.ComponentModel;','using System.ComponentModel;\nusing IndependentDemo.Core;')
 edit('projects/MmsWebLab/MainPage.xaml.cs','''            ReportTabs.Workspace = null;
            DataContext = null;''','''            ResourceCleanup.RunAll(
                () => ReportTabs.Workspace = null,
                () => DataContext = null);''')
 edit('projects/MmsWebLab.Browser/wwwroot/index.html','118-r1-candidate','119-r1-candidate',3)
 edit('verification/build_candidate.sh','CANDIDATE118_BUILD_PASS','CANDIDATE119_BUILD_PASS')
(root/'verification/CoreTests/Workspace119Tests.cs').write_text(Path(__file__).with_name('Workspace119Tests.cs').read_text(),encoding='utf-8')
edit('verification/CoreTests/Program.cs','        Ownership117Tests.Run();','        Ownership117Tests.Run();\n        await Workspace119Tests.RunAsync();')
if '--probe' in sys.argv:
 f='projects/MmsWebLab/ReportLifetimeDiagnostics.cs'
 edit(f,'        public static int RetainedRasterBytes()',Path(__file__).with_name('probe.txt').read_text()+'\n        public static int RetainedRasterBytes()')
 edit('projects/MmsWebLab.Browser/RuntimeDiagnostics.cs','        [JSExport]\n        public static int RetainedRasterBytes()', '''        [JSExport]
        public static Task<string> Probe119() => ReportLifetimeDiagnostics.Probe119();

        [JSExport]
        public static int RetainedRasterBytes()''')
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
if not baseline:
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'118-r1-candidate',b'119-r1-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED118_PASS','INTEGRATED119_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH119_PASS',flush=True)
