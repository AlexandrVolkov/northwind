using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void FogPassChecks()
    {
        var graphics = OriginalFogGraphics.Load();
        var pass = new OriginalFogPass(graphics);
        int differences = 0;
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/fog-pass.json");
        var root = doc.RootElement;
        using var pixels = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        using var scratch = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        using var cache = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var row in root.GetProperty("cases").EnumerateArray())
        {
            var a = row.EnumerateArray().Select(v => v.GetInt32()).ToArray();
            var (map, frame) = FogInputs(a[0], a[1], a[5]);
            var rendered = (byte[])frame.Clone();
            graphics.ShadeViewport(rendered, 640, map, a[0], a[1], a[2], a[3], (byte)a[4]);
            var dirty = Enumerable.Range(0, 784).Select(i => (byte)i).ToArray();
            pass.Draw(frame, dirty, map, a[0], a[1], a[2], a[3], (byte)a[4]);
            int changed = 0;
            for (int i = 0; i < frame.Length; i++)
            {
                if (rendered[i] == frame[i]) continue;
                int x = i % 640, y = i / 640;
                if (a[0] != 14 || x < 432 || x >= 464 || y < 16 || y >= 464)
                    throw new InvalidDataException($"Unexpected fog difference at {x},{y} on {string.Join(",", a)}");
                changed++;
            }
            int expected = a switch
            {
                [14, 14, 0, 0, 7, 2] or [14, 18, 0, 0, 7, 2] => 1150,
                [14, 14, 0, 0, 3, 2] => 802,
                [14, 18, 0, 4, 3, 2] => 1604,
                _ => 0
            };
            Check(changed == expected, $"Fog raster delta {string.Join(",", a)} = {changed}");
            if (changed > 0) differences++;
            pixels.AppendData(frame);
            cache.AppendData(dirty);
            scratch.AppendData(pass.Scratch);
            scratch.AppendData(new byte[] { pass.Parity, pass.PlayerBit });
        }
        Check(differences == 6, "Fog right-edge cases on maps exactly fourteen cells wide");
        foreach (var (name, hash) in new[] { ("cache", cache), ("scratch", scratch), ("pixels", pixels) })
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == root.GetProperty(name).GetString(), $"Fog pass {name}");
    }
}
