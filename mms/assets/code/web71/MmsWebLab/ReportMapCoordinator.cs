using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;
using IndependentDemo.Desktop;

namespace MmsWebLab
{
    // Report의 맵/차트 데이터 범위와 입력 변환을 관리한다. View나 창을 생성하지 않는다.
    internal sealed class ReportMapCoordinator : IDisposable
    {
        #region Fields
        private readonly AnalysisState _state;
        private readonly MeasureWaferMapViewModel _waferModule;
        private readonly MeasureDieMapViewModel _dieModule;
        private readonly GroupingLineChartViewModel _chartModule;
        private (int? Lot, int Exclusion)? _waferKey;
        private (int? Lot, int Die, int Exclusion)? _dieKey;
        private (int? Lot, int? Die, int Exclusion)? _chartKey;
        private readonly ReportRefreshOwner _lifecycle;
        private bool _selectionDirty;
        private bool _wide;
        #endregion
        #region Properties
        public bool IsReady => _lifecycle.IsReady;

        public bool HasFailed => _lifecycle.HasFailed;

        public string Status => HasFailed ? "분석 갱신 실패 · 다시 분석" : _lifecycle.IsDirty ? "분석 갱신 중" : "분석 갱신 완료";

        private WaferMapViewModel Map => _waferModule.Map;

        private WaferMapViewModel MapB => _waferModule.MapB;

        private WaferMapViewModel DieMap => _dieModule.Map;

        private WaferMapViewModel DieMapB => _dieModule.MapB;
        #endregion
        #region Constructors
        public ReportMapCoordinator(AnalysisState state, MeasureWaferMapViewModel wafer,
            MeasureDieMapViewModel die, GroupingLineChartViewModel chart, Action notify)
        {
            _state = state;
            _waferModule = wafer;
            _dieModule = die;
            _chartModule = chart;
            _lifecycle = new ReportRefreshOwner(
                token => PrepareAndCommitAsync(_state.CaptureScope(), token),
                notify, Console.Error.WriteLine);
        }
        #endregion
        #region Methods
        public void ApplyChange(SelectionDelta delta)
        {
            if (_lifecycle.IsClosed) return;

            if (delta.FilterChanged || delta.ExclusionsChanged)
            {
                _selectionDirty |= delta.HasSelectionChanges;
                _lifecycle.Invalidate();
            }
            else if (delta.HasSelectionChanges)
            {
                if (!IsReady)
                {
                    _selectionDirty = true;
                    return;
                }

                try
                {
                    ResourceCleanup.RunAll(
                        () => Map.ApplySelection(delta),
                        () => MapB.ApplySelection(delta),
                        () => DieMap.ApplySelection(delta),
                        () => DieMapB.ApplySelection(delta),
                        () => _chartModule.ApplySelection(delta));
                }
                catch (Exception error)
                {
                    // Any partial incremental commit is repaired from the
                    // authoritative selection on explicit retry.
                    _selectionDirty = true;
                    _lifecycle.Fail(error);
                }
            }
        }

        public Task BuildInitialAsync(CancellationToken token) => PrepareAndCommitAsync(_state.CaptureScope(), token);

        public void SetActive(bool active) => _lifecycle.SetActive(active);

        public void Retry() => _lifecycle.Retry();

        // 네 맵에 독립적으로 적용한다. 앞선 맵의 알림 실패가 뒤의 맵을 막지 않는다.
        public void ApplyPresentation(Action<WaferMapViewModel> apply)
        {
            if (_lifecycle.IsClosed)
            {
                return;
            }

            ResourceCleanup.RunAll(
                () => apply(Map),
                () => apply(MapB),
                () => apply(DieMap),
                () => apply(DieMapB));
        }

        public void ChangeRange()
        {
            if (_lifecycle.IsClosed)
            {
                return;
            }

            _wide = !_wide;
            ApplyPresentation(map => map.Colorize(_wide ? 25 : 27, _wide ? 37 : 34));
        }

        // 준비는 순수 데이터 계산만 수행한다. 최신 요청의 결과만 한 UI 호출에서 게시한다.
        private async Task PrepareAndCommitAsync(AnalysisScopeSnapshot scope, CancellationToken token)
        {
            var waferKey = (scope.Lot, scope.ExclusionVersion);
            var dieKey = (scope.Lot, scope.Die ?? 0, scope.ExclusionVersion);
            var chartKey = (scope.Lot, scope.Die, scope.ExclusionVersion);
            bool updateWafer = _waferKey != waferKey;
            bool updateDie = _dieKey != dieKey;
            bool updateChart = _chartKey != chartKey;
            WaferMapViewModel.PreparedMap wafer = null, waferB = null, die = null, dieB = null;
            DistributionPlot.PreparedPlot chart = null;
            if (updateWafer)
            {
                wafer = await WaferMapViewModel.PrepareAsync(scope.MapRows(0, null), false, token);
                waferB = await WaferMapViewModel.PrepareAsync(scope.MapRows(1, null), false, token);
            }

            if (updateDie)
            {
                die = await WaferMapViewModel.PrepareAsync(scope.MapRows(0, dieKey.Item2), true, token);
                dieB = await WaferMapViewModel.PrepareAsync(scope.MapRows(1, dieKey.Item2), true, token);
            }

            if (updateChart)
            {
                chart = await DistributionPlot.PrepareAsync(scope.ChartRows, scope.EligibleCount, token);
            }

            token.ThrowIfCancellationRequested();
            if (_lifecycle.IsClosed)
            {
                return;
            }

            var selected = _state.SelectedIds;
            if (updateWafer)
            {
                Map.CommitPrepared(wafer, false, selected);
                MapB.CommitPrepared(waferB, false, selected);
                _waferKey = waferKey;
            }
            else if (_selectionDirty)
            {
                Map.RefreshSelection(selected);
                MapB.RefreshSelection(selected);
            }

            if (updateDie)
            {
                DieMap.CommitPrepared(die, true, selected);
                DieMapB.CommitPrepared(dieB, true, selected);
                _dieKey = dieKey;
            }
            else if (_selectionDirty)
            {
                DieMap.RefreshSelection(selected);
                DieMapB.RefreshSelection(selected);
            }

            if (updateChart)
            {
                _chartModule.Plot.CommitPrepared(chart, selected);
                _chartKey = chartKey;
            }
            else if (_selectionDirty)
            {
                _chartModule.RenderSelection(selected);
            }

            _selectionDirty = false;
        }

        public Task CloseAsync() => _lifecycle.CloseAsync();

        public void Dispose() => _lifecycle.Stop();

        private WaferMapViewModel GetMap(bool die, int lot) => die ? (lot == 0 ? DieMap : DieMapB) : (lot == 0 ? Map : MapB);

        public void SelectMap(double x, double y, bool die, int lot, bool toggle)
        {
            if (!IsReady || _lifecycle.IsClosed)
            {
                return;
            }

            var map = GetMap(die, lot);
            if (!map.ShowDefects)
            {
                var region = MapHitTest.FindRegion(map.Regions, map.CellSize, x, y);
                if (region != null)
                {
                    SelectHits(region.Defects.SelectMany(sample => sample.Ids).ToArray(), die, toggle);
                }

                return;
            }

            var nearest = MapHitTest.FindNearestSample(map.Samples, x, y);

            if (nearest != null)
            {
                SelectHits(nearest.Ids, die, toggle);
            }
        }

        public void SelectRegion(double left, double top, double right, double bottom, bool die, int lot, bool toggle)
        {
            if (!IsReady || _lifecycle.IsClosed)
            {
                return;
            }

            var map = GetMap(die, lot);
            double half = map.CellSize / 2;
            IEnumerable<MapSample> hits;
            if (map.ShowDefects)
            {
                hits = map.Samples.Where(hit => hit.Position.X >= left && hit.Position.X <= right
                    && hit.Position.Y >= top && hit.Position.Y <= bottom);
            }
            else
            {
                hits = map.Regions.Where(region => region.Position.X + half >= left && region.Position.X - half <= right
                    && region.Position.Y + half >= top && region.Position.Y - half <= bottom)
                    .SelectMany(region => region.Defects);
            }

            var ids = hits.SelectMany(hit => hit.Ids).ToArray();
            SelectHits(ids, die, toggle);
        }

        private void SelectHits(int[] ids, bool die, bool toggle)
        {
            if (die)
            {
                _dieModule.Select(ids, toggle);
            }
            else
            {
                _waferModule.Select(ids, toggle);
            }
        }

        public void RequestOriginalImage(double x, double y, int lot)
        {
            if (!IsReady || _lifecycle.IsClosed)
            {
                return;
            }

            var map = GetMap(false, lot);
            var region = MapHitTest.FindRegion(map.Regions, map.CellSize, x, y);
            if (region == null)
            {
                return;
            }

            // 합성 맵의 구획은 여러 계측값을 집계한다. 실제 이미지가 있는 첫 샘플을 사용한다.
            foreach (var sample in region.Defects)
            {
                foreach (int id in sample.Ids)
                {
                    var row = _state.DetailRows[id];
                    if (!row.NoImageInfo)
                    {
                        _waferModule.RequestOriginalImage(row);
                        return;
                    }
                }
            }
        }

        public int? FindDie(double x, double y, int lot)
        {
            if (!IsReady || _lifecycle.IsClosed)
            {
                return null;
            }

            var nearest = MapHitTest.FindNearestRegion(GetMap(false, lot).Regions, x, y);

            return nearest == null ? null : nearest.Defects[0].First.Die;
        }
        #endregion
    }
}
