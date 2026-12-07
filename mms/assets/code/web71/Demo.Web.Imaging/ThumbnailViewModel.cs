using System;
using System.Collections.Generic;
using System.Windows.Input;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace IndependentDemo.Imaging
{
    public sealed class ThumbnailViewModel : BaseItemViewModel
    {
        #region Fields
        private Measurement[] _defaultRows;
        private readonly MeasurementStatistics _defaultStatistics;
        private Measurement[] _rows = Array.Empty<Measurement>();
        private readonly MeasureDataProvider _provider;
        private Action<ThumbnailViewModel, MeasureDataInfo> _openOriginal;
        #endregion

        #region Properties
        public int JobID
        {
            get;
        }

        public int LotID
        {
            get;
        }

        private MeasureDataList _measureDataInfos;
        public MeasureDataList MeasureDataInfos
        {
            get => _measureDataInfos;
            private set => SetPropertyChanged(ref _measureDataInfos, value);
        }

        public IReadOnlyList<Measurement> DefaultRows => _defaultRows;

        public IReadOnlyList<Measurement> DisplayedRows => _rows;

        public int Count => _rows.Length;

        public double Average
        {
            get;
            private set;
        }

        public double Max
        {
            get;
            private set;
        }

        public double Min
        {
            get;
            private set;
        }

        public double Range => Max - Min;

        public double ThreeSigma
        {
            get;
            private set;
        }

        public int? AnchorId
        {
            get;
            set;
        }

        private int? _focusId;
        public int? FocusId
        {
            get => _focusId;
            set
            {
                if (_focusId == value)
                {
                    return;
                }

                int? previous = _focusId;
                _focusId = value;
                ResourceCleanup.RunAll(
                    () => SetKeyboardTarget(previous, false),
                    () => SetKeyboardTarget(_focusId, true),
                    () => OnPropertyChanged(nameof(FocusTarget)));
            }
        }

        public MeasureDataInfo FocusTarget
        {
            get
            {
                int index = GetPosition(_focusId);
                return index >= 0 ? _provider.Get(_rows[index]) : null;
            }
        }
        #endregion

        #region Events
        public event Action<ThumbnailViewModel, int[], bool> SelectionRequested;

        public event Action ClearRequested;
        #endregion

        #region Commands
        private ICommand _imageInputCommand;
        public ICommand ImageInputCommand => _imageInputCommand ??=
            CreateCommand<(MeasureDataInfo Item, SelectionModifiers Modifiers, int ClickCount)>(HandleImageInput);

        private ICommand _openOriginalCommand;
        public ICommand OpenOriginalCommand => _openOriginalCommand ?? (_openOriginalCommand = CreateCommand<MeasureDataInfo>(OpenOriginal));

        private ICommand _navigateCommand;
        public ICommand NavigateCommand => _navigateCommand ?? (_navigateCommand = CreateCommand<(ListNavigation Action, SelectionModifiers Modifiers, int PageSize)>(
            request => Navigate(request.Action, request.Modifiers, request.PageSize)));
        #endregion

        #region Constructors
        public ThumbnailViewModel(string parentGUID, Measurement[] rows, MeasureDataProvider provider,
            Action<ThumbnailViewModel, MeasureDataInfo> openOriginal) : base(parentGUID)
        {
            _openOriginal = openOriginal;
            _provider = provider;
            _defaultRows = rows;
            JobID = rows[0].JobID;
            LotID = rows[0].Lot + 1;
            provider.RegisterGroup(this);
            _defaultStatistics = MeasurementStatistics.Calculate(rows);
            SetMeasures(rows, _defaultStatistics);
        }
        #endregion

        #region Methods
        // 원래 정렬된 그룹에서 필요한 표시 집합만 만든다. 전체 복원과 동일 투영은 기존 배열을 재사용한다.
        public void ApplyProjection(Func<Measurement, bool> include)
        {
            var current = _rows;
            int count = 0;
            bool unchanged = true;
            foreach (var item in _defaultRows)
            {
                if (!include(item))
                {
                    continue;
                }

                if (count >= current.Length || !ReferenceEquals(current[count], item))
                {
                    unchanged = false;
                }

                count++;
            }

            if (unchanged && count == current.Length)
            {
                return;
            }

            if (count == _defaultRows.Length)
            {
                RestoreDefault();
                return;
            }

            if (count == 0)
            {
                SetMeasures(Array.Empty<Measurement>(), default);
                return;
            }

            var rows = new Measurement[count];
            int index = 0;
            var statistics = new MeasurementStatistics();
            foreach (var item in _defaultRows)
            {
                if (include(item))
                {
                    rows[index++] = item;
                    statistics.Add(item.CD);
                }
            }

            SetMeasures(rows, statistics);
        }

        public void RestoreDefault() => SetMeasures(_defaultRows, _defaultStatistics);

        private void SetMeasures(Measurement[] rows, MeasurementStatistics statistics)
        {
            if (ReferenceEquals(_rows, rows))
            {
                return;
            }

            // 새 목록과 통계의 모든 값을 먼저 확정하고 나서 통지한다.
            var items = new MeasureDataList(rows, _provider);
            int? previous = _focusId;
            _rows = rows;
            if (_focusId.HasValue && !ContainsId(_focusId.Value))
            {
                _focusId = null;
            }

            if (AnchorId.HasValue && !ContainsId(AnchorId.Value))
            {
                AnchorId = null;
            }

            _measureDataInfos = items;
            Average = statistics.Average;
            Max = statistics.Max;
            Min = statistics.Min;
            ThreeSigma = statistics.ThreeSigma;
            ResourceCleanup.RunAll(
                () =>
                {
                    if (previous != _focusId)
                    {
                        ResourceCleanup.RunAll(
                            () => SetKeyboardTarget(previous, false),
                            () => OnPropertyChanged(nameof(FocusTarget)));
                    }
                },
                () => OnPropertyChanged(nameof(MeasureDataInfos)),
                () => OnPropertyChanged(nameof(Count)),
                () => OnPropertyChanged(nameof(Average)),
                () => OnPropertyChanged(nameof(Max)),
                () => OnPropertyChanged(nameof(Min)),
                () => OnPropertyChanged(nameof(Range)),
                () => OnPropertyChanged(nameof(ThreeSigma)));
        }

        private void SetKeyboardTarget(int? id, bool value)
        {
            if (id.HasValue && _provider.TryGet(id.Value, out var item))
            {
                item.IsKeyboardTarget = value;
            }
        }

        public bool ContainsId(int id) => GetPosition(id) >= 0;

        private int GetPosition(int? id)
        {
            if (!id.HasValue)
            {
                return -1;
            }

            int low = 0;
            int high = _rows.Length - 1;
            while (low <= high)
            {
                int middle = low + (high - low) / 2;
                int candidate = _rows[middle].Id;
                if (candidate == id.Value)
                {
                    return middle;
                }

                if (candidate < id.Value)
                {
                    low = middle + 1;
                }
                else
                {
                    high = middle - 1;
                }
            }

            return -1;
        }

        // 가상화된 컨테이너가 아닌 현재 그룹의 모델 인덱스에서 선택 범위를 결정한다.
        private void Navigate(ListNavigation action, SelectionModifiers modifiers, int page)
        {
            var rows = _rows;
            if (rows.Length == 0)
            {
                return;
            }

            bool ctrl = modifiers.HasFlag(SelectionModifiers.Toggle);
            int index = GetPosition(FocusId);
            int next;
            switch (action)
            {
                case ListNavigation.SelectAll when ctrl:
                    SelectRange(0, rows.Length, false);
                    return;
                case ListNavigation.Clear:
                    Clear();
                    return;
                case ListNavigation.OpenOriginal:
                    if (index >= 0)
                    {
                        OpenOriginal(_provider.Get(rows[index]));
                    }

                    return;
                case ListNavigation.ToggleFocused when ctrl:
                    if (index >= 0)
                    {
                        Select(new[] { rows[index].Id }, true);
                    }

                    return;
                case ListNavigation.Previous:
                    next = Math.Max(0, index - 1);
                    break;
                case ListNavigation.Next:
                    next = Math.Min(rows.Length - 1, index + 1);
                    break;
                case ListNavigation.First:
                    next = 0;
                    break;
                case ListNavigation.Last:
                    next = rows.Length - 1;
                    break;
                case ListNavigation.PagePrevious:
                    next = Math.Max(0, index - page);
                    break;
                case ListNavigation.PageNext:
                    next = Math.Min(rows.Length - 1, index + page);
                    break;
                default:
                    return;
            }

            if (ctrl && !modifiers.HasFlag(SelectionModifiers.Extend))
            {
                FocusId = rows[next].Id;
            }
            else
            {
                SelectAt(next, modifiers);
            }
        }

        private void HandleImageInput((MeasureDataInfo Item, SelectionModifiers Modifiers, int ClickCount) request)
        {
            if (request.ClickCount == 2)
            {
                OpenOriginal(request.Item);
                return;
            }

            SelectAt(GetPosition(request.Item.Data.Id), request.Modifiers);
        }

        private void SelectAt(int index, SelectionModifiers modifiers)
        {
            var rows = _rows;
            if (index < 0 || index >= rows.Length)
            {
                return;
            }

            int anchor = GetPosition(AnchorId);
            int id = rows[index].Id;
            FocusId = id;
            if (modifiers.HasFlag(SelectionModifiers.Extend) && anchor >= 0)
            {
                SelectRange(Math.Min(anchor, index), Math.Abs(anchor - index) + 1, false);
            }
            else
            {
                AnchorId = id;
                Select(new[] { id }, modifiers.HasFlag(SelectionModifiers.Toggle));
            }
        }

        private void SelectRange(int start, int count, bool toggle)
        {
            var ids = new int[count];
            for (int index = 0; index < count; index++)
            {
                ids[index] = _rows[start + index].Id;
            }

            Select(ids, toggle);
        }

        public void Select(int[] ids, bool toggle) => SelectionRequested?.Invoke(this, ids, toggle);

        public void OpenOriginal(MeasureDataInfo item)
        {
            if (item != null && !item.NoImageInfo && GetPosition(item.Data.Id) >= 0)
            {
                _openOriginal?.Invoke(this, item);
            }
        }

        public void Clear() => ClearRequested?.Invoke();

        protected override void DisposeManagedObjects()
        {
            int? previous = _focusId;
            _focusId = null;
            AnchorId = null;
            _rows = Array.Empty<Measurement>();
            _measureDataInfos = null;
            _defaultRows = Array.Empty<Measurement>();
            SelectionRequested = null;
            _openOriginal = null;
            ClearRequested = null;
            ResourceCleanup.RunAll(
                () => SetKeyboardTarget(previous, false),
                () => OnPropertyChanged(nameof(FocusTarget)),
                () => OnPropertyChanged(nameof(MeasureDataInfos)));
        }
        #endregion
    }
}
