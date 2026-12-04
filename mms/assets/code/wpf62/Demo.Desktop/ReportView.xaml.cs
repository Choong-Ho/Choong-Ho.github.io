using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Controls;
using System.Windows;
using IndependentDemo.Controls;
using IndependentDemo.Core;
using IndependentDemo.Foundation;
using IndependentDemo.Visualization;

namespace IndependentDemo.Desktop
{
    public partial class ReportView : UserControl, ITabView
    {
        #region Fields
        private ReportSession _session;
        private bool _active;
        private long _renderedRevision = -1;
        private MapPanelView _dieView;
        private ChartPanelView _chartView;
        private DetailPanelView _detailView;
        private ThumbnailPanelView _thumbnailView;
        #endregion

        #region Properties
        private PlotView Chart => _chartView.Plot;

        public ReportSession Session => _session;

        public bool IsActive => _active;
        #endregion

        #region Constructors
        public ReportView()
        {
            InitializeComponent();
            DataContextChanged += OnDataContextChanged;
        }
        #endregion

        #region Methods
        private static T CreatePanel<T>(TabItemContentViewModel vm,
            ContentControl host) where T : FrameworkElement
        {
            var view = (T)Activator.CreateInstance(vm.ViewType);
            view.DataContext = vm;
            host.Content = view;
            return view;
        }


        private void OnDataContextChanged(object sender, DependencyPropertyChangedEventArgs e)
        {
            if (!(e.NewValue is ReportSession session))
            {
                return;
            }
            _session = session;
            _dieView = CreatePanel<MapPanelView>(session.DieModule, DieHost);
            _chartView = CreatePanel<ChartPanelView>(session.ChartModule, ChartHost);
            _detailView = CreatePanel<DetailPanelView>(session.DetailModule, DetailHost);
            _thumbnailView = CreatePanel<ThumbnailPanelView>(session.ThumbnailModule, ThumbnailHost);
            Map.MapModel = session.MapModule.Map;
            _dieView.Plot.MapModel = session.DieModule.Map;
            Map.ImageLoader = _dieView.Plot.ImageLoader = session.GetMapThumbnail;
        }

        public void Activate()
        {
            if (_active) return;
            if (_session == null) throw new ObjectDisposedException(nameof(ReportView));
            _active = true;
            _detailView.Grid.IsInputActive = true;
            _session.MapModule.Changed += RefreshMap;
            _session.DieModule.Changed += RefreshDie;
            _session.ChartModule.Changed += RefreshChart;
            _session.ThumbnailModule.Changed += RefreshImages;
            _session.DetailModule.Changed += RefreshSummary;
            if (_renderedRevision != _session.Revision) Refresh();
            else RefreshMetrics();
        }

        public void Deactivate()
        {
            if (!_active) return;
            _active = false;
            _detailView.Grid.IsInputActive = false;
            _session.MapModule.Changed -= RefreshMap;
            _session.DieModule.Changed -= RefreshDie;
            _session.ChartModule.Changed -= RefreshChart;
            _session.ThumbnailModule.Changed -= RefreshImages;
            _session.DetailModule.Changed -= RefreshSummary;
            _session.CloseOriginal();
        }

        public void Dispose()
        {
            try
            {
                Deactivate();
            }
            finally
            {
                try
                {
                    if (_thumbnailView != null)
                    {
                        _thumbnailView.DataContext = null;
                    }
                    Map.SetData(null);
                    Map.MapModel = null;
                    Map.ImageLoader = null;
                    if (_dieView != null)
                    {
                        _dieView.Plot.SetData(null);
                        _dieView.Plot.MapModel = null;
                        _dieView.Plot.ImageLoader = null;
                    }
                    if (_chartView != null) Chart.SetData(null);
                    if (_detailView != null)
                    {
                        _detailView.DataContext = null;
                    }
                }
                finally
                {
                    DataContextChanged -= OnDataContextChanged;
                    DieHost.Content = ChartHost.Content = DetailHost.Content = ThumbnailHost.Content = null;
                    _session = null;
                    DataContext = null;
                }
            }
        }

        private void Refresh()
        {
            RefreshMap();
            RefreshDie();
            RefreshChart();
            RefreshImages();
            RefreshSummary();
        }

        private void RefreshMap()
        {
            if (_active) Map.SetData(_session.State);
        }

        private void RefreshDie()
        {
            if (_active) _dieView.Plot.SetData(_session.State);
        }

        private void RefreshChart()
        {
            if (_active) Chart.SetData(_session.State);
        }

        private void RefreshImages()
        {
            if (!_active) return;
            // ItemsSource와 그룹 객체는 모델이 소유한다. 외부 선택으로 나타난 첫 그룹을 보인다.
            var first = _session.ThumbnailModule.Thumbnails.FirstOrDefault();
            if (first != null && !_thumbnailView.IsKeyboardFocusWithin)
            {
                _thumbnailView.ScrollIntoView(first);
            }
        }

        private void RefreshSummary()
        {
            if (!_active) return;
            var state = _session.State;
            var rows = _session.DetailSnapshot;
            _detailView.Grid.IsApplyingSelection = true;
            try
            {
                var grid = _detailView.Grid;
                // 기존 선택의 식별자를 집합으로 만들어 반복적인 선형 탐색을 피한다.
                HashSet<int> selectedIds = null;
                for (int i = grid.SelectedItems.Count - 1; i >= 0; i--)
                {
                    var row = (Measurement)grid.SelectedItems[i];
                    if (!state.IsSelected(row.Id))
                    {
                        grid.SelectedItems.RemoveAt(i);
                    }
                    else
                    {
                        (selectedIds ?? (selectedIds = new HashSet<int>())).Add(row.Id);
                    }
                }

                foreach (var id in state.SelectedIds)
                {
                    if (id >= 0 && id < rows.Length && (selectedIds == null || !selectedIds.Contains(id)))
                    {
                        grid.SelectedItems.Add(rows[id]);
                    }
                }
            }
            finally
            {
                _detailView.Grid.IsApplyingSelection = false;
            }
            _session.DetailModule.RefreshSummary();
            _renderedRevision = _session.Revision;
            RefreshMetrics();
        }

        internal void RefreshMetrics()
        {
            if (!_active || _session == null) return;
            var requests = $"썸네일: {_session.ThumbnailRequests:N0}회 요청 / {_session.ThumbnailBytes:N0} bytes";
            var cache = $"캐시 적중 {_session.ThumbnailHits:N0}회 / 캐시 {_session.ThumbnailCacheCount:N0}개";

            Metrics.Text = $"{requests} / {cache} | 원본 요청 {_session.Requests:N0}회";
        }
        #endregion
    }
}
