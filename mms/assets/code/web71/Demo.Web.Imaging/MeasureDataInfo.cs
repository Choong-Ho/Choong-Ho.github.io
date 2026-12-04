using System.Windows.Media.Imaging;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Input;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace IndependentDemo.Imaging
{
    // 이미지마다 무거운 ViewModel을 만들지 않고 가벼운 메타데이터를 유지한다.
    public sealed class MeasureDataInfo : NotifyPropertyChanged
    {
#region Fields
        private readonly ThumbnailImageStore _store;
#endregion
#region Properties
        public Measurement Data { get; }

        public ThumbnailViewModel Owner { get; internal set; }

        public ICommand DetailSelectCommand { get; }

        public string Label => Data.Label;

        public int JobID => Data.JobID;

        public int Seq => Data.Seq;

        public bool NoImageInfo => Data.NoImageInfo;

        public string ImageName => $"M-{Data.Id}";

        public double CDValue => Data.CD;

        private bool _selected;

        public bool IsDataSelected { get => _selected; set => SetPropertyChanged(ref _selected, value); }

        private bool _keyboardTarget;

        public bool IsKeyboardTarget { get => _keyboardTarget; set => SetPropertyChanged(ref _keyboardTarget, value); }

        // 이미지 정보가 없는 항목은 요청하지 않는다. 표시 시점에만 Source를 평가한다.
        public BitmapSource Placeholder => _store.Placeholder;

        public event System.Action ImageModeChanged { add => _store.ModeChanged += value; remove => _store.ModeChanged -= value; }

        public int ImageSize => _store.Size;

        public void Realize() => _store.Realize();

        public void Release() => _store.Release();

        public Task<BitmapSource> GetImageAsync(int size, CancellationToken token) => _store.GetAsync(Data, size, token);
#endregion
#region Constructors
        public MeasureDataInfo(Measurement data, ThumbnailImageStore store, ICommand detailSelectCommand)
        {
            Data = data;
            _store = store;
            DetailSelectCommand = detailSelectCommand;
        }
#endregion
    }
}
