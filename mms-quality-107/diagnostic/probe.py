from pathlib import Path
import sys
p=Path(sys.argv[1])/'projects/MmsWebLab.Browser/RuntimeDiagnostics.cs'
s=p.read_text()
needle='        [JSExport]\n        public static int RetainedRasterBytes()'
assert s.count(needle)==1
s=s.replace(needle,'''        // Separate untrimmed diagnostic only. No cache mutation, no retained target.
        // Contracts reviewed against dotnet/runtime v10.0.15 and OpenSilver 3.3.3.
        [JSExport]
        public static string RuntimeRoots107()
        {
            const System.Reflection.BindingFlags statics = System.Reflection.BindingFlags.Public |
                System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static;
            const System.Reflection.BindingFlags instances = System.Reflection.BindingFlags.Public |
                System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance;
            var result = new System.Text.StringBuilder();
            void Add(string key, long value) => result.Append(key).Append('=').Append(value).Append(';');
            void Unavailable(string section, Exception error)
            {
                result.Append(section).Append("Error=").Append(error.GetType().Name)
                    .Append(": ").Append(error.Message.Replace(';', ',').Replace('=', ':')).Append(';');
            }
            try
            {
            var jsAssembly = typeof(JSObject).Assembly;
            var contextType = jsAssembly.GetType("System.Runtime.InteropServices.JavaScript.JSProxyContext", true);
            var property = contextType.GetProperty("CurrentThreadContext", statics);
            object context = property?.GetValue(null) ??
                contextType.GetField("CurrentThreadContext", statics)?.GetValue(null) ??
                contextType.GetField("MainThreadContext", statics)?.GetValue(null) ??
                contextType.GetProperty("MainThreadContext", statics)?.GetValue(null);
            if (context == null) throw new InvalidOperationException("JSProxyContext instance unavailable");
            System.Collections.IDictionary DictionaryField(object o, string field)
            {
                var member = o.GetType().GetField(field, instances);
                if (member == null) throw new MissingFieldException(o.GetType().FullName, field);
                return (System.Collections.IDictionary)(member.GetValue(o) ??
                    throw new InvalidOperationException("Null dictionary: " + field));
            }
            var weak = DictionaryField(context, "ThreadCsOwnedObjects");
            var owned = DictionaryField(context, "ThreadJsOwnedObjects");
            var holders = DictionaryField(context, "ThreadJsOwnedHolders");
            int dead = 0;
            foreach (WeakReference<JSObject> reference in weak.Values)
                if (!reference.TryGetTarget(out _)) dead++;
            Add("dotnetCsOwnedProxies", weak.Count);
            Add("dotnetCsOwnedDead", dead);
            Add("dotnetJsOwnedManagedObjects", owned.Count);
            Add("dotnetPromiseHolders", holders.Count);
            var types = new System.Collections.Generic.Dictionary<string, int>();
            foreach (object o in owned.Keys)
            {
                string name = o.GetType().FullName;
                types.TryGetValue(name, out int count);
                types[name] = count + 1;
            }
            foreach (var entry in types)
                Add("jsOwnedType:" + entry.Key, entry.Value);

            Add("dotnetProbeAvailable", 1);
            }
            catch (Exception error) { Add("dotnetProbeAvailable", 0); Unavailable("dotnet", error); }

            // OpenSilver descriptor dictionaries can contain strongly owned component trackers.
            try
            {
            var opensilver = typeof(UIElement).Assembly;
            var prefix = "OpenSilver.Internal.ComponentModel.";
            var descriptors = new System.Collections.Generic.HashSet<object>();
            foreach (string type in new[] { "DependencyObjectProvider", "DPCustomTypeDescriptor" })
            {
                var member = opensilver.GetType(prefix + type, true).GetField("_propertyMap", statics);
                if (member == null) throw new MissingFieldException(prefix + type, "_propertyMap");
                var cache = (System.Collections.IDictionary)(member.GetValue(null) ??
                    throw new InvalidOperationException("Null property map " + type));
                Add(type + "PropertyMap", cache.Count);
                foreach (object item in cache.Values)
                    if (item != null) descriptors.Add(item);
            }
            long trackers = 0;
            foreach (object descriptor in descriptors)
            {
                var field = descriptor.GetType().GetField("_trackers", instances);
                if (field == null) throw new InvalidOperationException("Descriptor contract changed");
                if (field.GetValue(descriptor) is System.Collections.IDictionary map) trackers += map.Count;
            }
            Add("descriptorCount", descriptors.Count);
            Add("descriptorTrackers", trackers);
            Add("descriptorProbeAvailable", 1);
            }
            catch (Exception error) { Add("descriptorProbeAvailable", 0); Unavailable("descriptor", error); }
            Add("managedNoCollection", GC.GetTotalMemory(false));
            try { Add("allocatedTotal", GC.GetTotalAllocatedBytes(false)); }
            catch (Exception error) { Unavailable("allocatedTotal", error); }
            Add("collections0", GC.CollectionCount(0));
            Add("collections1", GC.CollectionCount(1));
            Add("collections2", GC.CollectionCount(2));
            try
            {
                var info = GC.GetGCMemoryInfo();
                Add("heapSizeBytes", info.HeapSizeBytes);
                Add("fragmentedBytes", info.FragmentedBytes);
                Add("committedBytes", info.TotalCommittedBytes);
            }
            catch (Exception error)
            {
                Unavailable("gcMemoryInfo", error);
                Add("heapSizeBytes", -1);
                Add("fragmentedBytes", -1);
                Add("committedBytes", -1);
            }
            return result.ToString();
        }

        [JSExport]
        public static string RuntimeIdentity107()
        {
            var assembly = typeof(JSObject).Assembly;
            const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Public |
                System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static |
                System.Reflection.BindingFlags.Instance;
            var type = assembly.GetType("System.Runtime.InteropServices.JavaScript.JSProxyContext", true);
            var result = new System.Text.StringBuilder(assembly.FullName + "|" + Environment.Version);
            var version = (System.Reflection.AssemblyInformationalVersionAttribute)
                Attribute.GetCustomAttribute(assembly, typeof(System.Reflection.AssemblyInformationalVersionAttribute));
            result.Append('|').Append(version?.InformationalVersion);
            foreach (var field in type.GetFields(flags))
                result.Append("|field:").Append(field.Name).Append(':').Append(field.FieldType.Name);
            foreach (var property in type.GetProperties(flags))
                result.Append("|property:").Append(property.Name);
            return result.ToString();
        }

        [JSExport]
        public static int RetainedRasterBytes()''')
p.write_text(s)
print('DIAGNOSTIC107_ROOTS_ONLY')
