using Godot;
using Northwind;
using System.Buffers.Binary;
using System.Reflection;
using System.Text.Json;

public partial class TestRunner
{
    /// <summary>The mode «player-maps» (docs/player-maps.md): a troop of the player with a leader stands near the castle of an enemy or attacks it, and a big one attacks the settlement, on the maps 2 to 9, and every update goes as in the machine code (tools/verify_player_maps.py): the random bytes, all the records of the pool and the fog. PLAYER_MAP=3 takes one map.</summary>
    private void PlayerMapsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/player-maps.json"); var root = fixture.RootElement; int every = root.GetProperty("digest_every").GetInt32(), previous = MapAssets.Current;
        string only = System.Environment.GetEnvironmentVariable("PLAYER_MAP") ?? "";
        try
        {
            foreach (var row in root.GetProperty("rows").EnumerateArray())
            {
                int updates = row.GetProperty("updates").GetInt32(); string name = $"map {row.GetProperty("map").GetInt32()}, {row.GetProperty("scene").GetString()}"; if (only != "" && !name.StartsWith("map " + only)) continue;
                var (random, records) = PlayerMap(row, updates, every); GD.Print($"player-maps: {name}: random {random}, records {records} of {updates}");
                Check(random == updates && records == updates, $"With the troop of the player it goes as the original for {updates} updates: {name}: random {random}, records {records}");
            }
            if (only == "")
            {
                foreach (var (map, scene) in new[] { (2, "attack"), (3, "ore") })
                {
                    var row = root.GetProperty("rows").EnumerateArray().First(r => r.GetProperty("map").GetInt32() == map && r.GetProperty("scene").GetString() == scene);
                    int length = row.GetProperty("updates").GetInt32(); var (random, records) = PlayerMap(row, length, every, true); Check(random < length && records < length, $"By the old rules map {map}, {scene} goes another way: random {random}, records {records}");
                }
            }
        }
        finally { MapAssets.Current = previous; }
    }

    private (int Random, int Records) PlayerMap(JsonElement row, int updates, int every, bool old = false)
    {
        MapAssets.Current = row.GetProperty("map").GetInt32(); byte owner = row.GetProperty("owner").GetByte(); var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), SkirmishMain.CampaignRules(scenario, owner))
            { ImprovedAi = false, FrameBudgetMs = 0, SearchTimeLimitMs = 0, FlowAdapters = false, PlainPaths = true, NoDebris = true, NoSound = true, NoDefeat = true, TreeKillPercent = 0 };
        battle.Rules.OldPlayerMaps = battle.Rules.OldHordeOre = old; SkirmishMain.StartTweaks(battle); Skirmish.VoiceWithoutSound.CopyTo(battle.VoicePhase, 0); battle.SendMessage(5, row.GetProperty("enemy").GetByte(), owner); for (int slot = 0; slot < 8; slot++) battle.ClearMessage(owner, slot, 5);   // the stand calls F000 alone: a message of war would end the invincible (154E)
        battle.SyncObjectPool(); var places = battle.Actors.Where(a => a.PoolRecord >= 0).ToDictionary(a => a.PoolRecord);
        foreach (var a in row.GetProperty("actors").EnumerateArray())
        {
            int k = a.GetProperty("k").GetInt32(); byte[] raw = Convert.FromHexString(a.GetProperty("raw").GetString()!);
            var actor = battle.SpawnForTest(k, new(a.GetProperty("x").GetInt32(), a.GetProperty("y").GetInt32()), battle.TeamOfSlot(a.GetProperty("slot").GetInt32()), a.GetProperty("army").GetInt32() == 1 ? "ARMY__01.DAT" : "ARMY__02.DAT"); places[a.GetProperty("place").GetInt32()] = actor;
            Check(actor.Record[3] == a.GetProperty("slot").GetInt32() && actor.Record.AsSpan(4, 8).SequenceEqual(raw.AsSpan(4, 8)) && actor.Record[13] == raw[13], $"The place, the plane of the template {k}, map {MapAssets.Current}");
            actor.Record.AsSpan(0x10, 4).CopyTo(raw.AsSpan(0x10)); if (raw.Length >= 0x2c) actor.Record.AsSpan(0x28, 4).CopyTo(raw.AsSpan(0x28));
            bool ordered = BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(0x1c)) != 0; var goal = places[a.GetProperty("goal").GetInt32()]; BinaryPrimitives.WriteUInt32LittleEndian(raw.AsSpan(0x1c), ordered ? goal.Id : 0); raw.CopyTo(actor.Record, 0); if (ordered) actor.Target = goal.Id;
        }
        var third = typeof(Skirmish).GetField("_aiRandom3", BindingFlags.NonPublic | BindingFlags.Instance)!; var start = row.GetProperty("start"); battle.SeedForTest(start[0].GetByte(), start[1].GetByte()); third.SetValue(battle, start[2].GetByte());
        byte[] rng = Convert.FromHexString(row.GetProperty("rng").GetString()!); int random = 0, records = 0; bool parted = false, apart = false;
        for (int n = 1; n <= updates; n++)
        {
            battle.Advance(1 / battle.Rules.TicksPerSecond);
            if (!parted && battle.RandomIndices.AsSpan().SequenceEqual(rng.AsSpan((n - 1) * 3, 3))) random = n; else parted = true;
            if (n % every == 0) { if (!apart && BuildEventsDigest(battle, true) == row.GetProperty("digests")[n / every - 1].GetString()) records = n; else apart = true; }
        }
        return (random, records);
    }
}
