using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void KeyTranslationChecks()
    {
        using var data = GameData.Read<JsonDocument>("res://data/keys.json");
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/key-translation.json");
        var tables = data.RootElement.GetProperty("tables").EnumerateArray()
            .Select(t => t.GetProperty("values").EnumerateArray().Select(v => v.GetByte()).ToArray()).ToArray();
        var trace = new List<byte>();
        for (int layout = 0; layout < 2; layout++)
        foreach (ushort previous in new ushort[] { 0, 42, 54, 0xe02a, 0xe036, 65535 })
        foreach (int scan in Enumerable.Range(0, 256).Concat(new[] { 256, 0xe01c, 65535 }))
        {
            byte result = OriginalKeyTranslation.Translate(tables, layout, (ushort)scan, previous);
            trace.Add(result);
            trace.Add((byte)(result == 0 ? 1 : 0));
        }
        Check(trace.Count == fixture.RootElement.GetProperty("cases").GetInt32()*2 &&
            Convert.ToHexStringLower(SHA256.HashData(trace.ToArray())) == fixture.RootElement.GetProperty("sha256").GetString(),
            "18659 translated bytes and ZF match both layouts including extended scan codes");
    }
}
