from pathlib import Path
import sys,zipfile,json,hashlib
root,integration=map(Path,sys.argv[1:3])
projects=root/'projects'
def replace(s,old,new):
    assert s.count(old)==1,(old[:120],s.count(old))
    return s.replace(old,new)
def edit(rel,old,new):
    p=projects/rel;p.write_text(replace(p.read_text(),old,new))
# The catalog has stable dense IDs [0,Count). Store membership in a bounded bitmap.
# Lazily allocate on first selection; clear does not retain a hash table sized for 100k entries.
p=projects/'Demo.Web.Core/MeasurementIdSet.cs'
assert not p.exists()
p.write_text('''using System;
using System.Collections;
using System.Collections.Generic;
using System.Numerics;

namespace IndependentDemo.Core
{
    // 계측 카탈로그의 고정 ID 범위에 대한 집합이다. 전체 선택의 공간 비용을 제한한다.
    internal sealed class MeasurementIdSet : IReadOnlySet<int>
    {
        #region Fields
        private readonly int _capacity;
        private ulong[] _words;
        #endregion

        #region Properties
        public int Count
        {
            get;
            private set;
        }

        internal int StorageBytes => (_words?.Length ?? 0) * sizeof(ulong);
        #endregion

        #region Constructors
        public MeasurementIdSet(int capacity)
        {
            if (capacity < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(capacity));
            }
            _capacity = capacity;
        }
        #endregion

        #region Methods
        public bool Contains(int id) => (uint)id < (uint)_capacity &&
            _words != null && (_words[id >> 6] & (1UL << (id & 63))) != 0;

        internal bool Add(int id)
        {
            if ((uint)id >= (uint)_capacity)
            {
                throw new ArgumentOutOfRangeException(nameof(id));
            }

            _words ??= new ulong[_capacity / 64 + (_capacity % 64 == 0 ? 0 : 1)];
            int index = id >> 6;
            ulong mask = 1UL << (id & 63);
            if ((_words[index] & mask) != 0)
            {
                return false;
            }
            _words[index] |= mask;
            Count++;
            return true;
        }

        internal bool Remove(int id)
        {
            if (!Contains(id))
            {
                return false;
            }
            _words[id >> 6] &= ~(1UL << (id & 63));
            Count--;
            return true;
        }

        internal void Clear()
        {
            if (Count != 0)
            {
                Array.Clear(_words, 0, _words.Length);
                Count = 0;
            }
        }

        public IEnumerator<int> GetEnumerator()
        {
            if (Count == 0)
            {
                yield break;
            }
            for (int i = 0; i < _words.Length; i++)
            {
                ulong word = _words[i];
                while (word != 0)
                {
                    int bit = BitOperations.TrailingZeroCount(word);
                    yield return i * 64 + bit;
                    word &= word - 1;
                }
            }
        }

        IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();

        // 일반적인 외부 집합과의 관계 검사는 중복 입력도 집합으로 취급한다.
        // 실제 분석 경로의 Contains/열거는 변환 없이 위의 고정 비트 배열만 사용한다.
        public bool IsSubsetOf(IEnumerable<int> other) => new HashSet<int>(other).IsSupersetOf(this);
        public bool IsProperSubsetOf(IEnumerable<int> other) => new HashSet<int>(other).IsProperSupersetOf(this);
        public bool IsSupersetOf(IEnumerable<int> other)
        {
            if (other == null) throw new ArgumentNullException(nameof(other));
            foreach (int id in other)
            {
                if (!Contains(id)) return false;
            }
            return true;
        }
        public bool IsProperSupersetOf(IEnumerable<int> other)
        {
            var set = new HashSet<int>(other);
            return Count > set.Count && IsSupersetOf(set);
        }
        public bool Overlaps(IEnumerable<int> other)
        {
            if (other == null) throw new ArgumentNullException(nameof(other));
            foreach (int id in other)
            {
                if (Contains(id)) return true;
            }
            return false;
        }
        public bool SetEquals(IEnumerable<int> other)
        {
            var set = new HashSet<int>(other);
            return Count == set.Count && IsSupersetOf(set);
        }
        #endregion
    }
}
''')
edit('Demo.Web.Core/Demo.Web.Core.csproj','    <Compile Include="MeasurementCatalog.cs" />','    <Compile Include="MeasurementCatalog.cs" />\n    <Compile Include="MeasurementIdSet.cs" />\n    <Compile Include="MapCamera.cs" />')
rel='Demo.Web.Core/AnalysisState.cs'
edit(rel,'        private readonly HashSet<int> _selected = new HashSet<int>();\n        private readonly HashSet<int> _excluded = new HashSet<int>();','        private readonly MeasurementIdSet _selected;\n        private readonly MeasurementIdSet _excluded;')
edit(rel,'            _catalog = catalog;\n            _eligibleCount = catalog.Rows.Length;','            _catalog = catalog;\n            _selected = new MeasurementIdSet(catalog.Rows.Length);\n            _excluded = new MeasurementIdSet(catalog.Rows.Length);\n            _eligibleCount = catalog.Rows.Length;')
edit(rel,'        public int ExclusionCount => _excluded.Count;','        public int ExclusionCount => _excluded.Count;\n\n        public int SelectionStorageBytes => _selected.StorageBytes + _excluded.StorageBytes;')
# Center a rubber-band zoom region in the viewport. Pointer-wheel zoom remains anchored at the pointer.
p=projects/'Demo.Web.Core/MapCamera.cs'
p.write_text('''using System;

namespace IndependentDemo.Core
{
    // UI 기술과 독립적인 좌표 계산. 선택한 영역의 중심과 일반 확대의 고정점을 구분한다.
    public static class MapCamera
    {
        public static double ClampOffset(double size, double scale, double offset) =>
            Math.Max(size * (1 - scale), Math.Min(0, offset));

        public static (double Scale, double X, double Y) Zoom(double size, double scale,
            double x, double y, double multiplier, double anchorX, double anchorY, bool centerRegion)
        {
            double next = Math.Max(1, Math.Min(8, scale * multiplier));
            double targetX = centerRegion ? size / 2 : anchorX;
            double targetY = centerRegion ? size / 2 : anchorY;
            return (next,
                ClampOffset(size, next, targetX - (anchorX - x) * next / scale),
                ClampOffset(size, next, targetY - (anchorY - y) * next / scale));
        }

        public static double ClampPoint(double size, double value) => Math.Max(0, Math.Min(size, value));
    }
}
''')
rel='Demo.Web.Visualization/MapView.xaml.cs'
edit(rel,'using System.Windows.Media;','using System.Windows.Media;\nusing IndependentDemo.Core;')
edit(rel,'''                _loaded = true;
                Attach();''','''                _loaded = true;
                // 실제 View의 자동화 식별자만 부여하며 렌더링과 조작은 C#에서 수행한다.
                OpenSilver.Interop.ExecuteJavaScriptVoid(
                    "$0.setAttribute('data-mms-map', $1);$2.setAttribute('data-mms-map-viewport','');$3.setAttribute('data-mms-map-surface','');",
                    OpenSilver.Interop.GetDiv(this), $"{(IsDie ? "die" : "wafer")}:{Lot}",
                    OpenSilver.Interop.GetDiv(Viewport), OpenSilver.Interop.GetDiv(Surface));
                Attach();''')
edit(rel,'''            _start = _last = e.GetPosition(Viewport);''','''            _start = _last = ClampPoint(e.GetPosition(Viewport));''')
edit(rel,'''            else
            {
                DragBox.Visibility = Visibility.Visible;
                Canvas.SetLeft(DragBox, Math.Min(_start.X, point.X));''','''            else
            {
                point = ClampPoint(point);
                DragBox.Visibility = Visibility.Visible;
                Canvas.SetLeft(DragBox, Math.Min(_start.X, point.X));''')
edit(rel,'''            var point = e.GetPosition(Viewport);
            if (_dragZoom)
            {
                double width = Math.Abs(point.X - _start.X), height = Math.Abs(point.Y - _start.Y);
                double factor = width + height < 5 ? 1.3 : Math.Min(_size / Math.Max(15, width), _size / Math.Max(15, height));
                Zoom(factor, new Point((_start.X + point.X) / 2, (_start.Y + point.Y) / 2));
                return;
            }''','''            var point = ClampPoint(e.GetPosition(Viewport));
            if (_dragZoom)
            {
                double width = Math.Abs(point.X - _start.X), height = Math.Abs(point.Y - _start.Y);
                bool click = width + height < 5;
                double factor = click ? 1.3 : Math.Min(_size / Math.Max(15, width), _size / Math.Max(15, height));
                Zoom(factor, new Point((_start.X + point.X) / 2, (_start.Y + point.Y) / 2), !click);
                return;
            }''')
edit(rel,'        private Point ToModel(Point p)', '        private Point ClampPoint(Point p) => new Point(MapCamera.ClampPoint(_size, p.X), MapCamera.ClampPoint(_size, p.Y));\n\n        private Point ToModel(Point p)')
edit(rel,'''            double min = _size * (1 - Scale.ScaleX);
            Translation.X = Math.Max(min, Math.Min(0, Translation.X));
            Translation.Y = Math.Max(min, Math.Min(0, Translation.Y));''','''            Translation.X = MapCamera.ClampOffset(_size, Scale.ScaleX, Translation.X);
            Translation.Y = MapCamera.ClampOffset(_size, Scale.ScaleY, Translation.Y);''')
edit(rel,'''        private void Zoom(double multiplier, Point center)
        {
            double old = Scale.ScaleX, next = Math.Max(1, Math.Min(8, old * multiplier));
            Translation.X = center.X - (center.X - Translation.X) * next / old;
            Translation.Y = center.Y - (center.Y - Translation.Y) * next / old;
            Scale.ScaleX = Scale.ScaleY = next;
            ClampPan();''','''        private void Zoom(double multiplier, Point center, bool centerRegion = false)
        {
            var camera = MapCamera.Zoom(_size, Scale.ScaleX, Translation.X, Translation.Y,
                multiplier, center.X, center.Y, centerRegion);
            Translation.X = camera.X;
            Translation.Y = camera.Y;
            Scale.ScaleX = Scale.ScaleY = camera.Scale;''')
# Independent state tests plus existing 350 reference transactions and 240 ordered cases.
p=root/'verification/CoreTests/Program.cs';s=p.read_text()
a='        var sparse = new SparseWeakIndex<object>(100000);'
s=replace(s,a,'''        var membership = new AnalysisState(100000);
        Assert(membership.SelectionStorageBytes == 0, "No allocation before selection");
        membership.SelectAll(true);
        Assert(membership.SelectionCount == 100000 && membership.SelectionStorageBytes == 12504, "Bounded selection bitmap");
        Assert(membership.SelectedIds.SequenceEqual(Enumerable.Range(0, 100000)), "All IDs once");
        membership.ExcludeSelected();
        Assert(membership.SelectionCount == 0 && membership.ExclusionCount == 100000 && membership.SelectionStorageBytes == 25008, "Selection and exclusion bounded");
        membership.Restore();
        Assert(membership.ExclusionCount == 0 && membership.SelectionCount == 0, "Restore does not select");
        membership.Select(new[] { 0, 63, 64, 99999, 64, -1, 100000 }, false, _ => true);
        Assert(membership.SelectedIds.SetEquals(new[] { 0, 63, 64, 99999, 64 }), "Word boundaries and duplicate IDs");
        Assert(!membership.SelectedIds.Contains(-1) && !membership.SelectedIds.Contains(100000), "Invalid IDs");
        Assert(membership.SelectedIds.IsProperSupersetOf(new[] {63,63}) && membership.SelectedIds.IsProperSubsetOf(new[] {0,63,64,99999,100000}), "Set relationships with duplicates");
        Console.WriteLine("CORE93_BITMAP_PASS");
        var region = MapCamera.Zoom(400, 1, 0, 0, 2, 280, 240, true);
        Assert(region.Scale == 2 && region.X == -360 && region.Y == -280, "Off-center drag region centered");
        var wheel = MapCamera.Zoom(400, 1, 0, 0, 2, 280, 240, false);
        Assert(wheel.Scale == 2 && wheel.X == -280 && wheel.Y == -240, "Wheel fixed anchor");
        var cameraRandom = new Random(93);
        for (int i = 0; i < 400; i++)
        {
            double size = 200 + cameraRandom.NextDouble()*240;
            double scale = 1 + cameraRandom.NextDouble()*7;
            double x = -size*(scale-1)*cameraRandom.NextDouble(), y = -size*(scale-1)*cameraRandom.NextDouble();
            var c = MapCamera.Zoom(size,scale,x,y,0.25+cameraRandom.NextDouble()*4,size*cameraRandom.NextDouble(),size*cameraRandom.NextDouble(),i%2==0);
            Assert(c.Scale>=1 && c.Scale<=8 && c.X<=0 && c.Y<=0 && c.X>=size*(1-c.Scale)-1e-9 && c.Y>=size*(1-c.Scale)-1e-9, "Camera bounds");
        }
        Console.WriteLine("CORE93_CAMERA_PASS");
'''+a)
p.write_text(s)
p=projects/'MmsWebLab.Browser/wwwroot/index.html';p.write_text(p.read_text().replace('92-candidate','93-candidate'))
p=root/'verification/build_candidate.sh';p.write_text(replace(p.read_text(),'CANDIDATE92_BUILD_PASS','CANDIDATE93_BUILD_PASS'))
overlay=integration/'overlay.zip'
with zipfile.ZipFile(overlay) as z:data={n:z.read(n) for n in z.namelist()}
a=json.loads(data['mms/assets/architecture.json'])
for v in a.values():
    if v.get('source')!='web':continue
    for ref in v['refs']:
        if ref['file']=='Demo.Web.Core/AnalysisState.cs' and 'HashSet<int> _selected' in ref['anchor']:
            ref['anchor']='private readonly MeasurementIdSet _selected;'
        if ref['file']=='Demo.Web.Core/AnalysisState.cs' and 'HashSet<int> _excluded' in ref['anchor']:
            ref['anchor']='private readonly MeasurementIdSet _excluded;'
        lines=(projects/ref['file']).read_text().splitlines()
        if 0<ref['line']<=len(lines) and ref['anchor'] in lines[ref['line']-1]:continue
        matches=[i+1 for i,line in enumerate(lines) if ref['anchor'] in line]
        assert len(matches)==1,ref
        ref['line']=matches[0]
for key,file,anchor in [('web78-data','Demo.Web.Core/MeasurementIdSet.cs','internal sealed class MeasurementIdSet'),('web78-data','Demo.Web.Core/MapCamera.cs','public static (double Scale, double X, double Y) Zoom')]:
    lines=(projects/file).read_text().splitlines()
    a[key]['refs'].append({'file':file,'line':next(i+1 for i,line in enumerate(lines) if anchor in line),'anchor':anchor})
data['mms/assets/architecture.json']=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode()
for n in ['mms/index.html','mms/assets/portfolio.js']:
    data[n]=data[n].replace(b'92-candidate',b'93-candidate')
with zipfile.ZipFile(overlay,'w',zipfile.ZIP_DEFLATED) as z:
    for n,b in data.items():z.writestr(n,b)
p=integration/'browser.py';s=p.read_text().replace('files.count()==141','files.count()==143').replace('141 exact sources','143 exact sources').replace('INTEGRATED92_PASS','INTEGRATED93_PASS')
# Exercise actual physical pointer gestures on a native MapView. Keep selected state unchanged for pan/zoom.
a="        mark('four independent native map camera modes and zoom/reset status')"
s=replace(s,a,a+'''
        maproot=frame.locator('[data-mms-map="wafer:0"]').filter(visible=True).first
        view=maproot.locator('[data-mms-map-viewport]')
        surface=maproot.locator('[data-mms-map-surface]')
        def camera():
            return view.evaluate("""v=>{const r=v.getBoundingClientRect(),s=v.querySelector('[data-mms-map-surface]').getBoundingClientRect();return {x:s.x-r.x,y:s.y-r.y,size:r.width,scale:s.width/r.width}}""")
        def mode_pick(current,next_mode):
            maproot.get_by_text(current,exact=True).click()
            frame.locator('.opensilver-popup').filter(visible=True).get_by_text(next_mode,exact=True).filter(visible=True).last.click()
        def drag(x1,y1,x2,y2,shift=False):
            view.scroll_into_view_if_needed()
            r=view.bounding_box();assert r
            if shift:page.keyboard.down('Shift')
            try:
                page.mouse.move(r['x']+x1*r['width'],r['y']+y1*r['height'])
                page.mouse.down()
                page.mouse.move(r['x']+x2*r['width'],r['y']+y2*r['height'],steps=8)
                page.mouse.up()
            finally:
                if shift:page.keyboard.up('Shift')
            page.wait_for_timeout(150)
        mode_pick('선택','영역 확대')
        drag(.45,.35,.85,.75)
        c=camera();print('CAMERA_REGION',c,flush=True)
        assert abs(c['scale']-2.5)<.15 and abs(c['x']/c['size']+1.125)<.12 and abs(c['y']/c['size']+.875)<.12,c
        assert frame.get_by_text('100%',exact=True).filter(visible=True).count()==3
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        drag(.5,.5,.65,.6,True)
        panned=camera();assert panned['x']>c['x'] and panned['y']>c['y'] and abs(panned['scale']-c['scale'])<.01,(c,panned)
        mode_pick('영역 확대','이동')
        drag(.5,.5,.4,.4)
        moved=camera();assert moved['x']<panned['x'] and moved['y']<panned['y'],(panned,moved)
        wait(r'전체 640 / 선택 640 / 제외 0',True)
        maproot.get_by_text('맵 초기화',exact=True).click()
        mode_pick('이동','선택')
        click('전체 선택');wait(r'전체 640 / 선택 0 / 제외 0',True)
        drag(.25,.25,.75,.75)
        wait(r'전체 640 / 선택 [1-9][0-9]* / 제외 0',True)
        # Restore the preexisting regression state.
        click('전체 선택');wait(r'전체 640 / 선택 640 / 제외 0',True)
        mark('actual off-center region zoom, temporary Shift pan, independent native pan and selection')
''')
p.write_text(s)
for p in integration.glob('*.py'):
    p.write_text(p.read_text().replace('/tmp/integration92','/tmp/integration93').replace('/tmp/site92','/tmp/site93').replace('/tmp/mms92.zip','/tmp/mms93.zip').replace('HTTP92_INTEGRATED_PASS','HTTP93_INTEGRATED_PASS'))
for directory,out in [(root,Path('/tmp/mms93.zip')),(integration,Path('/tmp/integration93.zip'))]:
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(directory))
    print(out,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size,flush=True)
print('PATCH93_PASS',flush=True)
