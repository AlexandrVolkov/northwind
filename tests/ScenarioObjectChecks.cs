using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioObjectChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/scenario-objects.json");
        string? game = Environment.GetEnvironmentVariable("NORTHWIND_GAME");
        if (!string.IsNullOrEmpty(game))
            foreach (var source in fixture.RootElement.GetProperty("sources").EnumerateObject())
                Check(Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(Path.Combine(game, source.Name.ToUpperInvariant())))) == source.Value.GetString(),
                    $"2DF8 source {source.Name}");
        int count = 0;
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            var c = row.GetProperty("case");
            if (c.GetProperty("kind").GetString() == "real" && string.IsNullOrEmpty(game)) continue;
            var ds = new byte[0x500000];
            Array.Fill(ds, (byte)0xa5);
            for (int i = 0; i < 0x4000; i++) ds[i] = (byte)(i * 37 + 11);
            void Put(int at, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at), value);
            void Name(int at, string name) => Encoding.ASCII.GetBytes(name + "\0\0").CopyTo(ds, at);
            Name(0x190, "scena_01.scn"); Name(0x1f0, "army__00.tre"); Name(0x210, "color_00.tab");
            Put(0x696, 0x30000);
            ds[0x1ec5] = c.GetProperty("map").GetByte();
            ds[0x6c7] = c.GetProperty("armies").GetByte();
            for (int army = 0; army < ds[0x6c7]; army++)
            {
                int at = 0x6ca + army * 86;
                ds[at + 8] = (byte)army;
                for (int j = 1; j <= 16; j++) Put(at + 0x11 + j * 4, (uint)(0x200000 + army * 0x10000 + (j - 1) * 0x800));
            }
            var world = new ScenarioFiles(c, game);
            var result = OriginalScenarioObjects.Load(ds, world);
            Check(result.Error == row.GetProperty("error").GetUInt32() && result.Carry == row.GetProperty("carry").GetBoolean(), $"2DF8 result {count}");
            Check(world.Calls.SequenceEqual(row.GetProperty("calls").EnumerateArray().Select(x => x.GetString()!)), $"2DF8 files and allocation {count}");
            int block = 0;
            foreach (var (at, length) in new[] { (0, 0x4000), (0x30000, 0x1200), (0x400000, 0xc0000), (0x200000, 0x60000) })
                Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at, length))) == row.GetProperty("hashes")[block++].GetString(), $"2DF8 memory {count}/{block}");
            count++;
        }
        Check(count == (string.IsNullOrEmpty(game) ? 25 : 37), "2DF8 case count");
    }

    private sealed class ScenarioFiles : IScenarioObjectWorld
    {
        private readonly JsonElement _case;
        private readonly string? _game;
        private readonly Dictionary<string, byte[]> _files = [];
        public readonly List<string> Calls = [];

        public ScenarioFiles(JsonElement c, string? game)
        {
            _case = c; _game = game;
            if (c.GetProperty("kind").GetString() == "real") return;
            int map = c.GetProperty("map").GetInt32(), n = c.GetProperty("players").GetInt32();
            var scn = Pattern(20 + n * 114, map);
            scn[0] = (byte)n; scn[1] = 5;
            for (int i = 0; i < n; i++)
            {
                int at = 20 + 114 * i;
                scn[at] = (byte)i; scn[at + 1] = (byte)(i % 3);
                scn.AsSpan(at + 2, 13).Clear();
                Encoding.ASCII.GetBytes($"p{i:00}.obe").CopyTo(scn, at + 2);
                _files.Add($"color_{i:00}.tab", Pattern(c.GetProperty("color_size").GetInt32(), i + 30));
                _files.Add($"p{i:00}.obe", Pattern(c.GetProperty("object_size").GetInt32(), i + 60));
            }
            _files.Add($"scena_{map:00}.scn", scn);
            for (int i = 0; i < c.GetProperty("armies").GetInt32(); i++)
                _files.Add($"army__{i:00}.tre", Pattern(18 + i * 97, i + 90));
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
            name = name.ToLowerInvariant();
            Calls.Add("O:" + name);
            if (_case.GetProperty("kind").GetString() != "real") return _files.GetValueOrDefault(name);
            string path = Path.Combine(_game!, name.ToUpperInvariant());
            return File.Exists(path) ? File.ReadAllBytes(path) : null;
        }

        public ScenarioAllocation? Allocate(uint bytes)
        {
            Calls.Add($"A:{bytes}");
            return _case.GetProperty("fail_alloc").GetBoolean() ? null : new(0x400000, 0x76543210);
        }
    }
}
