using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalStartupChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/c27-startup.json");
        var data = new byte[0x2ee0];
        for (int group = 0; group < 6; group++)
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 300; i++)
            {
                byte value = (byte)(i%255+1);
                byte[] tail = group switch
                {
                    0 => [],
                    1 => Enumerable.Repeat((byte)32, 127).ToArray(),
                    2 => " x  "u8.ToArray(),
                    3 => "\t "u8.ToArray(),
                    4 => Enumerable.Repeat((byte)255, 127).ToArray(),
                    _ => [.. Enumerable.Repeat((byte)32, i%16), .. Enumerable.Repeat(value, i%112)]
                };
                var env = new List<byte>("PATH=.\0"u8.ToArray());
                for (int j = 0; j < i%4; j++) env.AddRange("No87=x\0"u8.ToArray());
                env.AddRange("no87X=\0NO87\0\0\u0001\0C:\\GAME\\"u8.ToArray());
                env.AddRange(Enumerable.Repeat(value, i%64));
                env.Add(0);
                data.AsSpan().Fill(0xcc);
                OriginalStartup.Initialize(data, tail, env.ToArray(), 0x8000);
                hash.AppendData(data, 0x2b0c, 2);
                hash.AppendData(data, 0x2adc, 4);
                hash.AppendData(data, 0x2ae4, 8);
                hash.AppendData(data, 0x2af0, 4);
                hash.AppendData(data, 0x2de0, 256);
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes")[group].GetString(),
                $"37D DOS startup group {group} matches 300 x86 cases");
        }
    }
}
