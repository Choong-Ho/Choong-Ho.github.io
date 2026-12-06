using System;
using System.Buffers;
using System.IO;
using System.Threading;
using System.Threading.Tasks;

namespace IndependentDemo.Imaging
{
    // The transport accepts bounded JPEG/PNG envelopes; browser decoding remains the final validity check.
    internal static class ImagePayload
    {
        #region Fields
        public const int MaximumBytes = 8 * 1024 * 1024;
        public const int MaximumDimension = 4096;
        public const long MaximumPixels = 4L * 1024 * 1024;

        #endregion

        #region Methods
        public static async Task<MemoryStream> ReadAsync(Stream source, CancellationToken token)
        {
            var result = new MemoryStream();
            var buffer = ArrayPool<byte>.Shared.Rent(16 * 1024);
            try
            {
                while (true)
                {
                    token.ThrowIfCancellationRequested();
                    int count = await source.ReadAsync(buffer.AsMemory(0, buffer.Length), token);
                    if (count == 0)
                    {
                        break;
                    }

                    if (count > MaximumBytes - result.Length)
                    {
                        result.Dispose();
                        return null;
                    }

                    result.Write(buffer, 0, count);
                }

                token.ThrowIfCancellationRequested();
                if (EstimateDecodedBytes(result) == 0)
                {
                    result.Dispose();
                    return null;
                }

                result.Position = 0;
                return result;
            }
            catch
            {
                result.Dispose();
                throw;
            }
            finally
            {
                ArrayPool<byte>.Shared.Return(buffer);
            }
        }

        // Header bounds are not a full decoder. This estimate represents one RGBA surface, not all browser allocations.
        public static long EstimateDecodedBytes(MemoryStream stream)
        {
            if (stream == null || stream.Length > MaximumBytes || !stream.TryGetBuffer(out var segment))
            {
                return 0;
            }

            return EstimateDecodedBytes(segment.Array, segment.Offset, segment.Count);
        }

        private static long EstimateDecodedBytes(byte[] bytes, int start, int length)
        {
            int count = start + length;
            if (length >= 4 && bytes[start] == 0xff && bytes[start + 1] == 0xd8 && bytes[count - 2] == 0xff && bytes[count - 1] == 0xd9)
            {
                return EstimateJpegBytes(bytes, start, count);
            }

            if (length < 57 || bytes[start] != 137 || bytes[start + 1] != 80 || bytes[start + 2] != 78 || bytes[start + 3] != 71 ||
                bytes[start + 4] != 13 || bytes[start + 5] != 10 || bytes[start + 6] != 26 || bytes[start + 7] != 10 ||
                ReadUInt32(bytes, start + 8) != 13 || bytes[start + 12] != 73 || bytes[start + 13] != 72 || bytes[start + 14] != 68 || bytes[start + 15] != 82 ||
                ReadUInt32(bytes, count - 12) != 0 ||
                bytes[count - 8] != 73 || bytes[count - 7] != 69 || bytes[count - 6] != 78 || bytes[count - 5] != 68)
            {
                return 0;
            }

            return EstimateBytes(ReadUInt32(bytes, start + 16), ReadUInt32(bytes, start + 20));
        }

        private static uint ReadUInt32(byte[] bytes, int index) =>
            ((uint)bytes[index] << 24) | ((uint)bytes[index + 1] << 16) | ((uint)bytes[index + 2] << 8) | bytes[index + 3];

        private static int ReadUInt16(byte[] bytes, int index) => (bytes[index] << 8) | bytes[index + 1];

        private static long EstimateBytes(uint width, uint height) =>
            width > 0 && height > 0 && width <= MaximumDimension && height <= MaximumDimension &&
            (long)width * height <= MaximumPixels ? (long)width * height * 4 : 0;

        private static long EstimateJpegBytes(byte[] bytes, int start, int count)
        {
            // 헤더의 APP/DQT/DHT 등을 건너뛰고 실제 SOF의 크기를 검증한다. 스캔 데이터는 디코더에 맡긴다.
            int offset = start + 2;
            while (offset < count - 2)
            {
                if (bytes[offset++] != 0xff)
                {
                    return 0;
                }

                while (offset < count && bytes[offset] == 0xff)
                {
                    offset++;
                }

                if (offset >= count)
                {
                    return 0;
                }

                int marker = bytes[offset++];
                if (marker == 0 || marker == 0xd8 || marker == 0xd9 || marker == 0xda || offset + 2 > count)
                {
                    return 0;
                }

                int length = ReadUInt16(bytes, offset);
                if (length < 2 || length > count - offset)
                {
                    return 0;
                }

                bool frame = marker >= 0xc0 && marker <= 0xcf &&
                    marker != 0xc4 && marker != 0xc8 && marker != 0xcc;
                if (frame)
                {
                    return length >= 11 && bytes[offset + 7] > 0 &&
                        length == 8 + 3 * bytes[offset + 7]
                        ? EstimateBytes((uint)ReadUInt16(bytes, offset + 5), (uint)ReadUInt16(bytes, offset + 3)) : 0;
                }

                offset += length;
            }

            return 0;
        }
        #endregion
    }
}
