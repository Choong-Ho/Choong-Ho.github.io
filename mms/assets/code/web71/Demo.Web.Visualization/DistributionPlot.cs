using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    // 66차 CD Distribution과 같은 픽셀 버킷. 겹친 점도 계측 ID 전부를 유지한다.
    public sealed class DistributionPlot : NotifyPropertyChanged, IDisposable
    {
        #region Fields
        public const int Width = DistributionIndex.Width;
        public const int Height = DistributionIndex.Height;
        private DistributionIndex _index = new DistributionIndex();
        private int[] _selectedCounts = Array.Empty<int>();
        private byte[] _coverage;
        private bool _active = true;
        private bool _selectionNeedsPublish;
        private bool _disposed;
        private RasterSurface _baseSurface;
        private RasterSurface _selectionSurface;
        #endregion
        #region Properties
        public int RetainedRasterBytes => (_baseSurface?.RetainedPixelBytes ?? 0) +
            (_selectionSurface?.RetainedPixelBytes ?? 0) + (_coverage?.Length ?? 0);

        public BitmapSource Image => _baseSurface?.Source;

        public BitmapSource SelectionImage => _selectionSurface?.Source;

        public string Statistics
        {
            get;
            private set;
        }

        public int PointCount => _index.Bins.Count;

        public int BaseBuilds
        {
            get;
            private set;
        }

        public int SelectionBuilds
        {
            get;
            private set;
        }
        #endregion
        #region Methods
        public sealed class PreparedPlot
        {
            internal DistributionIndex Index
            {
                get;
            }

            internal int Count
            {
                get;
            }

            internal PreparedPlot(DistributionIndex index, int count)
            {
                Index = index;
                Count = count;
            }
        }

        public static async Task<PreparedPlot> PrepareAsync(IEnumerable<Measurement> rows, int count, CancellationToken token)
            => new PreparedPlot(await DistributionIndex.BuildAsync(rows, count, token), count);

        public void CommitPrepared(PreparedPlot prepared, IReadOnlySet<int> selected)
        {
            Commit(prepared.Index, prepared.Count);
            RenderSelection(selected);
        }

        public void Build(Measurement[] rows)
        {
            Commit(DistributionIndex.Build(rows), rows.Length);
        }

        public async Task BuildAsync(Measurement[] rows, CancellationToken token)
        {
            var index = await DistributionIndex.BuildAsync(rows, token);
            token.ThrowIfCancellationRequested();
            Commit(index, rows.Length);
        }

        private void Commit(DistributionIndex index, int count)
        {
            _index = index;
            _selectedCounts = new int[index.Bins.Count];
            var bitmap = _baseSurface ??= NewBitmap();
            Array.Fill(bitmap.Pixels, RasterColor.FromRgb(0xf8f7f2u));
            int grid = RasterColor.FromRgb(0xd5d7c9u);
            int point = RasterColor.FromRgb(0x687e68u);
            for (int y = 25; y <= 205; y += 36)
            {
                for (int x = 35; x < Width - 15; x++)
                {
                    bitmap.Pixels[y * Width + x] = grid;
                }
            }

            foreach (var key in _index.Bins.Keys)
            {
                Draw(bitmap, key, 1, point);
            }

            bitmap.Publish();
            bitmap.DiscardPixels();
            BaseBuilds++;
            Statistics = $"n={count:N0} · μ {index.Mean:F3} / 픽셀 {PointCount:N0}";
            OnPropertyChanged(nameof(Image));
            OnPropertyChanged(nameof(Statistics));
            OnPropertyChanged(nameof(BaseBuilds));
        }

        public void SetActive(bool active)
        {
            if (_disposed || _active == active)
            {
                return;
            }

            _active = active;
            if (!active)
            {
                _baseSurface?.DiscardPixels();
                _selectionSurface?.DiscardPixels();
                _coverage = null;
            }
            else if (_selectionNeedsPublish)
            {
                PopulateSelectionLayer();
                PublishSelection();
            }
        }

        public void RenderSelection(IReadOnlySet<int> selected)
        {
            Array.Clear(_selectedCounts, 0, _selectedCounts.Length);
            if (selected != null)
            {
                foreach (int id in selected)
                {
                    ChangeSelection(id, 1, false);
                }
            }

            if (_active)
            {
                PopulateSelectionLayer();
                PublishSelection();
            }
            else
            {
                _selectionNeedsPublish = true;
            }
        }

        public void ApplySelection(SelectionDelta delta)
        {
            if (_disposed || !delta.HasSelectionChanges)
            {
                return;
            }

            bool render = _active;
            if (render && (_coverage == null || _selectionSurface?.HasPixels != true))
            {
                PopulateSelectionLayer();
            }

            bool changed = false;
            foreach (int id in delta.Removed)
            {
                changed |= ChangeSelection(id, -1, render);
            }

            foreach (int id in delta.Added)
            {
                changed |= ChangeSelection(id, 1, render);
            }

            if (changed)
            {
                if (render)
                {
                    PublishSelection();
                }
                else
                {
                    _selectionNeedsPublish = true;
                }
            }
        }

        private void PopulateSelectionLayer()
        {
            _coverage ??= new byte[Width * Height];
            Array.Clear(_coverage, 0, _coverage.Length);
            _selectionSurface ??= NewBitmap();
            Array.Clear(_selectionSurface.Pixels, 0, _selectionSurface.Pixels.Length);
            for (int slot = 0; slot < _selectedCounts.Length; slot++)
            {
                if (_selectedCounts[slot] > 0)
                {
                    PaintSelection(_index.Bins.Keys[slot], 1);
                }
            }
        }

        private bool ChangeSelection(int id, int direction, bool render)
        {
            if (!_index.BinById.TryGetValue(id, out int key) || !_index.Bins.TryGetSlot(key, out int slot))
            {
                return false;
            }

            int oldCount = _selectedCounts[slot];
            int count = oldCount + direction;
            if (count < 0)
            {
                throw new InvalidOperationException("Selection index is out of sync.");
            }

            _selectedCounts[slot] = count;

            if ((oldCount == 0) == (count == 0))
            {
                return false;
            }

            if (render)
            {
                PaintSelection(key, count == 0 ? -1 : 1);
            }
            return true;
        }

        // 겹치는 5×5 강조 표시를 참조 개수로 관리한다. 한 버킷 해제 시 이웃 버킷을 지우지 않는다.
        private void PaintSelection(int key, int pixelDelta)
        {
            int cx = key % Width;
            int cy = key / Width;
            var pixels = _selectionSurface.Pixels;
            int color = RasterColor.FromRgb(0xd9a83cu);
            for (int y = Math.Max(0, cy - 2); y <= Math.Min(Height - 1, cy + 2); y++)
            {
                for (int x = Math.Max(0, cx - 2); x <= Math.Min(Width - 1, cx + 2); x++)
                {
                    int offset = y * Width + x;
                    _coverage[offset] = (byte)(_coverage[offset] + pixelDelta);
                    pixels[offset] = _coverage[offset] == 0 ? 0 : color;
                }
            }

        }

        private void PublishSelection()
        {
            _selectionSurface.Publish();
            _selectionNeedsPublish = false;
            SelectionBuilds++;
            OnPropertyChanged(nameof(SelectionImage));
            OnPropertyChanged(nameof(SelectionBuilds));
        }

        public int[] Hit(double x, double y, double endX, double endY) => _index.Hit(x, y, endX, endY);

        private static RasterSurface NewBitmap() => new RasterSurface(Width, Height);

        private static void Draw(RasterSurface bitmap, int key, int radius, int color)
        {
            int cx = key % Width, cy = key / Width;
            for (int y = Math.Max(0, cy - radius); y <= Math.Min(Height - 1, cy + radius); y++)
            {
                for (int x = Math.Max(0, cx - radius); x <= Math.Min(Width - 1, cx + radius); x++)
                {
                    bitmap.Pixels[y * Width + x] = color;
                }
            }
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }
            _disposed = true;
            _index = new DistributionIndex();
            _selectedCounts = Array.Empty<int>();
            _coverage = null;
            _baseSurface?.Dispose();
            _baseSurface = null;
            _selectionSurface?.Dispose();
            _selectionSurface = null;
        }
        #endregion
    }
}
