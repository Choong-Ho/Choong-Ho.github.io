using System;
using System.Collections.Generic;
using IndependentDemo.Core;

namespace IndependentDemo.Desktop
{
    public sealed class SelectionRequest
    {
        #region Constructors
        public SelectionRequest(string parent, string source, int[] ids, bool toggle, int? jobId = null, bool entireReport = false)
        {
            ParentGUID = parent;
            CurrentGUID = source;
            // 발행자가 준비한 배열을 전달받아 읽기 전용 계약으로 사용한다.
            Ids = ids;
            Toggle = toggle;
            JobId = jobId;
            EntireReport = entireReport;
        }

        public SelectionRequest(string parent, string source, MeasurementOrder order, int first, int last, bool toggle)
            : this(parent, source, Array.Empty<int>(), toggle)
        {
            Order = order;
            First = first;
            Last = last;
        }

        #endregion

        #region Properties
        public MeasurementOrder Order
        {
            get;
        }

        public int First
        {
            get;
        }

        public int Last
        {
            get;
        }

        public string ParentGUID
        {
            get;
        }

        public string CurrentGUID
        {
            get;
        }

        public IReadOnlyList<int> Ids
        {
            get;
        }

        public bool Toggle
        {
            get;
        }

        public bool EntireReport
        {
            get;
        }

        public int? JobId
        {
            get;
        }
        #endregion
    }
}
