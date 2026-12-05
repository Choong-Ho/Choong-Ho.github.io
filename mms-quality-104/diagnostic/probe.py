from pathlib import Path
import sys
p=Path(sys.argv[1])/'projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
s=p.read_text()
needle='        [JSExport]\n        public static int RetainedRasterBytes()'
assert s.count(needle)==1
s=s.replace(needle,'''        // Diagnostic-only inspection of the pinned 3.3.3 registry.
        // Never retain the observed targets or mutate framework state.
        [JSExport]
        public static string DomRegistrationSnapshot()
        {
            const System.Reflection.BindingFlags flags =
                System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
            var domType = typeof(UIElement).Assembly.GetType("CSHTML5.Internal.INTERNAL_HtmlDomManager", true);
            var dom = (System.Collections.Generic.Dictionary<string, WeakReference<UIElement>>)
                domType.GetField("_store", flags | System.Reflection.BindingFlags.Static).GetValue(null);
            var outer = typeof(UIElement).GetProperty("OuterDiv", flags | System.Reflection.BindingFlags.Instance);
            var builder = new System.Text.StringBuilder();
            foreach (var pair in dom)
            {
                if (pair.Value.TryGetTarget(out UIElement target))
                {
                    var root = (CSHTML5.Internal.INTERNAL_HtmlDomElementReference)outer.GetValue(target);
                    builder.Append(pair.Key).Append('|').Append(target.GetType().FullName).Append('|')
                        .Append(root?.UniqueIdentifier == pair.Key ? "outer" : "inner").Append('\\n');
                }
                else builder.Append(pair.Key).Append("|dead|unknown").Append('\\n');
            }
            return builder.ToString();
        }

        [JSExport]
        public static int RetainedRasterBytes()''')
p.write_text(s)
print('DIAGNOSTIC104_PROBE_ONLY')
