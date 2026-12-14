using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void FogPassChecks()
    {
        var pass = new OriginalFogPass(OriginalFogGraphics.Load());
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/fog-pass.json");
        var root = doc.RootElement;
        using var pixels = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        using var scratch = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        using var cache = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var row in root.GetProperty("cases").EnumerateArray())
        {
            var a = row.EnumerateArray().Select(v => v.GetInt32()).ToArray();
            var (map, frame) = FogInputs(a[0], a[1], a[5]);
            var dirty = Enumerable.Range(0, 784).Select(i => (byte)i).ToArray();
            pass.Draw(frame, dirty, map, a[0], a[1], a[2], a[3], (byte)a[4]);
            pixels.AppendData(frame);
            cache.AppendData(dirty);
            scratch.AppendData(pass.Scratch);
            scratch.AppendData(new byte[] { pass.Parity, pass.PlayerBit });
        }
        foreach (var (name, hash) in new[] { ("cache", cache), ("scratch", scratch), ("pixels", pixels) })
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == root.GetProperty(name).GetString(), $"Fog pass {name}");
    }
}
