using Godot;
using Northwind;
using System.Buffers.Binary;
using System.Reflection;
using System.Text.Json;

public partial class TestRunner
{
    /// <summary>The mode «ai-maps» (docs/ai-maps.md): the maps 1 to 10 go 15000 updates (14 minutes) without the player as the machine code does (tools/verify_ai_maps.py): the random bytes, all the records of the pool, the fog and the buildings the AI lays.</summary>
    private void AiMapsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/ai-maps.json"); var root = fixture.RootElement; int updates = root.GetProperty("updates").GetInt32(), every = root.GetProperty("digest_every").GetInt32(), previous = MapAssets.Current;
        string only = System.Environment.GetEnvironmentVariable("AI_MAP") ?? "";
        try
        {
            foreach (var row in root.GetProperty("rows").EnumerateArray())
            {
                int map = row.GetProperty("map").GetInt32(); if (only != "" && only != map.ToString()) continue;
                var (random, records, laid) = AiMap(row, updates, every); string expected = row.GetProperty("laid").GetRawText(); GD.Print($"ai-maps: map {map}: random {random}, records {records} of {updates}");
                Check(random == updates && records == updates, $"Map {map} goes as the original for {updates} updates: random {random}, records {records}"); Check(laid == expected, $"Map {map}: the AI lays {laid}, in the original {expected}");
            }
        }
        finally { MapAssets.Current = previous; }
    }

    /// <summary>The world of the stand of tools/verify_ai_maps.py: the scenario of the map without the adapters of the port, the three random indices at 0; <paramref name="sound"/>: the armies loaded with their FX files, 1416B takes its byte.</summary>
    private static Skirmish AiBattle(int map, byte owner, bool sound)
    {
        MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
        var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), SkirmishMain.CampaignRules(scenario, owner))
            { ImprovedAi = false, FrameBudgetMs = 0, SearchTimeLimitMs = 0, FlowAdapters = false, PlainPaths = true, NoDebris = true, NoSound = !sound, TreeKillPercent = 0 };
        SkirmishMain.StartTweaks(battle); (sound ? Skirmish.VoiceWithSound : Skirmish.VoiceWithoutSound).CopyTo(battle.VoicePhase, 0);
        battle.SeedForTest(0, 0); typeof(Skirmish).GetField("_aiRandom3", BindingFlags.NonPublic | BindingFlags.Instance)!.SetValue(battle, (byte)0); return battle;
    }

    private static (int Random, int Records, string Laid) AiMap(JsonElement row, int updates, int every)
    {
        using var battle = AiBattle(row.GetProperty("map").GetInt32(), row.GetProperty("owner").GetByte(), false);
        byte[] rng = Convert.FromHexString(row.GetProperty("rng").GetString()!); int random = 0, records = 0; bool parted = false, apart = false; var laid = new List<string>(); var known = battle.Actors.Select(a => a.Id).ToHashSet();
        for (int n = 1; n <= updates; n++)
        {
            battle.Advance(1 / battle.Rules.TicksPerSecond);
            if (!parted && battle.RandomIndices.AsSpan().SequenceEqual(rng.AsSpan((n - 1) * 3, 3))) random = n; else parted = true;
            foreach (var a in battle.Actors) if (known.Add(a.Id) && a.Structure && (a.Record[0], a.Record[14]) != (1, 18)) laid.Add($"[{n},{a.Record[3]},{a.Record[0]},{a.Record[14]},{BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(4)) >> 5},{BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(8)) >> 5}]");
            if (n % every == 0) { if (!apart && BuildEventsDigest(battle, true) == row.GetProperty("digests")[n / every - 1].GetString()) records = n; else apart = true; }
        }
        return (random, records, "[" + string.Join(",", laid) + "]");
    }
}
