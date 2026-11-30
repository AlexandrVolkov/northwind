using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalStringBoundsChecks()
    {
        using var document = GameData.Read<JsonDocument>("res://tests/fixtures/c27-strings.json");
        var fixture = document.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        Span<byte> resultBytes = stackalloc byte[4];
        foreach (var entry in fixture.GetProperty("cases").EnumerateArray())
        {
            uint[] values = entry.EnumerateArray().Select(value => value.GetUInt32()).ToArray();
            int width = (int)values[0], length = (int)values[1]; uint limit = values[2];
            var source = new byte[(length + 2) * width];
            for (int i = 0; i < length; i++)
            {
                if (width == 1) source[i] = (byte)(i % 254 + 1);
                else BinaryPrimitives.WriteUInt16LittleEndian(source.AsSpan(i * 2), (ushort)(i % 65534 + 1));
            }
            uint result = width == 1 ? OriginalStringBounds.Length8(source, limit)
                                     : OriginalStringBounds.Length16(source, limit);
            BinaryPrimitives.WriteUInt32LittleEndian(resultBytes, result);
            digest.AppendData(resultBytes);
        }
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.GetProperty("output_sha256").GetString(),
            "LE:1 B94/BB8 bounded string lengths match original x86");
    }
}
