from pathlib import Path
import sys,zipfile,json,xml.etree.ElementTree as ET
base,root,site,overlay=map(Path,sys.argv[1:5]);root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(base) as z:
    assert z.testzip() is None;z.extractall(root)
p=root/'projects';changed=[];added=[]
def edit(rel,replacements):
    f=root/rel;s=f.read_text()
    for a,b in replacements:
        assert s.count(a)==1,(rel,a,s.count(a));s=s.replace(a,b,1)
    f.write_text(s);changed.append(rel)
    if f.suffix in ('.xaml','.csproj'):ET.fromstring(s)
# INTERPOLATOR_SOURCE inserted below
rel="projects/Demo.Web.Core/SpatialFieldInterpolator.cs"
(root/rel).write_text('using System;\nusing System.Collections.Generic;\nusing System.Threading;\n\nnamespace IndependentDemo.Core\n{\n    // Normalized [-1,1] positions and aggregated CD values. The fit is prepared once per field.\n    // Exact sample values always win; degenerate/noisy data keeps the bounded IDW baseline.\n    public sealed class SpatialFieldInterpolator\n    {\n        private readonly (MapPosition Position, double Value)[] _samples;\n        private readonly double[] _residuals;\n        private readonly Plane _plane;\n        private readonly double _min, _max;\n        public bool UsesTrendCorrection { get; }\n        public double BaselineValidationRmse { get; }\n        public double TrendValidationRmse { get; }\n\n        private readonly record struct Plane(double X, double Y, double Value, double SlopeX, double SlopeY)\n        {\n            public double At(double x, double y) => Value + SlopeX * (x - X) + SlopeY * (y - Y);\n        }\n\n        public SpatialFieldInterpolator((MapPosition Position, double Value)[] samples, CancellationToken token = default)\n        {\n            ArgumentNullException.ThrowIfNull(samples);\n            token.ThrowIfCancellationRequested();\n            // Own a snapshot: neither callers nor a later selection can change the prepared field.\n            _samples = ((MapPosition Position, double Value)[])samples.Clone();\n            var unique = new HashSet<MapPosition>();\n            _min = double.PositiveInfinity; _max = double.NegativeInfinity;\n            foreach (var sample in _samples)\n            {\n                token.ThrowIfCancellationRequested();\n                if (!double.IsFinite(sample.Value) || !double.IsFinite(sample.Position.X) || !double.IsFinite(sample.Position.Y) ||\n                    Math.Abs(sample.Position.X) > 1 || Math.Abs(sample.Position.Y) > 1 || !unique.Add(sample.Position))\n                    throw new ArgumentException("Expected finite, unique, normalized aggregate samples.", nameof(samples));\n                _min = Math.Min(_min, sample.Value); _max = Math.Max(_max, sample.Value);\n            }\n            if (_samples.Length > 0 && !double.IsFinite(_max - _min))\n                throw new ArgumentException("Non-finite sample span.", nameof(samples));\n            _residuals = Array.Empty<double>();\n            BaselineValidationRmse = double.NaN; TrendValidationRmse = double.NaN;\n            // The synthetic geometry has at most 120 distinct wafer positions (16 die positions).\n            // Bound the quadratic validation cost for other clients; larger inputs retain IDW.\n            if (_samples.Length < 4 || _samples.Length > 128 || _min == _max || !TryFit(-1, out var plane)) return;\n\n            double baselineError = 0, trendError = 0;\n            for (int i = 0; i < _samples.Length; i++)\n            {\n                token.ThrowIfCancellationRequested();\n                if (!TryFit(i, out var fold)) return;\n                var query = _samples[i];\n                double weighted = 0, residual = 0, weights = 0;\n                double lo = double.PositiveInfinity, hi = double.NegativeInfinity;\n                for (int j = 0; j < _samples.Length; j++)\n                {\n                    if (i == j) continue;\n                    var other = _samples[j];\n                    double w = Weight(query.Position.X, query.Position.Y, other.Position);\n                    weights += w;\n                    // Centering the values keeps the common CD offset out of the weighted sum.\n                    weighted += w * (other.Value - fold.Value);\n                    residual += w * (other.Value - fold.At(other.Position.X, other.Position.Y));\n                    lo = Math.Min(lo, other.Value); hi = Math.Max(hi, other.Value);\n                }\n                double baseline = Math.Clamp(fold.Value + weighted / weights, lo, hi);\n                double corrected = Math.Clamp(fold.At(query.Position.X, query.Position.Y) + residual / weights, lo, hi);\n                baselineError += Square(baseline - query.Value);\n                trendError += Square(corrected - query.Value);\n            }\n            BaselineValidationRmse = Math.Sqrt(baselineError / _samples.Length);\n            TrendValidationRmse = Math.Sqrt(trendError / _samples.Length);\n            // Conservative model choice: at least 5% held-out RMSE reduction, never an in-sample score.\n            if (!double.IsFinite(TrendValidationRmse) || !(TrendValidationRmse < .95 * BaselineValidationRmse)) return;\n            _plane = plane;\n            _residuals = new double[_samples.Length];\n            for (int i = 0; i < _samples.Length; i++)\n            {\n                var sample = _samples[i];\n                _residuals[i] = sample.Value - plane.At(sample.Position.X, sample.Position.Y);\n            }\n            UsesTrendCorrection = true;\n        }\n\n        private bool TryFit(int skip, out Plane plane)\n        {\n            plane = default;\n            int count = _samples.Length - (skip >= 0 ? 1 : 0);\n            double mx = 0, my = 0, mv = 0;\n            int n = 0;\n            for (int i = 0; i < _samples.Length; i++)\n            {\n                if (i == skip) continue;\n                var p = _samples[i]; n++;\n                mx += (p.Position.X - mx) / n;\n                my += (p.Position.Y - my) / n;\n                mv += (p.Value - mv) / n;\n            }\n            if (count < 3) return false;\n            double xx = 0, xy = 0, yy = 0, xv = 0, yv = 0;\n            for (int i = 0; i < _samples.Length; i++)\n            {\n                if (i == skip) continue;\n                var p = _samples[i];\n                double x = p.Position.X - mx, y = p.Position.Y - my, v = p.Value - mv;\n                xx += x*x; xy += x*y; yy += y*y; xv += x*v; yv += y*v;\n            }\n            double trace = xx + yy, det = xx*yy - xy*xy;\n            // Normalized two-dimensional geometry, with explicit rank/conditioning guard.\n            if (!(trace > 0 && det > 1e-10 * trace * trace)) return false;\n            double bx = (xv*yy - yv*xy)/det, by = (yv*xx - xv*xy)/det;\n            if (!double.IsFinite(bx) || !double.IsFinite(by) || !double.IsFinite(mv)) return false;\n            plane = new Plane(mx, my, mv, bx, by);\n            return true;\n        }\n\n        private static double Square(double value) => value * value;\n        private static double DistanceSquared(double x, double y, MapPosition p) => Square(x-p.X)+Square(y-p.Y);\n        private static double Weight(double x, double y, MapPosition p) => 1 / Math.Max(1e-24, DistanceSquared(x,y,p));\n\n        public double Evaluate(double x, double y)\n        {\n            if (!double.IsFinite(x) || !double.IsFinite(y) || Math.Abs(x)>1 || Math.Abs(y)>1)\n                throw new ArgumentOutOfRangeException(nameof(x), "Expected a normalized finite position.");\n            if (_samples.Length == 0) return double.NaN;\n            if (_min == _max) return _min;\n            double sum = 0, weights = 0;\n            // Same O(n) evaluation as IDW; the optional residuals are precomputed.\n            double origin = _samples[0].Value;\n            for (int i = 0; i < _samples.Length; i++)\n            {\n                var sample = _samples[i];\n                double d = DistanceSquared(x,y,sample.Position);\n                if (d == 0) return sample.Value;\n                double w = 1 / Math.Max(1e-24,d);\n                weights += w;\n                sum += w * (UsesTrendCorrection ? _residuals[i] : sample.Value - origin);\n            }\n            double result = (UsesTrendCorrection ? _plane.At(x,y) : origin) + sum / weights;\n            // Do not advertise extrapolated process extremes outside the observed value range.\n            return Math.Clamp(result, _min, _max);\n        }\n    }\n}\n')
added.append(rel)
edit('projects/Demo.Web.Core/Demo.Web.Core.csproj',[('    <Compile Include="CduField.cs" />','    <Compile Include="CduField.cs" />\n    <Compile Include="SpatialFieldInterpolator.cs" />')])
edit('projects/Demo.Web.Core/CduField.cs',[
('    // 원본의 RBF/PWL 알고리즘과는 별개인 합성 IDW 구현.','    // 원본의 RBF/PWL과 별개로, 실제 집계점 보존 및 교차검증 기반 추세 보정 IDW를 사용한다.'),
('''            var samples = Aggregate(rows, die);
            var values = new float[size * size];''','''            var interpolator = new SpatialFieldInterpolator(Aggregate(rows, die));
            var values = new float[size * size];'''),
('''            await Task.Delay(1, token);
            var values = new float[size * size];''','''            await Task.Delay(1, token);
            var interpolator = new SpatialFieldInterpolator(samples, token);
            var values = new float[size * size];'''),
('''            (MapPosition Position, double Value)[] samples,
            bool die,
            int size,
            int index)''','''            SpatialFieldInterpolator interpolator,
            bool die,
            int size,
            int index)'''),
('''            if ((!die && px * px + py * py > 1) || samples.Length == 0)
            {
                return float.NaN;
            }

            double sum = 0;
            double weight = 0;
            foreach (var sample in samples)
            {
                double dx = px - sample.Position.X;
                double dy = py - sample.Position.Y;
                double distance = dx * dx + dy * dy;
                double w = 1 / Math.Max(0.000001, distance);
                sum += w * sample.Value;
                weight += w;
            }

            return (float)(sum / weight);''','''            return !die && px * px + py * py > 1 ? float.NaN : (float)interpolator.Evaluate(px, py);'''),
('''            var samples = Aggregate(PreviewRows(count, seed), false);
            return await CreateAsync(samples, false, size, token);''','''            // Preview geometry aggregates on the UI scheduler in bounded chunks too.
            var aggregates = new Dictionary<MapPosition, (double Sum, int Count)>();
            var budget = Stopwatch.StartNew();
            int processed = 0;
            foreach (var row in PreviewRows(count, seed))
            {
                Accumulate(aggregates, row, false);
                if ((++processed & 255) == 0 && budget.ElapsedMilliseconds >= 4)
                {
                    await Task.Delay(1, token);
                    budget.Restart();
                }
            }
            token.ThrowIfCancellationRequested();
            return await CreateAsync(ToSamples(aggregates), false, size, token);'''),
('''                var position = MapCoordinates.Defect(row, die);
                aggregates.TryGetValue(position, out var aggregate);
                aggregates[position] = (aggregate.Sum + row.CD, aggregate.Count + 1);
            }
            var samples''','''                Accumulate(aggregates, row, die);
            }
            return ToSamples(aggregates);
        }

        private static void Accumulate(Dictionary<MapPosition, (double Sum, int Count)> aggregates, Measurement row, bool die)
        {
            var position = MapCoordinates.Defect(row, die);
            aggregates.TryGetValue(position, out var aggregate);
            aggregates[position] = (aggregate.Sum + row.CD, aggregate.Count + 1);
        }

        private static (MapPosition Position, double Value)[] ToSamples(Dictionary<MapPosition, (double Sum, int Count)> aggregates)
        {
            var samples''')])
f=p/'Demo.Web.Core/CduField.cs';s=f.read_text();assert s.count('CalculatePixel(samples, die, size, index)')==2;f.write_text(s.replace('CalculatePixel(samples, die, size, index)','CalculatePixel(interpolator, die, size, index)'))
edit('projects/Demo.Web.Visualization/WaferMapViewModel.cs',[('UI 경로에서 IDW를 동기 실행하지 않는다.','UI 경로에서 보간 모델 준비와 필드 계산을 비동기로 수행한다.')])
edit('verification/CoreTests/Program.cs',[('        Console.WriteLine("CORE123_R7_HISTOGRAM_PASS");','''        Console.WriteLine("CORE123_R7_HISTOGRAM_PASS");
        // Analytic CD fields, independent baseline and unseen interior grid; no pixel/color oracle.
        static double LegacyIdw((MapPosition Position, double Value)[] samples, double x, double y)
        {
            double sum = 0, weights = 0;
            foreach (var p in samples)
            {
                double dx=x-p.Position.X, dy=y-p.Position.Y, w=1/Math.Max(.000001,dx*dx+dy*dy);
                sum+=w*p.Value; weights+=w;
            }
            return sum/weights;
        }
        var coordinates = Enumerable.Range(0,25).Select(i => new MapPosition((i%5-2)*.4,(i/5-2)*.4)).ToArray();
        Func<double,double,double>[] analytic = {
            (x,y)=>30+2*x-1.3*y,
            (x,y)=>30+1.4*x-.8*y+.15*(x*x+y*y),
            (x,y)=>30+Math.Exp(-9*(x*x+y*y)),
            (x,y)=>30+Math.Sin(12*x)*Math.Cos(9*y)
        };
        for (int kind=0;kind<analytic.Length;kind++)
        {
            var truth=analytic[kind];
            var measured=coordinates.Select(p=>(p,truth(p.X,p.Y))).ToArray();
            var model=new SpatialFieldInterpolator(measured);
            foreach(var p in measured) Assert(model.Evaluate(p.p.X,p.p.Y)==p.Item2,"Exact aggregated sample reproduction");
            double oldError=0,newError=0;int count=0;
            var sw=System.Diagnostics.Stopwatch.StartNew();
            for(int y=0;y<40;y++) for(int x=0;x<40;x++)
            {
                double probeX=-.775+x*.05,probeY=-.775+y*.05;
                if(probeX>.8||probeY>.8)continue;
                double expected=truth(probeX,probeY), actual=model.Evaluate(probeX,probeY);
                oldError+=Math.Pow(LegacyIdw(measured,probeX,probeY)-expected,2);
                newError+=Math.Pow(actual-expected,2);count++;
                Assert(double.IsFinite(actual)&&actual>=measured.Min(p=>p.Item2)&&actual<=measured.Max(p=>p.Item2),"Finite bounded interpolation");
            }
            double oldRmse=Math.Sqrt(oldError/count),newRmse=Math.Sqrt(newError/count);
            Console.WriteLine($"INTERPOLATION_BENCH kind={kind} n={count} trend={model.UsesTrendCorrection} old_rmse={oldRmse:R} new_rmse={newRmse:R} loo_old={model.BaselineValidationRmse:R} loo_trend={model.TrendValidationRmse:R} combined_ms={sw.Elapsed.TotalMilliseconds:F2}");
            if(kind==0) Assert(model.UsesTrendCorrection&&newRmse<1e-10&&oldRmse>.01,"Affine field reproduction");
            if(kind==1) Assert(model.UsesTrendCorrection&&newRmse<oldRmse*.4,"Smooth gradient held-out improvement");
            if(!model.UsesTrendCorrection) Assert(Math.Abs(newRmse-oldRmse)<1e-7,"Fallback preserves baseline away from samples");
        }
        var line=new SpatialFieldInterpolator(new[]{(new MapPosition(-.5,0),29.0),(new MapPosition(0,0),30.0),(new MapPosition(.5,0),31.0),(new MapPosition(.8,0),32.0)});
        Assert(!line.UsesTrendCorrection&&line.Evaluate(0,0)==30,"Rank deficient safe fallback");
        var emptyField=new SpatialFieldInterpolator(Array.Empty<(MapPosition,double)>());
        Assert(double.IsNaN(emptyField.Evaluate(0,0)),"Empty field");
        var oneField=new SpatialFieldInterpolator(new[]{(new MapPosition(0,0),31.25)});
        Assert(oneField.Evaluate(.9,.9)==31.25,"Singleton field");
        using(var cancelledField=new CancellationTokenSource())
        {
            cancelledField.Cancel();
            bool cancelled=false;
            try { await CduField.CreatePreviewAsync(100000,1,128,cancelledField.Token); }
            catch(OperationCanceledException) { cancelled=true; }
            Assert(cancelled,"Preview aggregation cancellation");
        }
        var fieldRows=Enumerable.Range(0,640).Select(id=>new Measurement(id,1)).ToArray();
        var syncField=CduField.Create(fieldRows.Where(r=>r.Lot==0),false,64);
        var asyncField=await CduField.CreatePreviewAsync(640,1,64,CancellationToken.None);
        var syncPixels=new int[64*64];var asyncPixels=new int[64*64];
        syncField.ColorizeTo(syncPixels,27,35);asyncField.ColorizeTo(asyncPixels,27,35);
        Assert(syncPixels.SequenceEqual(asyncPixels)&&syncPixels[0]==0,"Sync/async same field and wafer mask");
        Console.WriteLine("CORE123_R8_SPATIAL_FIELD_PASS");''')])
assets=site/'mms/assets';a=json.loads((assets/'architecture.json').read_text());reviews=json.loads((assets/'code-reviews.json').read_text())
for file,title,desc,anchors in [
('Demo.Web.Core/SpatialFieldInterpolator.cs','계측점 보존·교차검증 기반 공간 보간','정규화된 실제 집계점은 정확히 반환한다. 중심화한 평면 추세의 잔차 IDW를 독립 leave-one-out 검증으로 비교해 RMSE가 5% 이상 개선될 때만 채택한다. 퇴화 배치·표본 부족·검증 비용 상한에서는 기존 IDW, 관측 범위 밖의 극값은 제한한다. 원본 ALGLIB RBF/PWL과 같은 알고리즘이라는 의미가 아니다.',['public SpatialFieldInterpolator(','private bool TryFit(','public double Evaluate(']),
('Demo.Web.Core/CduField.cs','수치 필드와 색상 생성 분리','실제 위치별 집계 후 공간 보간 모델을 한 번 준비한다. 미리보기의 대용량 집계와 픽셀 계산은 취소 및 UI 양보 지점을 공유하고 색상 변경은 기존 수치 필드를 재사용한다.',['public static async Task<CduField> CreatePreviewAsync(','public static async Task<CduField> CreateAsync(','new SpatialFieldInterpolator(samples, token)','public void ColorizeTo('])]:
    key='review-'+file;reviews[file]={'title':title,'description':desc,'inspect':key};a.setdefault(key,{'source':'web'}).update(title=title,desc=desc,refs=[{'file':file,'line':1,'anchor':x} for x in anchors])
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
print('R8_PRODUCT_FILES',changed,'ADDED',added,flush=True)
