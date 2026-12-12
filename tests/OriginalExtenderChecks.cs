using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalExtenderChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/c27-extenders.json");
        ushort[] signatures = [0x4458, 0x4243, 0, 0];
        uint[] sizes = [0, 1, 4095, 4096, 4097, uint.MaxValue];
        var data = new byte[0x2b19];
        for (int group = 0; group < signatures.Length; group++)
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 300; i++)
            {
                data.AsSpan().Fill(0xcc);
                var result = OriginalExtender.Prepare(data, new((uint)(0x8000+i), 12, 28,
                    (ushort)(i%2 == 1 ? 0x34 : 0), (ushort)i, signatures[group], (byte)(0x30+i%10),
                    sizes[i%6], 0x5000, (uint)(300*i), (uint)(0x6000+i),
                    (ushort)(group == 1 ? i*127 : 0x34), group == 2,
                    new uint[] { 0, 65536, 1 }[i%3]));
                if (result.Resize is uint resize) hash.AppendData(BitConverter.GetBytes(resize));
                hash.AppendData(data, 0x2ad4, 0x45);
                hash.AppendData(data, 0x240, 2);
                hash.AppendData(BitConverter.GetBytes(result.Stack));
                hash.AppendData(BitConverter.GetBytes(result.Tail));
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes")[group].GetString(),
                $"DOS extender startup path {group} matches 300 x86 cases");
        }
    }
}
