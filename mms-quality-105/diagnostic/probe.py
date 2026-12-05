from pathlib import Path
import sys
p=Path(sys.argv[1])/'projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
s=p.read_text()
needle='        [JSExport]\n        public static int RetainedRasterBytes()'
assert s.count(needle)==1
s=s.replace(needle,'''        // Read-only diagnostic for the exact 3.3.3 runtime. No application roots are retained.
        [JSExport]
        public static string Registry105()
        {
            const System.Reflection.BindingFlags statics = System.Reflection.BindingFlags.Static |
                System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
            const System.Reflection.BindingFlags instances = System.Reflection.BindingFlags.Instance |
                System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
            var assembly = typeof(UIElement).Assembly;
            Type TypeOf(string name) => assembly.GetType(name, true);
            object Field(object owner, string name) => owner.GetType().GetField(name, instances).GetValue(owner);
            int Count(object o) => (int)o.GetType().GetProperty("Count", instances).GetValue(o);
            var result = new System.Text.StringBuilder();
            void Add(string key, long value) => result.Append(key).Append('=').Append(value).Append(';');
            var dom = (System.Collections.Generic.Dictionary<string, WeakReference<UIElement>>)
                TypeOf("CSHTML5.Internal.INTERNAL_HtmlDomManager").GetField("_store", statics).GetValue(null);
            int dead = 0;
            foreach (var reference in dom.Values)
                if (!reference.TryGetTarget(out _)) dead++;
            Add("domCount", dom.Count);
            Add("domDead", dead);
            var holder = TypeOf("OpenSilver.Internal.JSObjectReferenceHolder").GetProperty("Instance", statics).GetValue(null);
            Add("jsTrackingInterval", OpenSilver.Interop.DumpAllJavascriptObjectsEveryMs);
            Add("jsObjects", Count(Field(holder, "_objects")));
            Add("jsAdded", Count(Field(holder, "_added")));
            Add("jsRemoved", Count(Field(holder, "_removed")));
            var callbackStore = TypeOf("CSHTML5.Internal.JavaScriptCallback").GetField("_store", statics).GetValue(null);
            var callbacks = (System.Collections.IDictionary)Field(callbackStore, "_items");
            Add("callbacks", callbacks.Count);
            var callsStore = typeof(OpenSilver.Interop).GetField("_javascriptCallsStore", statics).GetValue(null);
            var calls = (System.Collections.IDictionary)Field(callsStore, "_items");
            long characters = 0;
            foreach (string js in calls.Values) characters += js.Length;
            Add("scriptCalls", calls.Count);
            Add("scriptCharacters", characters);
            var engine = TypeOf("OpenSilver.Internal.Data.DataBindEngine").GetProperty("CurrentDataBindEngine", statics).GetValue(null);
            var manager = (System.Collections.IDictionary)Field(engine, "_viewManager");
            Add("viewRecords", manager.Count);
            Add("inactiveTables", Count(Field(manager, "_inactiveViewTables")));
            Add("bindPending", Count(Field(engine, "_crossThreadQueue")));
            Add("bindCleanupRequests", (int)Field(engine, "_cleanupRequests"));
            int deadCollections = 0;
            foreach (object key in manager.Keys)
                if (key.GetType().GetProperty("Target", instances).GetValue(key) == null) deadCollections++;
            Add("deadCollections", deadCollections);
            var runtime = typeof(OpenSilver.Interop).GetProperty("JavaScriptRuntime", statics).GetValue(null);
            Add("interopBuffer", ((byte[])Field(runtime, "_buffer")).Length);
            var builder = typeof(OpenSilver.Interop).GetField("_buffer", statics).GetValue(null);
            Add("interopCharBuffer", ((char[])builder.GetType().GetProperty("Buffer", instances).GetValue(builder)).Length);
            return result.ToString();
        }

        [JSExport]
        public static int RetainedRasterBytes()''')
p.write_text(s)
print('DIAGNOSTIC105_PROBE_ONLY')
