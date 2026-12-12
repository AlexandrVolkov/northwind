using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalPixelLoopsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/block16-loops.json");
        foreach (uint entry in new uint[] { 0x176be, 0x1774f })
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            byte[] frame = new byte[640];
            for (uint i = 0; i < 300; i++)
            {
                uint columns = 1+i%6, rows = 1+i/6%5;
                uint stride = columns*4+i/3%9;
                uint first = i%columns, maximum = columns*rows-first;
                uint budget = (i%4) switch { 0 => 1u, 1 => maximum, 2 => maximum+1, _ => 1+i%maximum };
                uint state = entry+i, calls = 0;
                uint Source()
                {
                    calls++;
                    return state = unchecked(state*1664525+1013904223);
                }
                Array.Fill(frame, (byte)0xa5);
                var start = new OriginalPixelDispatch.RowStep(0, first*4, budget, columns-first, rows);
                var result = OriginalPixelLoops.Write(frame, stride, columns, start, entry == 0x1774f, Source);
                hash.AppendData(frame);
                foreach (uint value in new[] { calls, result.Edi, result.Destination,
                    result.Budget, result.RowLeft, result.LinesLeft })
                    hash.AppendData(BitConverter.GetBytes(value));
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes").GetProperty($"{entry:X}").GetString(),
                $"Block loop {entry:X} matches x86 framebuffer, source count and exit on 300 runs");
        }
    }
}
