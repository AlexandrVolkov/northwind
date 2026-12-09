using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    private sealed class MapInitReplay(byte[] m, JsonElement c, List<byte> log) : ICampaignMapWorld
    {
        private uint _x = (uint)c.GetProperty("seed").GetInt64();
        public void Name(uint eax) { log.Add((byte)'P'); log.AddRange(BitConverter.GetBytes(eax)); }
        public uint Alloc(uint ecx) { log.Add((byte)'A'); log.AddRange(BitConverter.GetBytes(ecx)); return c.GetProperty("alloc_fail").GetBoolean() ? 0 : 0x400000u; }
        public uint Window() { log.Add((byte)'W'); return c.GetProperty("window_fail").GetBoolean() ? 0 : 0x4ff000u; }
        public bool Open(uint edx) { log.Add((byte)'O'); log.AddRange(BitConverter.GetBytes(edx)); return !c.GetProperty("open_fail").GetBoolean(); }
        public void Read(uint ecx, uint edx)
        {
            log.Add((byte)'R'); log.AddRange(BitConverter.GetBytes(ecx)); log.AddRange(BitConverter.GetBytes(edx));
            for (uint i = 0; i < ecx; i++) { _x = unchecked(_x * 1103515245 + 12345); m[edx + i] = (byte)(_x >> 16); }
        }
        public void Close() { log.Add((byte)'C'); }
        public void Square(uint eax, uint ecx)
        {
            log.Add((byte)'Q'); log.AddRange(BitConverter.GetBytes(eax)); log.AddRange(BitConverter.GetBytes(ecx & 0xffff));
            log.AddRange(BitConverter.GetBytes(BitConverter.ToUInt32(m, 0x1f31))); log.AddRange(BitConverter.GetBytes(BitConverter.ToUInt32(m, 0x1f35)));
        }
    }

    private static byte[] MapInitFill(long seed, int count)
    {
        uint x = (uint)seed; var bytes = new byte[count];
        for (int i = 0; i < count; i++) { x = unchecked(x * 1103515245 + 12345); bytes[i] = (byte)(x >> 16); }
        return bytes;
    }

    /// <summary>Replays tests/fixtures/campaign-mapinit.json (tools/verify_campaign_mapinit.py): LE:1 1A24E, the load of the campaign map window.</summary>
    private void OriginalCampaignMapInitChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-mapinit.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, loaded = 0, failed = 0;
        var m = new byte[0x500000];
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            long seed = c.GetProperty("seed").GetInt64(); int cols = c.GetProperty("cols").GetInt32(), rows = c.GetProperty("rows").GetInt32();
            Array.Clear(m); var log = new List<byte>();
            MapInitFill(seed + 1, 32).CopyTo(m, 0x1ef0); MapInitFill(seed + 2, 32).CopyTo(m, 0x9fb2); MapInitFill(seed + 3, 0x220).CopyTo(m, 0xafb0);
            m[0xafbc] = (byte)cols; m[0xafbd] = (byte)rows; Array.Clear(m, 0xb1bc, 8); m[0x1972] = (byte)c.GetProperty("player").GetInt32();
            MapInitFill(seed + 4, 0x40).CopyTo(m, 0xc9cd); Array.Clear(m, 0x1f31, 8);
            MapInitFill(seed + 5, 0x1000).CopyTo(m, 0x400000); MapInitFill(seed + 6, 0x60).CopyTo(m, 0x4ff000);
            var shr = c.GetProperty("shr"); BitConverter.GetBytes((uint)shr[0].GetInt64()).CopyTo(m, 0x4ff038); BitConverter.GetBytes((uint)shr[1].GetInt64()).CopyTo(m, 0x4ff03c);
            bool cf = OriginalCampaignMapInit.Load(m, new MapInitReplay(m, c, log));
            int size = cols * rows * 0x841;
            byte[] output = [.. BitConverter.GetBytes(cf ? 1u : 0u), .. m.AsSpan(0x9fb2, 32), .. m.AsSpan(0xafb0, 0x230), .. m.AsSpan(0x1f31, 8), .. m.AsSpan(0x4ff000, 0x60), .. SHA256.HashData(m.AsSpan(0x400000, size)), .. log];
            digest.AppendData(output);
            if (cf) failed++; else loaded++;
            string hex = Convert.ToHexStringLower(SHA256.HashData(output))[..10];
            if (hex != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            if (System.Environment.GetEnvironmentVariable("DEBUG_CASE") == count.ToString()) GD.Print("CSHARP " + Convert.ToHexStringLower(output));
            count++;
        }
        GD.Print($"Map init: first mismatch {firstMismatch}; {loaded} loaded, {failed} failed");
        var summary = root.GetProperty("results").GetProperty("mapinit");
        Check(count == summary.GetProperty("case_count").GetInt32() && loaded > 150 && failed > 20, $"Campaign map load reference coverage ({count} cases, {loaded} loaded, {failed} failed)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Campaign map window load LE:1 1A24E matches original x86");
    }
}
