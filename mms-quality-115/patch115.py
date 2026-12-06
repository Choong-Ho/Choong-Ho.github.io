from pathlib import Path
import sys,zipfile,json,hashlib,xml.etree.ElementTree as ET
root,integration=map(Path,sys.argv[1:3])
baseline='--baseline' in sys.argv
def edit(file,old,new,count=1):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(old)==count,(file,old[:140],s.count(old),count)
 p.write_text(s.replace(old,new),encoding='utf-8')
def region(file,start,end,new):
 p=root/file;s=p.read_text(encoding='utf-8-sig')
 assert s.count(start)==1 and s.count(end)==1,(file,start,end)
 a=s.index(start);b=s.index(end,a);p.write_text(s[:a]+new+s[b:],encoding='utf-8')
if not baseline:
 f='projects/Demo.Web.Core/ResourceCleanup.cs'
 edit(f,'        private static void ThrowIfFailed(List<Exception> errors)','''        // 통지의 단일 오류는 원래 계약과 스택을 유지한다.
        public static void RethrowFailures(List<Exception> errors)
        {
            if (errors?.Count == 1)
            {
                System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(errors[0]).Throw();
            }
            ThrowIfFailed(errors);
        }

        private static void ThrowIfFailed(List<Exception> errors)''')
 f='projects/Demo.Web.Core/AnalysisState.cs'
 edit(f,'        private int _eligibleSelectedCount;','''        private int _eligibleSelectedCount;
        private bool _executingChange;
        private bool _publishingChange;
        private Queue<Action> _deferredChanges;''')
 # All public mutations pass through the same UI-context transaction.
 for signature,call in [
  ('Select(IReadOnlyList<int> ids, bool toggle, Predicate<int> scope = null)','ids, toggle, scope'),
  ('SelectOrderedRange(MeasurementOrder order, int first, int last, bool toggle)','order, first, last, toggle'),
  ('SelectAll(bool entireReport = false)','entireReport'),
  ('Clear()',''),
  ('ExcludeSelected()',''),
  ('Restore()',''),
  ('Filter(int? lot, int? die)','lot, die')]:
  name=signature.split('(')[0]
  edit(f,'        public void '+signature+'\n        {','        public void '+signature+' => ExecuteChange(() => '+name+'Core('+call+'));\n\n        private void '+signature.replace(name+'(',name+'Core(',1)+'\n        {')
 edit(f,'Changed?.Invoke(delta);','NotifyChange(delta);',6)
 edit(f,'        private void Publish(SelectionDelta delta)','''        // UI context only. A nested request received during publication must
        // not mutate the authoritative state before the preceding delta has
        // reached all observers. The outer sender scope unwinds before drain.
        public void ExecuteChange(Action change)
        {
            if (change == null)
            {
                throw new ArgumentNullException(nameof(change));
            }

            if (_publishingChange)
            {
                (_deferredChanges ??= new Queue<Action>()).Enqueue(change);
                return;
            }

            if (_executingChange)
            {
                change();
                return;
            }

            _executingChange = true;
            List<Exception> errors = null;
            try
            {
                do
                {
                    try
                    {
                        change();
                    }
                    catch (Exception error)
                    {
                        (errors ??= new List<Exception>()).Add(error);
                    }

                    if (_deferredChanges == null || _deferredChanges.Count == 0)
                    {
                        break;
                    }

                    change = _deferredChanges.Dequeue();
                } while (true);
            }
            finally
            {
                _executingChange = false;
                _deferredChanges = null;
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        private void NotifyChange(SelectionDelta delta)
        {
            _publishingChange = true;
            List<Exception> errors = null;
            try
            {
                foreach (var observer in Delegate.EnumerateInvocationList(Changed))
                {
                    try
                    {
                        observer(delta);
                    }
                    catch (Exception error)
                    {
                        (errors ??= new List<Exception>()).Add(error);
                    }
                }
            }
            finally
            {
                _publishingChange = false;
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        private void Publish(SelectionDelta delta)''')
 f='projects/MmsWebLab/ReportSelectionRouter.cs'
 edit(f,'''            // Changes publish synchronously. Restore the previous sender even
            // if a nested request or a subscriber exception occurs.
            string previous = CurrentSender;''','''            // The state owns the transaction. A request received while
            // publishing is accepted now and applied in FIFO order later.
            // Its sender is installed at execution, not admission.
            _state.ExecuteChange(() => ApplyRequest(message, sender));
            return true;
        }

        private void ApplyRequest(SelectionRequest message, string sender)
        {
            if (!_analysisReady() && (sender == _wafer || sender == _die || sender == _chart))
            {
                return;
            }

            string previous = CurrentSender;''')
 edit(f,'''                return true;
            }
            finally { CurrentSender = previous; }''','''            }
            finally
            {
                CurrentSender = previous;
            }''')
 f='projects/Demo.Web.Foundation/NotifyPropertyChanged.cs'
 edit(f,'using System.Collections.Generic;','using System;\nusing System.Collections.Generic;\nusing IndependentDemo.Core;')
 edit(f,'''            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));''','''            var handlers = PropertyChanged;
            if (handlers == null)
            {
                return;
            }

            var args = new PropertyChangedEventArgs(name);
            List<Exception> errors = null;
            // Enumerate without allocating an invocation-list array for
            // every realized item notification.
            foreach (var handler in Delegate.EnumerateInvocationList(handlers))
            {
                try
                {
                    handler(this, args);
                }
                catch (Exception error)
                {
                    (errors ??= new List<Exception>()).Add(error);
                }
            }

            ResourceCleanup.RethrowFailures(errors);''')
 f='projects/Demo.Web.Imaging/MeasureDataInfo.cs'
 edit(f,'''                OnPropertyChanged();
                OnPropertyChanged(nameof(CanSelect));
                OnPropertyChanged(nameof(DetailOpacity));''','''                ResourceCleanup.RunAll(
                    () => OnPropertyChanged(nameof(IsDataExcluded)),
                    () => OnPropertyChanged(nameof(CanSelect)),
                    () => OnPropertyChanged(nameof(DetailOpacity)));''')
 f='projects/Demo.Web.Core/SparseWeakIndex.cs'
 edit(f,'using System;','using System;\nusing System.Collections.Generic;')
 edit(f,'        public void VisitLive(Action<T> action)\n        {\n            foreach','''        public void VisitLive(Action<T> action)
        {
            List<Exception> errors = null;
            foreach''')
 edit(f,'''                        action(item);''','''                        try
                        {
                            action(item);
                        }
                        catch (Exception error)
                        {
                            (errors ??= new List<Exception>()).Add(error);
                        }''')
 edit(f,'''            }
        }
        #endregion
    }
}''','''            }

            ResourceCleanup.RethrowFailures(errors);
        }
        #endregion
    }
}''')
 f='projects/Demo.Web.Imaging/MeasureDataProvider.cs'
 region(f,'            foreach (int id in delta.Removed)','        public void Release()', '''            List<Exception> errors = null;
            foreach (int id in delta.Removed)
            {
                if (TryGet(id, out var item))
                {
                    try { item.IsDataSelected = false; }
                    catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
                }
            }

            foreach (int id in delta.Added)
            {
                if (TryGet(id, out var item))
                {
                    try { item.IsDataSelected = true; }
                    catch (Exception error) { (errors ??= new List<Exception>()).Add(error); }
                }
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        private void SynchronizeItem(MeasureDataInfo item)
        {
            var state = _state;
            if (state == null)
            {
                return;
            }

            Exception first = null;
            try { item.IsDataSelected = state.IsSelected(item.Data.Id); }
            catch (Exception error) { first = error; }
            try { item.IsDataExcluded = state.IsExcluded(item.Data.Id); }
            catch (Exception error)
            {
                if (first != null)
                {
                    throw new AggregateException(first, error);
                }

                throw;
            }

            if (first != null)
            {
                System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(first).Throw();
            }
        }

''')
 edit(f,'''            realized.VisitLive(item => item.Detach());

            _groups.Clear();
            _detailCommand = null;
            _detailInput = null;
            _state = null;
            _store = null;''','''            try
            {
                realized.VisitLive(item => item.Detach());
            }
            finally
            {
                _groups.Clear();
                _detailCommand = null;
                _detailInput = null;
                _state = null;
                _store = null;
            }''')
 f='projects/MmsWebLab/ReportSession.cs'
 region(f,'            _items.ApplySelection(delta);','        private void ToggleAll()', '''            string sender = _selection.CurrentSender;
            // The state transaction prevents newer deltas from overtaking
            // these updates. Failure in one owner does not skip another.
            ResourceCleanup.RunAll(
                () => _items.ApplySelection(delta),
                () =>
                {
                    if (!_closed && !IsDisposed)
                    {
                        _maps.ApplyChange(delta);
                    }
                },
                () =>
                {
                    if (!_closed && !IsDisposed && sender == ThumbnailModule.CurrentGUID && delta.HasSelectionChanges)
                    {
                        ThumbnailModule.InvalidateProjection();
                    }
                },
                () =>
                {
                    if (!_closed && !IsDisposed && (delta.HasSelectionChanges || delta.ExclusionsChanged || delta.FilterChanged))
                    {
                        _detailModule.RefreshSummary();
                    }
                },
                () =>
                {
                    if (!_closed && !IsDisposed)
                    {
                        _bus.SendMessage(new AnalysisChanged(CurrentGUID, sender ?? CurrentGUID,
                            _state.SelectionCount, sender != null, delta));
                    }
                },
                () => { if (!_closed && !IsDisposed) OnPropertyChanged(nameof(Status)); },
                () => { if (!_closed && !IsDisposed) OnPropertyChanged(nameof(AllSelected)); });
        }

''')
 edit(f,'''                OnPropertyChanged(nameof(IsAnalysisReady));
                OnPropertyChanged(nameof(AnalysisStatus));
                OnPropertyChanged(nameof(RetryAnalysisVisibility));''','''                ResourceCleanup.RunAll(
                    () => OnPropertyChanged(nameof(IsAnalysisReady)),
                    () => OnPropertyChanged(nameof(AnalysisStatus)),
                    () => OnPropertyChanged(nameof(RetryAnalysisVisibility)));''')
 f='projects/MmsWebLab/ReportMapCoordinator.cs'
 edit(f,'''                    Map.ApplySelection(delta);
                    MapB.ApplySelection(delta);
                    DieMap.ApplySelection(delta);
                    DieMapB.ApplySelection(delta);
                    _chartModule.ApplySelection(delta);''','''                    ResourceCleanup.RunAll(
                        () => Map.ApplySelection(delta),
                        () => MapB.ApplySelection(delta),
                        () => DieMap.ApplySelection(delta),
                        () => DieMapB.ApplySelection(delta),
                        () => _chartModule.ApplySelection(delta));''')
 edit('projects/MmsWebLab.Browser/wwwroot/index.html','114-r1-candidate','115-r1-candidate',3)
 edit('verification/build_candidate.sh','CANDIDATE114_BUILD_PASS','CANDIDATE115_BUILD_PASS')
# Same tests against actual baseline and corrected product.
(root/'verification/CoreTests/Selection115Tests.cs').write_text(Path(__file__).with_name('Selection115Tests.cs').read_text(),encoding='utf-8')
edit('verification/CoreTests/Program.cs','        await Csv114Tests.RunAsync();','        await Csv114Tests.RunAsync();\n        Selection115Tests.Run();')
# Link the actual foundation notification class for a non-UI fault test.
edit('verification/CoreTests/CoreTests.csproj','    <Compile Include="../../projects/Demo.Web.Foundation/DisposableCollection.cs" Link="DisposableCollection.cs" />','''    <Compile Include="../../projects/Demo.Web.Foundation/NotifyPropertyChanged.cs" Link="NotifyPropertyChanged.cs" />
    <Compile Include="../../projects/Demo.Web.Foundation/DisposableCollection.cs" Link="DisposableCollection.cs" />''')
if '--probe' in sys.argv:
 f='projects/MmsWebLab/ReportLifetimeDiagnostics.cs'
 edit(f,'        public static int RetainedRasterBytes()',Path(__file__).with_name('probe.txt').read_text()+'\n        public static int RetainedRasterBytes()')
 f='projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
 edit(f,'        [JSExport]\n        public static int RetainedRasterBytes()', '''        [JSExport]
        public static Task<string> Probe115() => ReportLifetimeDiagnostics.Probe115();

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
 for n in ['mms/index.html','mms/assets/portfolio.js']:data[n]=data[n].replace(b'114-r1-candidate',b'115-r1-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in data.items():z.writestr(n,b)
if not baseline:
 for p in integration.glob('*.py'):
  p.write_text(p.read_text().replace('INTEGRATED114_PASS','INTEGRATED115_PASS'))
for p in (root/'projects').rglob('*.xaml'):ET.parse(p)
for directory,out in [(root,Path('/tmp/mms110.zip')),(integration,Path('/tmp/integration110.zip'))]:
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(directory.rglob('*')):
   if p.is_file():z.write(p,p.relative_to(directory))
 assert zipfile.ZipFile(out).testzip() is None
 print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH115_PASS',flush=True)
