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

        using var callerDocument = GameData.Read<JsonDocument>("res://tests/fixtures/block16-caller.json");
        var caller = callerDocument.RootElement;
        using var callerDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        Span<byte> quad = stackalloc byte[16];
        foreach (var entry in caller.GetProperty("values").EnumerateArray())
        {
            var result = OriginalPixelDispatch.ExpandQuad(Convert.ToUInt32(entry.GetString(), 16));
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(quad, result.First);
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(quad[4..], result.Second);
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(quad[8..], result.Third);
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(quad[12..], result.Fourth);
            callerDigest.AppendData(quad);
        }
        Check(Convert.ToHexStringLower(callerDigest.GetHashAndReset()) == caller.GetProperty("output_sha256").GetString(),
            "Four plane writes at 176BE match native x86");

        using var pairs = GameData.Read<JsonDocument>("res://tests/fixtures/block16-pairs.json");
        Check(pairs.RootElement.GetProperty("pairs").GetInt32() == 65536, "All mask pairs recorded");
        for (uint mask = 0; mask < 65536; mask++)
        {
            var pixels = OriginalPixelDispatch.ExpandQuad(0xe3170000u | mask);
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(quad, pixels.First);
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(quad[4..], pixels.Second);
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(quad[8..], pixels.Third);
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(quad[12..], pixels.Fourth);
            callerDigest.AppendData(quad);
        }
        Check(Convert.ToHexStringLower(callerDigest.GetHashAndReset()) ==
            pairs.RootElement.GetProperty("output_sha256").GetString(),
            "All 65536 mask pairs match the native 176BE caller");

        using var rowDocument = GameData.Read<JsonDocument>("res://tests/fixtures/block16-row-step.json");
        var rows = rowDocument.RootElement;
        using var rowDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        Span<byte> packedStep = stackalloc byte[20];
        foreach (var entry in rows.GetProperty("cases").EnumerateArray())
        {
            uint[] c = entry.EnumerateArray().Select(value => value.GetUInt32()).ToArray();
            var step = OriginalPixelDispatch.AdvanceRow(0x800800, c[2], c[0], c[1], 12, c[3], 3);
            uint[] result = [step.Destination, step.Edi, step.Budget, step.RowLeft, step.LinesLeft];
            for (int i = 0; i < 5; i++)
                System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(packedStep[(4 * i)..], result[i]);
            rowDigest.AppendData(packedStep);
        }
        Check(Convert.ToHexStringLower(rowDigest.GetHashAndReset()) == rows.GetProperty("output_sha256").GetString(),
            "Row counters and destination at 17704 match native x86");
        using var directDocument = GameData.Read<JsonDocument>("res://tests/fixtures/block16-row-step-direct.json");
        var directRows = directDocument.RootElement;
        Check(directRows.GetProperty("variant").GetString() == "direct" &&
              directRows.GetProperty("output_sha256").GetString() == rows.GetProperty("output_sha256").GetString(),
            "Direct four-write row loop 17781 has the same native counter rules");
    }
}
