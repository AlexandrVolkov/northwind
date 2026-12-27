using Godot;
using Northwind;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

public partial class TestRunner
{
    /// <summary>The mode «world-sounds» (docs/world-sounds.md): on the maps 1 to 10 the port plays the sounds of the machine code for 15000 updates (tools/verify_world_sounds.py): the bank, the number, the cell and the order, with the third random
    /// stream they draw from and all the records of the pool. SOUND_MAP takes one map, SOUND_LINES=file writes its sounds in the lines of the tool.</summary>
    private void WorldSoundsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/world-sounds.json"); var root = fixture.RootElement; int updates = root.GetProperty("updates").GetInt32(), every = root.GetProperty("digest_every").GetInt32(), previous = MapAssets.Current;
        string only = System.Environment.GetEnvironmentVariable("SOUND_MAP") ?? "", file = System.Environment.GetEnvironmentVariable("SOUND_LINES") ?? "";
        try
        {
            foreach (var row in root.GetProperty("rows").EnumerateArray())
            {
                int map = row.GetProperty("map").GetInt32(); if (only != "" && only != map.ToString()) continue;
                using var battle = AiBattle(map, row.GetProperty("owner").GetByte(), true);
                var files = (List<string>)typeof(Skirmish).GetField("_armyFiles", BindingFlags.NonPublic | BindingFlags.Instance)!.GetValue(battle)!; int streams = 0, records = 0; bool parted = false, apart = false;
                var random = new StringBuilder(); var lines = new List<string>(); var all = new List<string>(); var counts = new SortedDictionary<(int Bank, int Id), int>();
                for (int n = 1; n <= updates; n++)
                {
                    battle.Sounds.Clear(); battle.Advance(1 / battle.Rules.TicksPerSecond); random.Append(Convert.ToHexStringLower(battle.RandomIndices));
                    foreach (var s in battle.Sounds) { int bank = s.Bank == "WORK.FX" ? 255 : files.IndexOf(s.Bank.Replace(".FX", ".DAT")); lines.Add($"{n} {bank} {s.Id} {(int)s.Position.X >> 5} {(int)s.Position.Y >> 5}"); counts[(bank, s.Id)] = counts.GetValueOrDefault((bank, s.Id)) + 1; }
                    if (n % every != 0) continue;
                    string own = Convert.ToHexStringLower(SHA256.HashData(Encoding.ASCII.GetBytes(string.Join("\n", lines.Prepend(random.ToString())))))[..16]; if (file != "") all.AddRange(lines); random.Clear(); lines.Clear();
                    if (!parted && own == row.GetProperty("streams")[n / every - 1].GetString()) streams = n; else parted = true;
                    if (!apart && BuildEventsDigest(battle, true) == row.GetProperty("records")[n / every - 1].GetString()) records = n; else apart = true;
                }
                if (file != "") File.WriteAllLines(file, all);
                string heard = "[" + string.Join(",", counts.Select(c => $"[{c.Key.Bank},{c.Key.Id},{c.Value}]")) + "]", expected = row.GetProperty("sounds").GetRawText(); GD.Print($"world-sounds: map {map}: sounds {streams}, records {records} of {updates}; {counts.Values.Sum()} sounds");
                Check(streams == updates && records == updates, $"Map {map} sounds as the original for {updates} updates: sounds {streams}, records {records}"); Check(heard == expected, $"Map {map}: {heard}, in the original {expected}");
            }
        }
        finally { MapAssets.Current = previous; }
    }
}
