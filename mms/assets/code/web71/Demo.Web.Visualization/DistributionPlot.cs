using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Media.Imaging;
using IndependentDemo.Core;
using IndependentDemo.Foundation;

namespace MmsWebLab
{
    // 66차 CD Distribution과 같은 픽셀 버킷. 겹친 점도 계측 ID 전부를 유지한다.
    public sealed class DistributionPlot : NotifyPropertyChanged, IDisposable
    {
        public const int Width = 920;
        public const int Height = 230;
        private Dictionary<int, List<int>> _bins = new Dictionary<int, List<int>>();

        public WriteableBitmap Image { get; private set; }

        public WriteableBitmap SelectionImage { get; private set; }

        public string Statistics { get; private set; }

        public int PointCount => _bins.Count;

        public int BaseBuilds { get; private set; }

        public int SelectionBuilds { get; private set; }

        public void Build(Measurement[] rows)
        {
            _bins.Clear();
            var bitmap = NewBitmap();
            Array.Fill(bitmap.Pixels, unchecked((int)0xfff8f7f2));
            for (int y = 25; y <= 205; y += 36)
            {
                for (int x = 35; x < Width - 15; x++)
                {
                    bitmap.Pixels[y * Width + x] = unchecked((int)0xffd5d7c9);
                }
            }

            double sum = 0;
            for (int i = 0; i < rows.Length; i++)
            {
                var row = rows[i];
                int x = (int)Math.Round(36 + (double)i / Math.Max(1, rows.Length - 1) * (Width - 55));
                int y = Math.Clamp((int)Math.Round(25 + (36 - row.CD) * 22.5), 0, Height - 1);
                int key = y * Width + x;
                if (!_bins.TryGetValue(key, out var ids))
                {
                    ids = new List<int>();
                    _bins.Add(key, ids);
                }

                ids.Add(row.Id);
                sum += row.CD;
            }

            foreach (var key in _bins.Keys)
            {
                Draw(bitmap, key, 1, unchecked((int)0xff687e68));
            }

            bitmap.Invalidate();
            Image = bitmap;
            BaseBuilds++;
            Statistics = $"n={rows.Length:N0} · μ {(rows.Length == 0 ? 0 : sum / rows.Length):F3} / 픽셀 {PointCount:N0}";
            OnPropertyChanged(nameof(Image));
            OnPropertyChanged(nameof(Statistics));
            OnPropertyChanged(nameof(BaseBuilds));
        }

        public void RenderSelection(IReadOnlySet<int> selected)
        {
            var bitmap = SelectionImage ?? NewBitmap();
            Array.Clear(bitmap.Pixels, 0, bitmap.Pixels.Length);
            if (selected != null && selected.Count != 0)
            {
                foreach (var pair in _bins)
                {
                    foreach (int id in pair.Value)
                    {
                        if (selected.Contains(id))
                        {
                            Draw(bitmap, pair.Key, 2, unchecked((int)0xffd9a83c));
                            break;
                        }
                    }
                }
            }

            bitmap.Invalidate();
            SelectionImage = bitmap;
            SelectionBuilds++;
            OnPropertyChanged(nameof(SelectionImage));
            OnPropertyChanged(nameof(SelectionBuilds));
        }

        public int[] Hit(double x, double y, double endX, double endY)
        {
            if (Math.Abs(x - endX) + Math.Abs(y - endY) < 5)
            {
                double best = 81;
                List<int> match = null;
                foreach (var pair in _bins)
                {
                    double dx = pair.Key % Width - x, dy = pair.Key / Width - y;
                    double d = dx * dx + dy * dy;
                    if (d < best)
                    {
                        best = d;
                        match = pair.Value;
                    }
                }

                return match?.ToArray() ?? Array.Empty<int>();
            }

            return _bins.Where(p => p.Key % Width >= Math.Min(x, endX) && p.Key % Width <= Math.Max(x, endX) && p.Key / Width >= Math.Min(y, endY) && p.Key / Width <= Math.Max(y, endY)).SelectMany(p => p.Value).ToArray();
        }

        private static WriteableBitmap NewBitmap() => new WriteableBitmap(Width, Height);

        private static void Draw(WriteableBitmap bitmap, int key, int radius, int color)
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
            _bins.Clear();
            Image = SelectionImage = null;
        }
    }
}
