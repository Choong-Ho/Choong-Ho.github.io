using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Input;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace IndependentDemo.Imaging
{
    public sealed class ThumbnailViewModel : BaseItemViewModel
    {
#region Fields
        private MeasureDataInfo[] _defaultMeasureDataInfos;
        private Dictionary<int, MeasureDataInfo> _byId;
#endregion
#region Properties
        public int JobID { get; }

        public int LotID { get; }

        private MeasureDataInfo[] _measureDataInfos = Array.Empty<MeasureDataInfo>();
        public MeasureDataInfo[] MeasureDataInfos { get => _measureDataInfos; private set => SetPropertyChanged(ref _measureDataInfos, value); }

        public int Count => MeasureDataInfos.Length;

        public double Average { get; private set; }

        public double Max { get; private set; }

        public double Min { get; private set; }

        public double Range => Max - Min;

        public double ThreeSigma { get; private set; }

        public int? AnchorId { get; set; }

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

                if (_focusId.HasValue && _byId.TryGetValue(_focusId.Value, out var previous))
                {
                    previous.IsKeyboardTarget = false;
                }

                _focusId = value;
                if (value.HasValue && _byId.TryGetValue(value.Value, out var current))
                {
                    current.IsKeyboardTarget = true;
                }

                OnPropertyChanged(nameof(FocusTarget));
            }
        }

        public MeasureDataInfo FocusTarget => _focusId.HasValue && _byId.TryGetValue(_focusId.Value, out var item) ? item : null;
#endregion
#region Events
        public event Action<ThumbnailViewModel, int[], bool> SelectionRequested;

        public event Action<Measurement> OriginalRequested;

        public event Action ClearRequested;
#endregion
#region Commands
        private ICommand _imageInputCommand;
        public ICommand ImageInputCommand => _imageInputCommand ??= CreateCommand<(MeasureDataInfo Item, ModifierKeys Modifiers, int ClickCount)>(HandleImageInput);

        private ICommand _selectItemCommand;
        public ICommand SelectItemCommand => _selectItemCommand ?? (_selectItemCommand = CreateCommand<(MeasureDataInfo Item, ModifierKeys Modifiers)>(request => SelectAt(Array.IndexOf(MeasureDataInfos, request.Item), request.Modifiers), onError: OnInputFailed));

        private ICommand _openOriginalCommand;
        public ICommand OpenOriginalCommand => _openOriginalCommand ?? (_openOriginalCommand = CreateCommand<MeasureDataInfo>(OpenOriginal, onError: OnInputFailed));

        private ICommand _navigateCommand;
        public ICommand NavigateCommand => _navigateCommand ?? (_navigateCommand = CreateCommand<(Key Key, ModifierKeys Modifiers, int PageSize)>(request => Navigate(request.Key, request.Modifiers, request.PageSize), onError: OnInputFailed));
#endregion
#region Constructors
        public ThumbnailViewModel(string parentGUID, IEnumerable<MeasureDataInfo> rows) : base(parentGUID)
        {
            _defaultMeasureDataInfos = rows.OrderBy(item => item.JobID).ThenBy(item => item.Seq).ToArray();
            _byId = _defaultMeasureDataInfos.ToDictionary(item => item.Data.Id);
            foreach (var item in _defaultMeasureDataInfos)
            {
                item.Owner = this;
            }

            var first = _defaultMeasureDataInfos.First();
            JobID = first.JobID;
            LotID = first.Data.Lot + 1;
            SetMeasures(_defaultMeasureDataInfos);
        }
#endregion
#region Methods
        // 원래 정렬된 그룹에서 필요한 표시 집합만 만든다. 전체 복원과 동일 투영은 기존 배열을 재사용한다.
        public void ApplyProjection(Func<MeasureDataInfo, bool> include)
        {
            var current = MeasureDataInfos;
            int count = 0;
            bool unchanged = true;
            foreach (var item in _defaultMeasureDataInfos)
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

            if (count == _defaultMeasureDataInfos.Length)
            {
                SetMeasures(_defaultMeasureDataInfos);
                return;
            }

            var rows = count == 0 ? Array.Empty<MeasureDataInfo>() : new MeasureDataInfo[count];
            int index = 0;
            foreach (var item in _defaultMeasureDataInfos)
            {
                if (include(item))
                {
                    rows[index++] = item;
                }
            }

            SetMeasures(rows);
        }

        public void SetMeasures(MeasureDataInfo[] rows)
        {
            if (ReferenceEquals(MeasureDataInfos, rows))
            {
                return;
            }

            MeasureDataInfos = rows;
            if (FocusId.HasValue && !ContainsId(rows, FocusId.Value))
            {
                FocusId = null;
            }

            if (AnchorId.HasValue && !ContainsId(rows, AnchorId.Value))
            {
                AnchorId = null;
            }

            // 통계는 현재 그룹의 유효한 표시 모델만 사용한다. 이미지 조회를 유발하지 않는다.
            double mean = 0;
            double sumSquares = 0;
            double maximum = rows.Length == 0 ? 0 : rows[0].CDValue;
            double minimum = maximum;
            // Welford 누적 계산으로 평균과 분산을 한 번의 순회에서 구한다.
            for (int i = 0; i < rows.Length; i++)
            {
                double value = rows[i].CDValue;
                double delta = value - mean;
                mean += delta / (i + 1);
                sumSquares += delta * (value - mean);
                maximum = Math.Max(maximum, value);
                minimum = Math.Min(minimum, value);
            }

            Average = mean;
            Max = maximum;
            Min = minimum;
            ThreeSigma = rows.Length == 0 ? 0 : 3 * Math.Sqrt(Math.Max(0, sumSquares / rows.Length));
            OnPropertyChanged(nameof(Count));
            OnPropertyChanged(nameof(Average));
            OnPropertyChanged(nameof(Max));
            OnPropertyChanged(nameof(Min));
            OnPropertyChanged(nameof(Range));
            OnPropertyChanged(nameof(ThreeSigma));
        }

        private bool ContainsId(MeasureDataInfo[] rows, int id)
        {
            return _byId.TryGetValue(id, out var item) && Array.IndexOf(rows, item) >= 0;
        }

        private void OnInputFailed(Exception error) => System.Diagnostics.Debug.WriteLine(error);

        // 가상화된 컨테이너가 아닌 현재 그룹의 모델 인덱스에서 선택 범위를 결정한다.
        private void Navigate(Key key, ModifierKeys modifiers, int page)
        {
            var rows = MeasureDataInfos;
            if (rows.Length == 0)
            {
                return;
            }

            bool ctrl = modifiers.HasFlag(ModifierKeys.Control);
            int index = Array.FindIndex(rows, item => item.Data.Id == FocusId);
            int next;
            switch (key)
            {
                case Key.A when ctrl:
                    SelectRange(0, rows.Length, false);
                    return;
                case Key.Escape:
                    Clear();
                    return;
                case Key.Enter:
                    if (index >= 0)
                    {
                        OpenOriginal(rows[index]);
                    }

                    return;
                case Key.Space when ctrl:
                    if (index >= 0)
                    {
                        Select(new[] { rows[index].Data.Id }, true);
                    }

                    return;
                case Key.Left:
                    next = Math.Max(0, index - 1);
                    break;
                case Key.Right:
                    next = Math.Min(rows.Length - 1, index + 1);
                    break;
                case Key.Home:
                    next = 0;
                    break;
                case Key.End:
                    next = rows.Length - 1;
                    break;
                case Key.PageUp:
                    next = Math.Max(0, index - page);
                    break;
                case Key.PageDown:
                    next = Math.Min(rows.Length - 1, index + page);
                    break;
                default:
                    return;
            }

            if (ctrl && !modifiers.HasFlag(ModifierKeys.Shift))
            {
                FocusId = rows[next].Data.Id;
            }
            else
            {
                SelectAt(next, modifiers);
            }
        }

        private void HandleImageInput((MeasureDataInfo Item, ModifierKeys Modifiers, int ClickCount) request)
        {
            if (request.ClickCount == 2)
            {
                OpenOriginal(request.Item);
                return;
            }

            SelectAt(Array.IndexOf(MeasureDataInfos, request.Item), request.Modifiers);
        }

        private void SelectAt(int index, ModifierKeys modifiers)
        {
            var rows = MeasureDataInfos;
            if (index < 0 || index >= rows.Length)
            {
                return;
            }

            int anchor = Array.FindIndex(rows, item => item.Data.Id == AnchorId);
            int id = rows[index].Data.Id;
            FocusId = id;
            if (modifiers.HasFlag(ModifierKeys.Shift) && anchor >= 0)
            {
                SelectRange(Math.Min(anchor, index), Math.Abs(anchor - index) + 1, false);
            }
            else
            {
                AnchorId = id;
                Select(new[] { id }, modifiers.HasFlag(ModifierKeys.Control));
            }
        }

        private void SelectRange(int start, int count, bool toggle)
        {
            var ids = new int[count];
            for (int index = 0; index < count; index++)
            {
                ids[index] = MeasureDataInfos[start + index].Data.Id;
            }

            Select(ids, toggle);
        }

        public void Select(int[] ids, bool toggle) => SelectionRequested?.Invoke(this, ids, toggle);

        public void OpenOriginal(MeasureDataInfo item)
        {
            if (item != null && !item.NoImageInfo && Array.IndexOf(MeasureDataInfos, item) >= 0)
            {
                OriginalRequested?.Invoke(item.Data);
            }
        }

        public void Clear() => ClearRequested?.Invoke();

        protected override void DisposeManagedObjects()
        {
            FocusId = null;
            MeasureDataInfos = Array.Empty<MeasureDataInfo>();
            _defaultMeasureDataInfos = Array.Empty<MeasureDataInfo>();
            _byId.Clear();
            SelectionRequested = null;
            OriginalRequested = null;
            ClearRequested = null;
        }
#endregion
    }
}
