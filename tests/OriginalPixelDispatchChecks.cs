using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalPixelDispatchChecks()
    {
        using var document = GameData.Read<JsonDocument>("res://tests/fixtures/block16-pixel-dispatch.json");
        var fixture = document.RootElement;
        Check(fixture.GetProperty("handler_count").GetInt32() == 256, "Pixel dispatch handler count");
        uint[] inputs = fixture.GetProperty("inputs").EnumerateArray()
            .Select(value => Convert.ToUInt32(value.GetString(), 16)).ToArray();
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        Span<byte> output = stackalloc byte[8];
        for (int mask = 0; mask < 256; mask++)
        {
            foreach (uint input in inputs)
            {
                var result = OriginalPixelDispatch.Expand((byte)mask, input);
                System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(output, result.First);
                System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(output[4..], result.Second);
                digest.AppendData(output);
            }
        }
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.GetProperty("output_sha256").GetString(),
            "All 256 pixel dispatch handlers match native x86 outputs");
    }
}
