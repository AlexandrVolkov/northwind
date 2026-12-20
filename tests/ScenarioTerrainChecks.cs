using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private static byte[] TerrainOriginalFile(string game, string name)
    {
        // DOS accepts the padded base name stored in SCN ("map_1   .map").
        int dot = name.IndexOf('.');
        if (dot >= 0) name = name[..dot].TrimEnd(' ') + name[dot..];
        return File.ReadAllBytes(Path.Combine(game, name.ToUpperInvariant()));
    }

    private void ScenarioTerrainChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/scenario-terrain.json");
        string? game = Environment.GetEnvironmentVariable("NORTHWIND_GAME");
        if (!string.IsNullOrEmpty(game))
            foreach (var source in fixture.RootElement.GetProperty("sources").EnumerateObject())
                Check(Convert.ToHexStringLower(SHA256.HashData(TerrainOriginalFile(game, source.Name))) == source.Value.GetString(), $"37F5 source {source.Name}");
        int count = 0;
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            var c = row.GetProperty("case");
            if (c.GetProperty("kind").GetString() == "real" && string.IsNullOrEmpty(game)) continue;
            var world = new TerrainFiles(c, game);
            var ds = new byte[0x600000];
            Array.Fill(ds, (byte)0xa5);
            for (int i = 0; i < 0x4000; i++) ds[i] = (byte)(i * 37 + 11);
            int header = c.GetProperty("moved").GetBoolean() ? 0x38000 : 0x30000;
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x696), header);
            world.Scn.AsSpan(0, Math.Min(1024, world.Scn.Length)).CopyTo(ds.AsSpan(header));
            var result = OriginalScenarioTerrain.Load(ds, world);
            Check(result.Error == row.GetProperty("error").GetUInt32() && result.Carry == row.GetProperty("carry").GetBoolean(), $"37F5 result {count}");
            Check(world.Calls.SequenceEqual(row.GetProperty("calls").EnumerateArray().Select(x => x.GetString()!)), $"37F5 files and allocation {count}");
            int block = 0;
            foreach (var (at, length) in new[] { (0, 0x4000), (header, 0x1200), (0x400000, 0x180000) })
                Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at, length))) == row.GetProperty("hashes")[block++].GetString(), $"37F5 memory {count}/{block}");
            count++;
        }
        Check(count == (string.IsNullOrEmpty(game) ? 19 : 31), "37F5 case count");
    }

    private sealed class TerrainFiles : IScenarioObjectWorld
    {
        private readonly JsonElement _case;
        private readonly string? _game;
        private readonly Dictionary<string, byte[]> _files = [];
        public readonly List<string> Calls = [];
        public readonly byte[] Scn;

        public TerrainFiles(JsonElement c, string? game)
        {
            _case = c; _game = game;
            int map = c.GetProperty("map").GetInt32();
            if (c.GetProperty("kind").GetString() == "real")
            {
                Scn = TerrainOriginalFile(game!, $"scena_{map:00}.scn");
                return;
            }
            Scn = new byte[20]; Scn[0] = 1; Scn[1] = 5;
            System.Text.Encoding.ASCII.GetBytes("unit.map").CopyTo(Scn, 2);
            int w = c.GetProperty("width").GetInt32(), h = c.GetProperty("height").GetInt32(), n = c.GetProperty("segments").GetInt32();
            var mp = Pattern(25 + 4 * (w & 255) * (h & 255), map);
            mp.AsSpan(4, 13).Clear(); System.Text.Encoding.ASCII.GetBytes("unit.seg").CopyTo(mp, 4);
            BinaryPrimitives.WriteInt32LittleEndian(mp.AsSpan(17), w);
            BinaryPrimitives.WriteInt32LittleEndian(mp.AsSpan(21), h);
            var seg = Pattern(21 + n * 1033, map + 11);
            BinaryPrimitives.WriteInt32LittleEndian(seg.AsSpan(4), n);
            int cut = c.GetProperty("map_cut").GetInt32();
            if (cut != 0) Array.Resize(ref mp, Math.Max(25, mp.Length - cut));
            cut = c.GetProperty("segment_cut").GetInt32();
            if (cut != 0) Array.Resize(ref seg, Math.Max(21, seg.Length - cut));
            _files.Add("unit.map", mp); _files.Add("unit.seg", seg);
            _files.Remove(c.GetProperty("missing").GetString()!);
        }

        private static byte[] Pattern(int length, int seed)
        {
            var data = new byte[length];
            for (int i = 0; i < length; i++) data[i] = (byte)(i * 73 + seed * 17 + (i >> 8));
            return data;
        }

        public byte[]? ReadFile(string name)
        {
            name = name.ToLowerInvariant(); Calls.Add("O:" + name);
            return _case.GetProperty("kind").GetString() == "real" ? TerrainOriginalFile(_game!, name) : _files.GetValueOrDefault(name);
        }

        public ScenarioAllocation? Allocate(uint bytes)
        {
            Calls.Add($"A:{bytes}");
            return _case.GetProperty("fail_alloc").GetBoolean() ? null :
                new(_case.GetProperty("moved").GetBoolean() ? 0x440000u : 0x400000u, 0x76543210);
        }
    }
}
