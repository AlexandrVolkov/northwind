using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioResourceChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/scenario-resources.json");
        string? game = Environment.GetEnvironmentVariable("NORTHWIND_GAME");
        if (!string.IsNullOrEmpty(game))
            foreach (var source in fixture.RootElement.GetProperty("sources").EnumerateObject())
                Check(Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(Path.Combine(game, source.Name.ToUpperInvariant())))) == source.Value.GetString(), $"3B23 source {source.Name}");
        int count = 0;
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            var c = row.GetProperty("case");
            if (c.GetProperty("kind").GetString() == "real" && string.IsNullOrEmpty(game)) continue;
            var ds = new byte[0x800000];
            Array.Fill(ds, (byte)0xa5);
            for (int i = 0; i < 0xa000; i++) ds[i] = (byte)(i * 37 + 11);
            Encoding.ASCII.GetBytes("work.spr\0").CopyTo(ds, 0x168);
            Encoding.ASCII.GetBytes("work.fx\0").CopyTo(ds, 0x254);
            ds[0x9090] = c.GetProperty("sound").GetByte();
            var world = new ScenarioResourceFiles(c, game);
            var result = OriginalScenarioResources.Load(ds, world);
            Check(result.Error == row.GetProperty("error").GetUInt32() && result.Carry == row.GetProperty("carry").GetBoolean(), $"3B23 result {count}");
            Check(world.Calls.SequenceEqual(row.GetProperty("calls").EnumerateArray().Select(x => x.GetString()!)), $"3B23 files, allocation and memory lock {count}");
            int block = 0;
            foreach (var (at, length) in new[] { (0, 0xa000), (0x400000, 0x300000) })
                Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at, length))) == row.GetProperty("hashes")[block++].GetString(), $"3B23 memory {count}/{block}");
            count++;
        }
        Check(count == (string.IsNullOrEmpty(game) ? 25 : 27), "3B23 case count");
    }

    private sealed class ScenarioResourceFiles : IScenarioObjectWorld, IScenarioMemoryLock
    {
        private readonly JsonElement _case;
        private readonly Dictionary<string, byte[]> _files = [];
        private readonly Dictionary<string, int> _seen = [];
        public readonly List<string> Calls = [];

        public ScenarioResourceFiles(JsonElement c, string? game)
        {
            _case = c;
            foreach (string name in new[] { "work.spr", "work.fx" })
            {
                byte[] data;
                if (c.GetProperty("kind").GetString() == "real") data = File.ReadAllBytes(Path.Combine(game!, name.ToUpperInvariant()));
                else
                {
                    int length = c.GetProperty(name == "work.spr" ? "sprite_size" : "sound_size").GetInt32();
                    int seed = c.GetProperty("seed").GetInt32() + (name == "work.spr" ? 0 : 11);
                    data = new byte[length];
                    for (int i = 0; i < length; i++) data[i] = (byte)(i * 73 + seed * 17 + (i >> 8));
                }
                _files.Add(name, data);
            }
            _files.Remove(c.GetProperty("missing").GetString()!);
        }

        public byte[]? ReadFile(string name)
        {
            name = name.ToLowerInvariant(); Calls.Add("O:" + name);
            int n = _seen.GetValueOrDefault(name) + 1; _seen[name] = n;
            return name == _case.GetProperty("vanish").GetString() && n > 1 ? null : _files.GetValueOrDefault(name);
        }

        public ScenarioAllocation? Allocate(uint bytes)
        {
            Calls.Add($"A:{bytes}");
            return _case.GetProperty("fail_alloc").GetBoolean() ? null :
                new(_case.GetProperty("moved").GetBoolean() ? 0x440000u : 0x400000u, 0x76543210);
        }

        public bool LockMemory(uint address, uint bytes)
        {
            Calls.Add($"L:{address}:{bytes}");
            return !_case.GetProperty("fail_lock").GetBoolean();
        }
    }
}
