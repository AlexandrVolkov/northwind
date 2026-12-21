using Northwind;
using Godot;
using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

public partial class TestRunner
{
    private static uint RevisitU(byte[] ds, int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
    private static Dictionary<string, uint> RevisitProbe(byte[] ds, int player)
    {
        uint U(int at) => RevisitU(ds, at);
        int owner = Enumerable.Range(0, ds[0x6c6]).First(a => U(0x988 + a * 245) != U(0x983 + a * 245));
        int obj = (int)(U(0x6aa) + U(0x988 + owner * 245));
        return new() { ["money"] = U(0x97a + player * 245 + 0x18), ["health"] = ds[obj + 25],
            ["fog"] = ds[(int)U(0x18da)], ["cell"] = U((int)U(0x18ee)),
            ["population"] = U((int)U(0x6ba) + player * 0x1a35 + 0x19f1) };
    }
    private static byte[] RevisitWrite(byte[] ds, List<string> calls, byte[]? saved)
    {
        var aliases = new[] { (0x3cda, 4), (0x3cfc, 24), (0x3e87, 4), (0x9099, 19) };
        var originals = aliases.Select(x => ds.AsSpan(x.Item1, x.Item2).ToArray()).ToArray();
        foreach (var (at, length) in aliases) Array.Copy(ds, 0x10000 + at, ds, at, length);
        var dos = new ScenarioWriterDos(calls, saved);
        try { new OriginalStateWriter(ds, dos, new ScenarioSnapshot(ds)).Write(); }
        finally
        {
            Array.Copy(ds, 0x3cfc, ds, 0x13cfc, 24);
            for (int i = 0; i < aliases.Length; i++) originals[i].CopyTo(ds, aliases[i].Item1);
        }
        return dos.File ?? throw new InvalidDataException("C120 writer did not create a container");
    }
    private static IEnumerable<(string Name, int At, int Length)> RevisitBlocks(byte[] ds)
    {
        int U(int at) => (int)RevisitU(ds, at);
        int cells = U(0x18de) * U(0x18de);
        yield return ("participants", 0x97a, 0xf50); yield return ("fog", U(0x18da), cells);
        yield return ("cells", U(0x18ee), 4 * cells); yield return ("planes", U(0x18ce), 12 * cells);
        yield return ("pool", U(0x6aa), ds[0x6c6] * 65536); yield return ("routes", U(0x6b6), ds[0x6c6] * 8192);
        yield return ("extra", U(0x6b2), 0x8000); yield return ("settlements", U(0x6ba), ds[0x6c8] * 0x1a35);
        for (int a = 0; a < ds[0x6c7]; a++) { int at = 0x6ca + a * 86, start = U(at + 0x51); yield return ($"army-{a}", start, U(at) - start); }
    }
    private void CampaignRevisitChecks()
    {
        string? game = System.Environment.GetEnvironmentVariable("NORTHWIND_GAME");
        if (string.IsNullOrEmpty(game)) { GD.Print("C120 native-data replay requires NORTHWIND_GAME"); return; }
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-revisit.json");
        byte[]? saved = null; int previousPlayer = -1, count = 0;
        foreach (var row in doc.RootElement.GetProperty("rows").EnumerateArray())
        {
            var c = row.GetProperty("case"); int player = row.GetProperty("player").GetInt32();
            if (previousPlayer != player) { saved = null; previousPlayer = player; }
            var ds = new byte[0x4000000]; Array.Fill(ds, (byte)0xa5); SeedFullScenario(c, game).CopyTo(ds, 0);
            ds.AsSpan(0x200000, 0xe0000).Fill(0xa5);
            for (int i = 0x6ca; i < 0x6ca + 6 * 86; i++) ds[i] = (byte)(i * 37 + 11);
            foreach (var (at, name) in new[] { (0x180, "game.epi"), (0x1a0, "army__00.spr"), (0x1b0, "army__00.dat"), (0x1c0, "army__00.wrk"), (0x1e0, "army__00.fx"), (0x1f0, "army__00.tre") }) Encoding.ASCII.GetBytes(name + "\0").CopyTo(ds, at);
            var world = new FullScenarioFiles(game, 0, "");
            if (saved != null) world.Reload(saved, 0, "", 0x400000, false);
            var episode = OriginalScenarioLoad.LoadEpisode(ds, world, 0x10000);
            Check(!episode.Carry, $"C120 episode phase {count}"); ds[0x1972] = (byte)player;
            "save\0"u8.CopyTo(ds.AsSpan(0x2b8));
            ds[0x1cc7] = row.GetProperty("place")[0].GetByte(); ds[0x1cc8] = row.GetProperty("place")[1].GetByte();
            world.BeginPhase(0x2000000);
            bool revisited = row.GetProperty("revisited").GetBoolean();
            bool loaded = revisited ? OriginalSaveLoad.ReadMap(ds, world, 0x10000, 0x3f00000) != null
                : !OriginalScenarioLoad.Load(ds, world, 0x10000, 0x3f00000).Carry;
            Check(loaded, $"C120 loaded map {c.GetProperty("map")} from {(revisited ? "0x11" : "scenario")}");
            bool MatchProbe(string key) => RevisitProbe(ds, player).All(x => x.Value == row.GetProperty(key).GetProperty(x.Key).GetUInt32());
            Check(MatchProbe("before"), $"C120 persistent state before phase {count}");
            if (!revisited)
            {
                int map = c.GetProperty("map").GetInt32();
                Put32(ds, 0x97a + player * 245 + 0x18, (uint)(1000 + 100 * map + player));
                int owner = Enumerable.Range(0, ds[0x6c6]).First(a => RevisitU(ds, 0x988 + a * 245) != RevisitU(ds, 0x983 + a * 245));
                ds[(int)(RevisitU(ds, 0x6aa) + RevisitU(ds, 0x988 + owner * 245)) + 25] = (byte)(37 + map);
                ds[(int)RevisitU(ds, 0x18da)] ^= 0x5a;
                int cell = (int)RevisitU(ds, 0x18ee); Put32(ds, cell, RevisitU(ds, cell) ^ 0x10000);
                Put32(ds, (int)RevisitU(ds, 0x6ba) + player * 0x1a35 + 0x19f1, (uint)(3333 + map)); Put32(ds, 0x190e, 96);
            }
            Check(MatchProbe("after"), $"C120 mutation probe phase {count}");
            saved = RevisitWrite(ds, world.Calls, saved);
            Check(Convert.ToHexStringLower(SHA256.HashData(saved)) == row.GetProperty("save").GetString(), $"C120 complete multi-map container phase {count}");
            Check(world.Calls.SequenceEqual(row.GetProperty("calls").EnumerateArray().Select(x => x.GetString()!)), $"C120 DOS/DPMI service order phase {count}");
            int n = 0;
            foreach (var (name, at, length) in RevisitBlocks(ds))
            {
                var expected = row.GetProperty("blocks")[n++];
                Check(name == expected.GetProperty("name").GetString() && length == expected.GetProperty("bytes").GetInt32()
                    && Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at, length))) == expected.GetProperty("sha256").GetString(), $"C120 {name} phase {count}");
            }
            int r = ds[0x1cc8] * 4 + ds[0x1cc7], table = (int)RevisitU(ds, 0x13e87);
            Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(table + r * 0x841, 0x841))) == row.GetProperty("region").GetString(), $"C120 10CA0 snapshot phase {count}");
            Check(RevisitU(ds, 0x190e) == row.GetProperty("camera").GetUInt32() && RevisitU(ds, 0x1906) == row.GetProperty("camera_cell").GetUInt32(), $"C120 restored camera phase {count}");
            count++;
        }
        Check(count == 18, "C120 all three original maps revisited for three player slots");
    }
}
