using System;
using System.Collections.Generic;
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
        private readonly HashSet<Task> _pendingSearches = new HashSet<Task>();
        #endregion

        #region Properties
        public string Field
        {
            get;
        }

        private StandardData[] _visible;

        public StandardData[] StandardDatas
        {
            get => _visible;
            private set => SetPropertyChanged(ref _visible, value);
        }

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
                StartSearch(value);
            }
        }

        protected StandardData[] AllItems => _all;
        #endregion

        #region Constructors
        protected StandardDataFinderViewModel(string parentGUID, string field, IEnumerable<string> values) : base(parentGUID)
        {
            Field = field;
            _all = values.Distinct().OrderBy(value => value).Select(value => new StandardData(value)).ToArray();
            _visible = _all;
        }
        #endregion

        #region Methods
        // 연속 검색에서 취소된 이전 작업의 결과가 최신 화면을 덮어쓰지 못하게 한다.
        private void StartSearch(string keyword)
        {
            if (IsDisposed)
            {
                return;
            }
            var task = SearchAsync(keyword);
            if (!task.IsCompleted)
            {
                _pendingSearches.Add(task);
                _ = ObserveCompletionAsync(task);
            }
        }

        private async Task ObserveCompletionAsync(Task task)
        {
            try
            {
                await task;
            }
            finally
            {
                _pendingSearches.Remove(task);
            }
        }

        public async Task CloseAsync()
        {
            try
            {
                Dispose();
            }
            finally
            {
                await Task.WhenAll(_pendingSearches.ToArray());
            }
        }

        private async Task SearchAsync(string keyword)
        {
            if (IsDisposed)
            {
                return;
            }

            _search?.Cancel();
            var current = new CancellationTokenSource();
            _search = current;
            try
            {
                await Task.Delay(100, current.Token);
                // WASM 단일 UI 실행 환경: 작은 검색 조건 집합은 지연 후 동기 필터링한다.
                var rows = GetStandardDatas(keyword, current.Token);
                var result = rows as StandardData[] ?? rows.ToArray();
                if (!IsDisposed && !current.IsCancellationRequested && ReferenceEquals(_search, current))
                {
                    StandardDatas = result;
                }
            }
            catch (OperationCanceledException) when (current.IsCancellationRequested)
            {
                // 새 검색 또는 화면 종료에 의해 정상적으로 취소된 경우이다.
            }
            catch (Exception error)
            {
                Console.Error.WriteLine(error);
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

        protected abstract IEnumerable<StandardData> GetStandardDatas(string keyword, CancellationToken token);

        public abstract string[] GetSearchDatas();

        // 검색어 없이 전체 선택된 경우에는 개별 값 목록 대신 제한 없음(null)을 전달한다.
        // 빈 배열은 선택된 값이 없다는 뜻이므로 null과 구분한다.
        protected string[] GetCheckedConditions()
        {
            if (string.IsNullOrWhiteSpace(Keyword) && _all.All(item => item.Checked))
            {
                return null;
            }

            return _all.Where(item => item.Checked && item.Name.IndexOf(Keyword ?? string.Empty, StringComparison.OrdinalIgnoreCase) >= 0).Select(item => item.Name).ToArray();
        }

        protected override void DisposeManagedObjects()
        {
            _search?.Cancel();
        }
        #endregion
    }
}
