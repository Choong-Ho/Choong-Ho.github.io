using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Linq;
using System.Threading.Tasks;
using System.Threading;
using IndependentDemo.Foundation;

namespace IndependentDemo.Search
{
    // 검색 조건마다 별도 화면을 만들지 않고, 공통 화면 구성 요소의 계약을 재사용한다.
    public abstract class StandardDataFinderViewModel : BaseItemViewModel
    {
        #region Fields
        private readonly StandardData[] _all;
        private CancellationTokenSource _search;
        private bool _updatingChecks;
        #endregion

        #region Properties
        public string Field { get; }

        private StandardData[] _visible;
        public StandardData[] StandardDatas
        {
            get => _visible;
            private set
            {
                SetPropertyChanged(ref _visible, value);
                NotifyCheckState();
            }
        }

        // 전체 선택은 한 CheckBox의 상태로 표현한다. 현재 조회 결과가 대상이며,
        // 화면에 실체화되지 않은 항목도 모델의 Checked 값을 직접 변경한다.
        public bool IsAll
        {
            get => _visible.Length > 0 && _visible.All(item => item.Checked);
            set => SetAll(value);
        }

        public bool HasItems => _visible.Length > 0;

        private string _keyword;
        public string Keyword
        {
            get => _keyword;
            set
            {
                if (_keyword == value)
                {
                    return;
                }

                SetPropertyChanged(ref _keyword, value);
                Search(value);
            }
        }

        protected StandardData[] AllItems => _all;
        #endregion

        #region Constructors
        protected StandardDataFinderViewModel(
            string parentGUID,
            string field,
            IEnumerable<string> values)
            : base(parentGUID)
        {
            Field = field;
            _all = values.Distinct()
                         .OrderBy(value => value)
                         .Select(value => new StandardData(value))
                         .ToArray();

            _visible = _all;

            foreach (var item in _all)
            {
                item.PropertyChanged += OnItemChecked;
            }
        }
        #endregion

        #region Methods
        private void SetAll(bool value)
        {
            if (_updatingChecks || !HasItems)
            {
                return;
            }

            _updatingChecks = true;

            try
            {
                foreach (var item in _visible)
                {
                    item.Checked = value;
                }
            }
            finally
            {
                _updatingChecks = false;
                NotifyCheckState();
            }
        }

        private void OnItemChecked(object sender, PropertyChangedEventArgs e)
        {
            if (!_updatingChecks && e.PropertyName == nameof(StandardData.Checked))
            {
                NotifyCheckState();
            }
        }

        private void NotifyCheckState()
        {
            OnPropertyChanged(nameof(IsAll));
            OnPropertyChanged(nameof(HasItems));
        }

        // 연속 검색에서 취소된 이전 작업의 결과가 최신 화면을 덮어쓰지 못하게 한다.
        private async void Search(string keyword)
        {
            _search?.Cancel();
            var current = new CancellationTokenSource();
            _search = current;

            try
            {
                await Task.Delay(100, current.Token);

                var result = await Task.Run(
                    () =>
                    {
                        var rows = GetStandardDatas(keyword, current.Token);
                        return rows as StandardData[] ?? rows.ToArray();
                    },
                    current.Token);

                if (!IsDisposed && !current.IsCancellationRequested &&
                    ReferenceEquals(_search, current))
                {
                    StandardDatas = result;
                }
            }
            catch (OperationCanceledException)
            {
                // 새 검색 또는 화면 종료에 의해 정상적으로 취소된 경우이다.
            }
            finally
            {
                if (ReferenceEquals(_search, current))
                {
                    _search = null;
                }

                current.Dispose();
            }
        }

        protected abstract IEnumerable<StandardData> GetStandardDatas(
            string keyword,
            CancellationToken token);

        public abstract string[] GetSearchDatas();

        // 검색어 없이 전체 선택된 경우에는 개별 값 목록 대신 제한 없음(null)을 전달한다.
        // 빈 배열은 선택된 값이 없다는 뜻이므로 null과 구분한다.
        protected string[] GetCheckedConditions()
        {
            if (string.IsNullOrWhiteSpace(Keyword) && _all.All(item => item.Checked))
            {
                return null;
            }

            return _all.Where(item => item.Checked &&
                            item.Name.IndexOf(Keyword ?? string.Empty,
                                              StringComparison.OrdinalIgnoreCase) >= 0)
                       .Select(item => item.Name)
                       .ToArray();
        }

        protected override void DisposeManagedObjects()
        {
            _search?.Cancel();

            foreach (var item in _all)
            {
                item.PropertyChanged -= OnItemChecked;
            }
        }
        #endregion
    }
}
