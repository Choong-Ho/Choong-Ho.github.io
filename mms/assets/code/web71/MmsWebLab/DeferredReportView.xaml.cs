using System;
using System.Collections.Generic;
using System.ComponentModel;
using IndependentDemo.Core;
using System.Windows;
using System.Windows.Controls;

namespace MmsWebLab
{
    // View의 실체화만 담당한다. 세션 생성과 Dispose는 탭 소유자가 처리한다.
    public partial class DeferredReportView : UserControl
    {
        #region Fields
        private DeferredReportSession _session;
        private ReportSession _displayed;
        private bool _refreshing;
        private bool _refreshPending;
        #endregion

        #region Constructors
        public DeferredReportView()
        {
            InitializeComponent();
            ReportLifetimeDiagnostics.Track("DeferredView", this);
            DataContextChanged += (sender, args) => OnDataContextChanged();
        }
        #endregion

        #region Methods
        private void OnDataContextChanged()
        {
            if (_session != null)
            {
                _session.PropertyChanged -= OnSessionChanged;
            }
            _session = DataContext as DeferredReportSession;
            if (_session != null)
            {
                _session.PropertyChanged += OnSessionChanged;
            }
            Refresh();
        }

        private void OnSessionChanged(object sender, PropertyChangedEventArgs args)
        {
            if (args.PropertyName == nameof(DeferredReportSession.Report))
            {
                Refresh();
            }
        }

        private void Refresh()
        {
            _refreshPending = true;
            if (_refreshing)
            {
                return;
            }

            _refreshing = true;
            List<Exception> errors = null;
            try
            {
                while (_refreshPending)
                {
                    _refreshPending = false;
                    try
                    {
                        RefreshCore();
                    }
                    catch (Exception error)
                    {
                        (errors ??= new List<Exception>()).Add(error);
                    }
                }
            }
            finally
            {
                _refreshing = false;
            }

            ResourceCleanup.RethrowFailures(errors);
        }

        private void RefreshCore()
        {
            var report = _session?.Report;
            if (ReferenceEquals(_displayed, report) &&
                (report != null || ReportHost.Content == null))
            {
                return;
            }

            _displayed = null;
            var previous = ReportHost.Content as FrameworkElement;
            ResourceCleanup.RunAll(
                () => { if (previous != null) previous.DataContext = null; },
                () => ReportHost.Content = null,
                () =>
                {
                    if (report == null || !ReferenceEquals(report, _session?.Report))
                    {
                        return;
                    }

                    if (ReportHost.Content != null)
                    {
                        throw new InvalidOperationException("Previous Report view was not detached.");
                    }

                    FrameworkElement view = null;
                    try
                    {
                        view = new ReportView();
                        view.DataContext = report;
                        ReportHost.Content = view;
                        _displayed = report;
                    }
                    catch (Exception creation)
                    {
                        ResourceCleanup.RunAll(
                            () => { if (view != null) view.DataContext = null; },
                            () => ReportHost.Content = null,
                            () => System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(creation).Throw());
                    }
                },
                () => Status.Visibility = _displayed == null ? Visibility.Visible : Visibility.Collapsed);
        }
        #endregion
    }
}
