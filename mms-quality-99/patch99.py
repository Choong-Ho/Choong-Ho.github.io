from pathlib import Path
import sys,zipfile,json,hashlib
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def replace(s,old,new):
    assert s.count(old)==1,(old[:160],s.count(old))
    return s.replace(old,new)
def edit(rel,old,new):
    p=projects/rel;p.write_text(replace(p.read_text(),old,new))

# The published bitmap owns its encoded stream. The temporary editable RGBA
# buffer is needed only when painting, not while displaying a finished image.
rel='Demo.Web.Foundation/RasterSurface.cs'
edit(rel,'        private BitmapImage _source = new BitmapImage();','        private BitmapImage _source = new BitmapImage();\n        private int[] _pixels;')
edit(rel,'''        public int[] Pixels
        {
            get;
            private set;
        }''','''        public int[] Pixels
        {
            get
            {
                if (_source == null)
                {
                    throw new ObjectDisposedException(nameof(RasterSurface));
                }
                return _pixels ??= new int[checked(PixelWidth * PixelHeight)];
            }
        }

        public bool HasPixels => _pixels != null;

        public int RetainedPixelBytes => (_pixels?.Length ?? 0) * sizeof(int);''')
edit(rel,'            Pixels = new int[checked(width * height)];','''            if (width <= 0 || height <= 0)
            {
                throw new ArgumentOutOfRangeException(nameof(width));
            }
            _ = checked(width * height);''')
edit(rel,'''        public void Publish()
        {
            SetPixels(_source ?? throw new ObjectDisposedException(nameof(RasterSurface)), Pixels, PixelWidth, PixelHeight);
        }''','''        public void Publish()
        {
            SetPixels(_source ?? throw new ObjectDisposedException(nameof(RasterSurface)),
                _pixels ?? throw new InvalidOperationException("No editable pixels to publish."), PixelWidth, PixelHeight);
        }

        // 게시 이미지를 바꾸지 않는다. 다음 렌더 시 실제 픽셀을 다시 생성한다.
        public void DiscardPixels() => _pixels = null;''')
edit(rel,'            Pixels = null;','            _pixels = null;')
# Map counts stay authoritative across tab switches. A hidden report does not
# retain the editable pixel/coverage arrays. An unchanged image is reused.
rel='Demo.Web.Visualization/MapSelectionRaster.cs'
edit(rel,'        #region Constructors','        #region Properties\n        public int RetainedBytes => _coverage.Length * sizeof(ushort);\n        #endregion\n        #region Constructors')
rel='Demo.Web.Visualization/WaferMapViewModel.cs'
edit(rel,'        private bool _building;','        private bool _building;\n        private bool _selectionNeedsPublish;')
edit(rel,'        public string Status =>','''        public int RetainedRasterBytes => (_baseSurface?.RetainedPixelBytes ?? 0) +
            (_selectionSurface?.RetainedPixelBytes ?? 0) + (_previewSurface?.RetainedPixelBytes ?? 0) +
            (_selectionRaster?.RetainedBytes ?? 0) + (_isPreview ? 0 : (_cduPixels?.Length ?? 0) * sizeof(int));

        public string Status =>''')
edit(rel,'''        // 화면 밖에서는 미완료 보간만 중단한다. 완성된 비트맵과 필드는 재사용한다.''','''        // 비가시 Report는 편집용 버퍼만 버린다. 게시 이미지와 수치 필드, 카메라/선택 상태는 보존한다.''')
edit(rel,'''            if (!active)
            {
                CancelField();
            }
            else if (Options.Mode == "CDU" && (_field == null || _fieldResolution != Options.Resolution))
            {
                RenderBase();
            }''','''            if (!active)
            {
                CancelField();
                if (!_isPreview)
                {
                    _baseSurface?.DiscardPixels();
                    _selectionSurface?.DiscardPixels();
                    _selectionRaster = null;
                    _cduPixels = null;
                }
                return;
            }

            if (Options.Mode == "CDU" && (_field == null || _fieldResolution != Options.Resolution))
            {
                RenderBase();
            }
            if (_selectionNeedsPublish)
            {
                DrawSelectionLayer();
            }''')
edit(rel,'''                bitmap.Publish();
                Image = bitmap.Source;''','''                bitmap.Publish();
                if (!_isPreview)
                {
                    bitmap.DiscardPixels();
                }
                Image = bitmap.Source;''')
edit(rel,'''            if (!render)
            {
                return false;
            }''','''            if (!render)
            {
                // 현재 표시 모드에서 보이는 선택의 변화만 게시 대상으로 기록한다.
                return ShowDefects || (oldRegionCount == 0) != (regionCount == 0);
            }''')
edit(rel,'''            bool changed = false;
            foreach (int id in delta.Removed)
            {
                changed |= ChangeSelection(id, -1, true);
            }

            foreach (int id in delta.Added)
            {
                changed |= ChangeSelection(id, 1, true);
            }

            if (changed)
            {
                PublishSelection(_selectionSurface);
            }''','''            if (!delta.HasSelectionChanges)
            {
                return;
            }

            bool render = _active;
            if (render && (_selectionRaster == null || _selectionSurface?.HasPixels != true))
            {
                PopulateSelectionLayer();
            }

            bool changed = false;
            foreach (int id in delta.Removed)
            {
                changed |= ChangeSelection(id, -1, render);
            }

            foreach (int id in delta.Added)
            {
                changed |= ChangeSelection(id, 1, render);
            }

            if (changed)
            {
                if (render)
                {
                    PublishSelection(_selectionSurface);
                }
                else
                {
                    _selectionNeedsPublish = true;
                }
            }''')
edit(rel,'''            var bitmap = _selectionSurface ??= NewBitmap(SurfaceSize);
            _selectionRaster ??= new MapSelectionRaster(SurfaceSize);''','''            if (!_active)
            {
                _selectionNeedsPublish = true;
                return;
            }

            PopulateSelectionLayer();
            PublishSelection(_selectionSurface);
        }

        private void PopulateSelectionLayer()
        {
            var bitmap = _selectionSurface ??= NewBitmap(SurfaceSize);
            _selectionRaster ??= new MapSelectionRaster(SurfaceSize);''')
edit(rel,'''            PublishSelection(bitmap);
        }

        private void PublishSelection(RasterSurface bitmap)
        {
            bitmap.Publish();''','''        }

        private void PublishSelection(RasterSurface bitmap)
        {
            bitmap.Publish();
            _selectionNeedsPublish = false;''')
# Chart base and selection images follow the same policy. Rebuild coverage
# from bin counts only before a new edit, not simply when revisiting a tab.
rel='Demo.Web.Visualization/DistributionPlot.cs'
edit(rel,'        private readonly byte[] _coverage = new byte[Width * Height];','        private byte[] _coverage;\n        private bool _active = true;\n        private bool _selectionNeedsPublish;\n        private bool _disposed;')
edit(rel,'        public BitmapSource Image =>','''        public int RetainedRasterBytes => (_baseSurface?.RetainedPixelBytes ?? 0) +
            (_selectionSurface?.RetainedPixelBytes ?? 0) + (_coverage?.Length ?? 0);

        public BitmapSource Image =>''')
edit(rel,'''            bitmap.Publish();
            BaseBuilds++;''','''            bitmap.Publish();
            bitmap.DiscardPixels();
            BaseBuilds++;''')
edit(rel,'''        public void RenderSelection(IReadOnlySet<int> selected)
        {
            Array.Clear(_selectedCounts, 0, _selectedCounts.Length);
            Array.Clear(_coverage, 0, _coverage.Length);
            _selectionSurface ??= NewBitmap();
            Array.Clear(_selectionSurface.Pixels, 0, _selectionSurface.Pixels.Length);
            if (selected != null)
            {
                foreach (int id in selected)
                {
                    ChangeSelection(id, 1);
                }
            }

            PublishSelection();
        }

        public void ApplySelection(SelectionDelta delta)
        {
            if (_selectionSurface == null)
            {
                return;
            }

            bool changed = false;
            foreach (int id in delta.Removed)
            {
                changed |= ChangeSelection(id, -1);
            }

            foreach (int id in delta.Added)
            {
                changed |= ChangeSelection(id, 1);
            }

            if (changed)
            {
                PublishSelection();
            }
        }

        private bool ChangeSelection(int id, int direction)''','''        public void SetActive(bool active)
        {
            if (_disposed || _active == active)
            {
                return;
            }

            _active = active;
            if (!active)
            {
                _baseSurface?.DiscardPixels();
                _selectionSurface?.DiscardPixels();
                _coverage = null;
            }
            else if (_selectionNeedsPublish)
            {
                PopulateSelectionLayer();
                PublishSelection();
            }
        }

        public void RenderSelection(IReadOnlySet<int> selected)
        {
            Array.Clear(_selectedCounts, 0, _selectedCounts.Length);
            if (selected != null)
            {
                foreach (int id in selected)
                {
                    ChangeSelection(id, 1, false);
                }
            }

            if (_active)
            {
                PopulateSelectionLayer();
                PublishSelection();
            }
            else
            {
                _selectionNeedsPublish = true;
            }
        }

        public void ApplySelection(SelectionDelta delta)
        {
            if (_disposed || !delta.HasSelectionChanges)
            {
                return;
            }

            bool render = _active;
            if (render && (_coverage == null || _selectionSurface?.HasPixels != true))
            {
                PopulateSelectionLayer();
            }

            bool changed = false;
            foreach (int id in delta.Removed)
            {
                changed |= ChangeSelection(id, -1, render);
            }

            foreach (int id in delta.Added)
            {
                changed |= ChangeSelection(id, 1, render);
            }

            if (changed)
            {
                if (render)
                {
                    PublishSelection();
                }
                else
                {
                    _selectionNeedsPublish = true;
                }
            }
        }

        private void PopulateSelectionLayer()
        {
            _coverage ??= new byte[Width * Height];
            Array.Clear(_coverage, 0, _coverage.Length);
            _selectionSurface ??= NewBitmap();
            Array.Clear(_selectionSurface.Pixels, 0, _selectionSurface.Pixels.Length);
            for (int slot = 0; slot < _selectedCounts.Length; slot++)
            {
                if (_selectedCounts[slot] > 0)
                {
                    PaintSelection(_index.Bins.Keys[slot], 1);
                }
            }
        }

        private bool ChangeSelection(int id, int direction, bool render)''')
edit(rel,'''            // 겹치는 5×5 강조 표시를 참조 개수로 관리한다. 한 버킷 해제 시 이웃 버킷을 지우지 않는다.
            int cx = key % Width;
            int cy = key / Width;
            int pixelDelta = count == 0 ? -1 : 1;''','''            if (render)
            {
                PaintSelection(key, count == 0 ? -1 : 1);
            }
            return true;
        }

        // 겹치는 5×5 강조 표시를 참조 개수로 관리한다. 한 버킷 해제 시 이웃 버킷을 지우지 않는다.
        private void PaintSelection(int key, int pixelDelta)
        {
            int cx = key % Width;
            int cy = key / Width;''')
edit(rel,'''            return true;
        }

        private void PublishSelection()
        {
            _selectionSurface.Publish();''','''        }

        private void PublishSelection()
        {
            _selectionSurface.Publish();
            _selectionNeedsPublish = false;''')
edit(rel,'''            _index = new DistributionIndex();
            _selectedCounts = Array.Empty<int>();
            Array.Clear(_coverage, 0, _coverage.Length);''','''            if (_disposed)
            {
                return;
            }
            _disposed = true;
            _index = new DistributionIndex();
            _selectedCounts = Array.Empty<int>();
            _coverage = null;''')
rel='MmsWebLab/ReportSession.cs'
edit(rel,'''            _store.SetActive(active);
            foreach (var map in Maps)''','''            _store.SetActive(active);
            _chartModule.Plot.SetActive(active);
            foreach (var map in Maps)''')
edit(rel,'        internal Task InitializeAsync(CancellationToken token) =>','''        internal int RetainedRasterBytes => Maps.Sum(map => map.RetainedRasterBytes) + _chartModule.Plot.RetainedRasterBytes;

        internal Task InitializeAsync(CancellationToken token) =>''')
# Compact immutable measurement metadata. The synthetic ID already defines
# Lot/Die/Shot, so remove redundant stored fields without changing identity/CD.
rel='Demo.Web.Core/Measurement.cs'
p=projects/rel;s=p.read_text()
for name,expr in [('Lot','Id % 2'),('Die','(Id / 2) % 20'),('X','(Id / 40) % 4'),('Y','(Id / 40) % 16 / 4')]:
    s=replace(s,'        public int '+name+'\n        {\n            get;\n        }','        public int '+name+' => '+expr+';')
s=replace(s,'''            Lot = id % 2;
            Die = (id / 2) % 20;
            int shot = (id / 40) % 16;
            X = shot % 4;
            Y = shot / 4;
''','')
p.write_text(s)
# Opt-in actual live Report metrics; no additional strong ownership or allocation in normal mode.
rel='MmsWebLab/ReportLifetimeDiagnostics.cs'
edit(rel,'        public static string Snapshot()','''        public static int RetainedRasterBytes()
        {
            int bytes = 0;
            if (_observations.TryGetValue("Report", out var observation))
            {
                foreach (var reference in observation.References)
                {
                    if (reference.TryGetTarget(out var value) && value is ReportSession report)
                    {
                        bytes += report.RetainedRasterBytes;
                    }
                }
            }
            return bytes;
        }

        public static string Snapshot()''')
rel='MmsWebLab.Browser/RuntimeDiagnostics.cs'
edit(rel,'        [JSExport]\n        public static void BeginVisualObservation()','''        [JSExport]
        public static int RetainedRasterBytes() => ReportLifetimeDiagnostics.RetainedRasterBytes();

        [JSExport]
        public static void BeginVisualObservation()''')
# Explicit independent formula oracle: unchanged synthetic IDs, metadata and
# all four drift families; do not compare the implementation with itself.
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
needle='        Console.WriteLine("CORE98_PREVIEW_DRAIN_PASS");'
s=replace(s,needle,needle+'''
        foreach (int seed in new[]{0,1,2,3,45,98,99})
        {
            for(int id=0;id<100000;id+=19)
            {
                var row=new Measurement(id,seed);
                int lot=id%2, die=(id/2)%20, shot=(id/40)%16;
                uint noise=unchecked((uint)(id+seed)*2654435761u);
                noise^=noise>>16;
                double drift=(seed&3) switch
                {
                    1=>Math.Sqrt(Math.Pow(die%5-2.0,2)+Math.Pow(die/5-1.5,2))*0.8,
                    2=>(die==7||die==8)?1.8:0,
                    3=>lot==1?1.5:0,
                    _=>0
                };
                double cd=29.5+drift+(noise/(double)uint.MaxValue-0.5)*2.5;
                Assert(row.Lot==lot && row.Die==die && row.X==shot%4 && row.Y==shot/4 &&
                    row.JobID==1+lot*6+id/640%6 && row.CD==cd,"Derived metadata preserves synthetic data contract");
            }
        }
        Console.WriteLine("CORE99_COMPACT_MEASUREMENT_PASS");
''')
p.write_text(s)
p=projects/'MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('98-candidate','99-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE98_BUILD_PASS','CANDIDATE99_BUILD_PASS'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        lines=(projects/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
for key,file,anchor in [('web78-data','Demo.Web.Foundation/RasterSurface.cs','public void DiscardPixels()'),('web78-data','Demo.Web.Visualization/DistributionPlot.cs','public void SetActive(bool active)'),('web78-data','Demo.Web.Core/Measurement.cs','public int Lot => Id % 2')]:
    lines=(projects/file).read_text().splitlines()
    a[key]['refs'].append({'file':file,'line':next(i+1 for i,line in enumerate(lines) if anchor in line),'anchor':anchor})
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'98-candidate',b'99-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration98','/tmp/integration99').replace('/tmp/site98','/tmp/site99').replace('/tmp/mms98.zip','/tmp/mms99.zip').replace('INTEGRATED98_PASS','INTEGRATED99_PASS').replace('HTTP98_INTEGRATED_PASS','HTTP99_INTEGRATED_PASS'))
for directory,out in [(root,Path('/tmp/mms99.zip')),(integration,Path('/tmp/integration99.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH99_PASS',flush=True)
