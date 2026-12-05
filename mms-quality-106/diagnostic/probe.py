from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'projects/MmsWebLab/ReportLifetimeDiagnostics.cs'
s=p.read_text()
needle='        public static int RetainedRasterBytes()'
assert s.count(needle)==1
s=s.replace(needle,'''        // Diagnostic build only. Snapshots retain strings, not visual objects.
        public static string[] ProbeRegistryCaptures { get; } = new string[3];

        public static string CaptureRegistry()
        {
            const System.Reflection.BindingFlags statics =
                System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.Public |
                System.Reflection.BindingFlags.NonPublic;
            const System.Reflection.BindingFlags instances =
                System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public |
                System.Reflection.BindingFlags.NonPublic;
            var dom = (Dictionary<string, WeakReference<UIElement>>)typeof(UIElement).Assembly
                .GetType("CSHTML5.Internal.INTERNAL_HtmlDomManager", true)
                .GetField("_store", statics).GetValue(null);
            var outer = typeof(UIElement).GetProperty("OuterDiv", instances);
            var result = new StringBuilder();
            foreach (var entry in dom)
            {
                result.Append(entry.Key).Append('|');
                if (entry.Value.TryGetTarget(out UIElement target))
                {
                    var own = (CSHTML5.Internal.INTERNAL_HtmlDomElementReference)outer.GetValue(target);
                    var parent = System.Windows.Media.VisualTreeHelper.GetParent(target);
                    var grand = parent == null ? null : System.Windows.Media.VisualTreeHelper.GetParent(parent);
                    result.Append(target.GetType().FullName).Append('|')
                        .Append(own?.UniqueIdentifier == entry.Key ? "outer" : "inner").Append('|')
                        .Append(parent?.GetType().Name ?? "").Append('|')
                        .Append((grand as FrameworkElement)?.Name ?? "");
                }
                else result.Append("dead|unknown||");
                result.Append('\\n');
            }
            return result.ToString();
        }

        public static int RetainedRasterBytes()''')
p.write_text(s)
p=root/'projects/MmsWebLab/MainPage.xaml.cs';s=p.read_text()
for old,new in [('            _diagnosticView = view;','            ReportLifetimeDiagnostics.ProbeRegistryCaptures[0] = ReportLifetimeDiagnostics.CaptureRegistry();\n            _diagnosticView = view;'),('                await Task.Delay(250);','                await Task.Delay(250);\n                ReportLifetimeDiagnostics.ProbeRegistryCaptures[1] = ReportLifetimeDiagnostics.CaptureRegistry();'),('                _diagnosticView = null;','                _diagnosticView = null;\n                ReportLifetimeDiagnostics.ProbeRegistryCaptures[2] = ReportLifetimeDiagnostics.CaptureRegistry();')]:
 assert s.count(old)==1
 s=s.replace(old,new)
p.write_text(s)
p=root/'projects/MmsWebLab.Browser/RuntimeDiagnostics.cs';s=p.read_text()
needle='        [JSExport]\n        public static int RetainedRasterBytes()'
assert s.count(needle)==1
s=s.replace(needle,'''        [JSExport]
        public static string Registry106(int stage) => stage == 3
            ? ReportLifetimeDiagnostics.CaptureRegistry()
            : ReportLifetimeDiagnostics.ProbeRegistryCaptures[stage];

        [JSExport]
        public static int RetainedRasterBytes()''')
p.write_text(s)
print('PROBE106_READ_ONLY')
