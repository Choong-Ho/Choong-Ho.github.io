using System;
using System.Buffers;
using System.Buffers.Binary;
using System.IO;
using System.IO.Compression;

namespace IndependentDemo.Core
{
    // OpenSilver WriteableBitmap.Invalidate의 픽셀별 byte[] 할당을 피하는 RGBA PNG 게시 경계.
    // 압축은 .NET ZLibStream에 맡기고 PNG 컨테이너만 작성한다.
    public static class PngRasterEncoder
    {
        #region Fields
        private static readonly uint[] CrcTable = CreateCrcTable();
        private static readonly byte[] Signature = { 137, 80, 78, 71, 13, 10, 26, 10 };
        #endregion

        #region Methods
        public static MemoryStream Encode(int[] pixels, int width, int height)
        {
            if (width <= 0 || height <= 0 || pixels == null || pixels.Length != checked(width * height))
            {
                throw new ArgumentException("Invalid raster dimensions.");
            }

            using var compressed = new MemoryStream();
            int rowLength = checked(width * 4 + 1);
            var row = ArrayPool<byte>.Shared.Rent(rowLength);
            try
            {
                using var zlib = new ZLibStream(compressed, CompressionLevel.Fastest, leaveOpen: true);
                row[0] = 0; // PNG filter None
                for (int y = 0; y < height; y++)
                {
                    int offset = y * width;
                    for (int x = 0; x < width; x++)
                    {
                        BinaryPrimitives.WriteInt32LittleEndian(row.AsSpan(x * 4 + 1, 4), pixels[offset + x]);
                    }

                    zlib.Write(row, 0, rowLength);
                }
            }
            finally
            {
                ArrayPool<byte>.Shared.Return(row);
            }

            var output = new MemoryStream(checked((int)compressed.Length + 57));
            try
            {
                output.Write(Signature);
                Span<byte> header = stackalloc byte[13];
                header.Clear();
                BinaryPrimitives.WriteInt32BigEndian(header, width);
                BinaryPrimitives.WriteInt32BigEndian(header.Slice(4), height);
                header[8] = 8;
                header[9] = 6; // RGBA
                WriteChunk(output, "IHDR"u8, header);
                WriteChunk(output, "IDAT"u8, compressed.GetBuffer().AsSpan(0, (int)compressed.Length));
                WriteChunk(output, "IEND"u8, ReadOnlySpan<byte>.Empty);
                output.Position = 0;
                return output;
            }
            catch
            {
                output.Dispose();
                throw;
            }
        }

        private static void WriteChunk(Stream output, ReadOnlySpan<byte> type, ReadOnlySpan<byte> data)
        {
            Span<byte> word = stackalloc byte[4];
            BinaryPrimitives.WriteInt32BigEndian(word, data.Length);
            output.Write(word);
            output.Write(type);
            output.Write(data);
            uint crc = UpdateCrc(UpdateCrc(uint.MaxValue, type), data) ^ uint.MaxValue;
            BinaryPrimitives.WriteUInt32BigEndian(word, crc);
            output.Write(word);
        }

        private static uint UpdateCrc(uint crc, ReadOnlySpan<byte> data)
        {
            foreach (byte value in data)
            {
                crc = CrcTable[(crc ^ value) & 255] ^ (crc >> 8);
            }

            return crc;
        }

        private static uint[] CreateCrcTable()
        {
            var table = new uint[256];
            for (uint i = 0; i < table.Length; i++)
            {
                uint value = i;
                for (int bit = 0; bit < 8; bit++)
                {
                    value = (value >> 1) ^ ((value & 1) == 0 ? 0u : 0xedb88320u);
                }

                table[i] = value;
            }

            return table;
        }
        #endregion
    }
}
