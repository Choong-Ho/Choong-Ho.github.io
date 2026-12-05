from pathlib import Path
import sys
p=Path(sys.argv[1])/'projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
s=p.read_text()
needle='        [JSExport]\n        public static int RetainedRasterBytes()'
assert s.count(needle)==1
s=s.replace(needle,'''        // DIAGNOSTIC ONLY. Pinned OpenSilver 3.3.3, untrimmed runner.
        // Do not mutate private framework state or retain any inspected objects.
        [JSExport]
        public static string FrameworkRetentionSnapshot()
        {
            var assembly = typeof(System.Windows.UIElement).Assembly;
            const System.Reflection.BindingFlags statics = System.Reflection.BindingFlags.Static |
                System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
            const System.Reflection.BindingFlags instances = System.Reflection.BindingFlags.Instance |
                System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;

            var domType = assembly.GetType("CSHTML5.Internal.INTERNAL_HtmlDomManager", true);
            var dom = (System.Collections.Generic.Dictionary<string, WeakReference<System.Windows.UIElement>>)
                domType.GetField("_store", statics).GetValue(null);
            int dead = 0;
            foreach (var reference in dom.Values)
                if (!reference.TryGetTarget(out _)) dead++;
            int count = dom.Count;
            int capacity = dom.EnsureCapacity(0);

            var weakType = assembly.GetType("OpenSilver.Internal.WeakEventTable", true);
            var weak = weakType.GetField("_currentTable", statics).GetValue(null);
            int weakData = weak == null ? 0 : ((System.Collections.IDictionary)
                weakType.GetField("_dataTable", instances).GetValue(weak)).Count;
            int weakManagers = weak == null ? 0 : ((System.Collections.IDictionary)
                weakType.GetField("_managerTable", instances).GetValue(weak)).Count;

            var layoutType = assembly.GetType("System.Windows.LayoutManager", true);
            var layout = layoutType.GetProperty("Current", statics).GetValue(null);
            var events = layoutType.GetProperty("LayoutEvents", instances).GetValue(layout);
            int layoutCount = (int)events.GetType().GetProperty("Count", instances).GetValue(events);
            return $"{{\\"domCount\\":{count},\\"domDead\\":{dead},\\"domCapacity\\":{capacity}," +
                $"\\"weakData\\":{weakData},\\"weakManagers\\":{weakManagers},\\"layoutEvents\\":{layoutCount}}}";
        }

        [JSExport]
        public static int RetainedRasterBytes()''')
p.write_text(s)
print('FRAMEWORK_DIAGNOSTIC_SOURCE_ONLY',flush=True)
