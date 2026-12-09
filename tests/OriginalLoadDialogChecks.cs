using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    private sealed class LoadDialogReplay(byte[] m, JsonElement c, List<byte> log) : ILoadDialogWorld
    {
        public void Lock() => log.Add((byte)'L');
        public void Message(uint eax) { log.Add((byte)'M'); log.AddRange(BitConverter.GetBytes(eax)); }
        public bool Stage(int which, ref uint eax)
        {
            log.Add((byte)'S'); log.Add((byte)which); bool cf = c.GetProperty("cf")[which].GetBoolean();
            eax = cf ? (uint)c.GetProperty("junk")[which].GetInt64() : 0x400000u; return cf;
        }
        public bool Finish(uint eax) { log.Add((byte)'F'); log.AddRange(BitConverter.GetBytes(eax)); return c.GetProperty("cf")[3].GetBoolean(); }
        public void Failed() => log.Add((byte)'X');
        public void Close() => log.Add((byte)'C');
        public void Reset() => log.Add((byte)'R');
        public void Field(uint eax, uint esi, uint ebx) { log.Add((byte)'N'); log.AddRange(BitConverter.GetBytes(eax)); log.AddRange(BitConverter.GetBytes(esi)); log.AddRange(BitConverter.GetBytes(ebx & 0xffff)); }
        public void Handler(int kind) { log.Add((byte)'H'); log.Add((byte)kind); }
    }

    /// <summary>Replays tests/fixtures/load-dialog.json (tools/verify_load_dialog.py): LE:1 12E57, the dialog that finds a record to load.</summary>
    private void OriginalLoadDialogChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/load-dialog.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, loaded = 0, failed = 0;
        var m = new byte[0x500000];
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            Array.Clear(m, 0, 0x10000); Array.Clear(m, 0x400000, 0x100);
            int i = 0; foreach (var b in c.GetProperty("page").EnumerateArray()) m[0x400000 + i++] = (byte)b.GetInt32();
            m[0x400030] = (byte)c.GetProperty("kind").GetInt32();
            i = 0; foreach (var b in c.GetProperty("globals").EnumerateArray()) m[0x9090 + i++] = (byte)b.GetInt32();
            m[0x9091] = (byte)(c.GetProperty("on").GetBoolean() ? 1 : 0);
            var log = new List<byte>();
            bool cf = OriginalLoadDialog.Run(m, new LoadDialogReplay(m, c, log));
            if (cf) failed++; else loaded++;
            byte[] output = [.. BitConverter.GetBytes(cf ? 1u : 0u), .. m.AsSpan(0x69e4, 8), .. m.AsSpan(0x9090, 0x40), .. log];
            digest.AppendData(output);
            string hex = Convert.ToHexStringLower(SHA256.HashData(output))[..10];
            if (hex != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            if (System.Environment.GetEnvironmentVariable("DEBUG_CASE") == count.ToString()) GD.Print("CSHARP " + Convert.ToHexStringLower(output));
            count++;
        }
        GD.Print($"Load dialog: first mismatch {firstMismatch}; {loaded} loaded, {failed} failed");
        var summary = root.GetProperty("results").GetProperty("dialog");
        Check(count == summary.GetProperty("case_count").GetInt32() && loaded > 60 && failed > 60, $"Load dialog reference coverage ({count} cases, {loaded} loaded, {failed} failed)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Load dialog LE:1 12E57 matches original x86");
    }
}
