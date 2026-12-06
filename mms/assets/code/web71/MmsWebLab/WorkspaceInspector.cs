using System.Linq;
using System.Text;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    // 실제 소유자의 읽기 전용 관찰 결과만 조합한다.
    // UI가 닫히면 문자열과 구독을 버리며, 객체 목록을 복제하거나 저장하지 않는다.
    internal static class WorkspaceInspector
    {
        #region Methods
        internal static string DescribeMetrics(AnalysisWorkspaceViewModel model, CachedReportTabControl views)
        {
            var workspace = model.Workspace;
            int reports = 0;
            int subscriptions = 0;
            foreach (var entry in workspace.Items)
            {
                if (entry.Session is DeferredReportSession session && session.Report != null)
                {
                    reports++;
                    subscriptions += session.Report.MessageSubscriptionCount;
                }
            }

            return $"탭 수명 | 열린 {workspace.Items.Count} / 등록 {workspace.HeadersAdded} / 제거 {workspace.HeadersRemoved}\n" +
                $"세션 수명 | 현재 {workspace.Items.Count(entry => entry.IsRealized)} / 생성 {workspace.SessionsCreated} / " +
                $"재사용 {workspace.SelectionsReused} / 종료 성공 {workspace.SessionsClosed} / 종료 중 {workspace.ClosingCount}\n" +
                $"View 캐시 | 현재 {views.CachedViewCount} / 연결 {views.ViewsCreated} / 분리 {views.ViewsReleased}\n" +
                $"게시된 Report {reports} / 활성 Report 메시지 구독 {subscriptions}";
        }

        internal static string DescribeObjects(AnalysisWorkspaceViewModel model, CachedReportTabControl views, bool fullIdentifiers)
        {
            var text = new StringBuilder();
            AppendNode(text, "Workspace", model, fullIdentifiers);
            foreach (var entry in model.Workspace.Items)
            {
                var session = entry.Session as DeferredReportSession;
                bool active = ReferenceEquals(entry, model.Workspace.Selected);
                text.AppendLine($"  ├─ 탭 {entry.Key} | 선택={active} | View캐시={views.HasCachedView(entry.Key)}");
                if (session == null)
                {
                    text.AppendLine("      헤더만 등록됨 · 세션 및 View 미생성");
                    continue;
                }

                AppendNode(text, "      지연 세션", session, fullIdentifiers);
                var report = session.Report;
                if (report == null)
                {
                    text.AppendLine("      Report 미게시");
                    continue;
                }

                AppendNode(text, "      소유 Report", report, fullIdentifiers);
                if (!active)
                {
                    continue;
                }

                // ParentGUID는 소유 트리와 같은 개념이 아니다.
                // Report와 지연 세션의 ParentGUID는 모두 Workspace다.
                AppendNode(text, "        ├─ Wafer 모듈", report.WaferModule, fullIdentifiers);
                AppendNode(text, "        │   ├─ LOT A 맵 엔진", report.Map, fullIdentifiers);
                AppendNode(text, "        │   └─ LOT B 맵 엔진", report.MapB, fullIdentifiers);
                AppendNode(text, "        ├─ Die 모듈", report.DieModule, fullIdentifiers);
                AppendNode(text, "        │   ├─ LOT A 맵 엔진", report.DieMap, fullIdentifiers);
                AppendNode(text, "        │   └─ LOT B 맵 엔진", report.DieMapB, fullIdentifiers);
                AppendNode(text, "        ├─ Chart 모듈", report.ChartModule, fullIdentifiers);
                AppendNode(text, "        ├─ Detail 모듈", report.DetailModule, fullIdentifiers);
                AppendNode(text, "        └─ Thumbnail 모듈", report.ThumbnailModule, fullIdentifiers);
                foreach (var group in report.ThumbnailModule.OwnedGroups)
                {
                    AppendNode(text, $"            └─ Job {group.JobID}", group, fullIdentifiers);
                }

                text.AppendLine("        현재 Report 이미지 자원 | " + report.ImageStatus);
            }

            if (model.Workspace.Items.Count == 0)
            {
                text.AppendLine("  등록된 분석 탭 없음");
            }

            return text.ToString().TrimEnd();
        }

        private static void AppendNode(StringBuilder text, string label, ICurrent model, bool fullIdentifiers)
        {
            text.Append(label).Append(" | ").Append(model.GetType().Name)
                .Append(" | GUID=").Append(FormatGuid(model.CurrentGUID, fullIdentifiers));
            if (model is IParent parent)
            {
                text.Append(" | ParentGUID=").Append(FormatGuid(parent.ParentGUID, fullIdentifiers));
            }

            if (model is LifetimeViewModel lifetime)
            {
                text.Append(" | Dispose시작=").Append(lifetime.IsDisposed);
            }

            text.AppendLine();
        }
        private static string FormatGuid(string value, bool fullIdentifiers)
        {
            return fullIdentifiers || value.Length <= 8 ? value : value.Substring(0, 8);
        }
        #endregion
    }
}
