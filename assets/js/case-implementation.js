
document.querySelectorAll('.case-implementation').forEach(detail => {
  detail.addEventListener('toggle', () => {
    window.PortfolioAnalytics?.track('project_details', {
      detail_key: detail.dataset.detailKey,
      detail_state: detail.open ? 'open' : 'close'
    });
  });
});
