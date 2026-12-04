using System;
using System.Collections.Generic;
using System.Threading;
using IndependentDemo.Search;

namespace IndependentDemo.Desktop
{
    // 공통 화면과 검색 상호작용은 기반 클래스에 남기고, 실제 조회 규칙만 파생 타입에 둔다.
    public sealed class LotStandardDataFinderViewModel : StandardDataFinderViewModel
    {
        public LotStandardDataFinderViewModel(
            string parentGUID,
            string field,
            IEnumerable<string> values)
            : base(parentGUID, field, values)
        {
        }

        protected override IEnumerable<StandardData> GetStandardDatas(
            string keyword,
            CancellationToken token)
        {
            return string.IsNullOrEmpty(keyword) ? AllItems : Filter(keyword, token);
        }

        private IEnumerable<StandardData> Filter(string keyword, CancellationToken token)
        {
            foreach (var item in AllItems)
            {
                token.ThrowIfCancellationRequested();

                if (item.Name.IndexOf(keyword,
                                      StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    yield return item;
                }
            }
        }

        public override string[] GetSearchDatas()
        {
            return GetCheckedConditions();
        }
    }
}
