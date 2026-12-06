using System;
using System.Collections.Generic;
using System.Text;

namespace IndependentDemo.Core
{
    // 진단이 명시적으로 활성화된 경우에만 실제 UI 자식의 수명을 관찰한다.
    public static class VisualLifetimeProbe
    {
        #region Fields
        private sealed class Observation
        {
            internal int Created;
            internal readonly List<WeakReference<object>> References = new List<WeakReference<object>>();
        }

        private static readonly Dictionary<string, Observation> Observations = new Dictionary<string, Observation>();
        private static bool _enabled;
        #endregion

        #region Methods
        public static void Begin()
        {
            Observations.Clear();
            _enabled = true;
        }

        public static void End()
        {
            _enabled = false;
            Observations.Clear();
        }

        public static void Track(string kind, object visual)
        {
            if (!_enabled || visual == null)
            {
                return;
            }
            if (!Observations.TryGetValue(kind, out var observation))
            {
                observation = new Observation();
                Observations.Add(kind, observation);
            }
            observation.Created++;
            if ((observation.Created & 63) == 0)
            {
                observation.References.RemoveAll(reference => !reference.TryGetTarget(out _));
            }
            observation.References.Add(new WeakReference<object>(visual));
        }

        public static string Snapshot()
        {
            var result = new StringBuilder();
            foreach (var pair in Observations)
            {
                pair.Value.References.RemoveAll(reference => !reference.TryGetTarget(out _));
                if (result.Length != 0) result.Append(';');
                result.Append(pair.Key).Append(':').Append(pair.Value.Created).Append(':').Append(pair.Value.References.Count);
            }
            return result.ToString();
        }
        #endregion
    }
}
