using Godot;
using Northwind;
using System.Buffers.Binary;
using System.Reflection;
using System.Text.Json;

public partial class TestRunner
{
    /// <summary>The mode «siege» (docs/siege.md): the settlement of the player on the maps 2, 7 and 9 is besieged by a troop of the participant 3, and every world step goes as in the machine code (tools/verify_siege.py): the random bytes of all
    /// the steps and all the records of the pool every 50 steps. By the rules of the versions before 28 the streams part.</summary>
    private void SiegeStormChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/siege.json"); int every = fixture.RootElement.GetProperty("digest_every").GetInt32(), previous = MapAssets.Current, parted = 0;
        try
        {
            foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
            {
                string name = $"map {row.GetProperty("map")}, {row.GetProperty("scene").GetString()}"; int steps = row.GetProperty("steps").GetInt32();
                var (random, records) = Siege(row, every, false); GD.Print($"siege: {name}: random {random}, records {records} of {steps}");
                Check(random == steps && records == steps, $"The siege goes as the original for {steps} steps: {name}: random {random}, records {records}");
                if (Siege(row, every, true).Random < steps) parted++;
            }
            Check(parted >= 3, $"By the old rule the streams part in {parted} scenes");
        }
        finally { MapAssets.Current = previous; }
    }

    private (int Random, int Records) Siege(JsonElement row, int every, bool old)
    {
        MapAssets.Current = row.GetProperty("map").GetInt32(); byte owner = row.GetProperty("owner").GetByte(); int steps = row.GetProperty("steps").GetInt32();
        var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), SkirmishMain.CampaignRules(scenario, owner))
            { ImprovedAi = false, FrameBudgetMs = 0, SearchTimeLimitMs = 0, FlowAdapters = false, PlainPaths = true, NoDebris = true };   // the exceptions the user asked for are off: docs/flow.md, docs/route-circles.md, the debris of docs/building-animation.md
        SkirmishMain.StartTweaks(battle); battle.Rules.OldSiege = old; Skirmish.VoiceWithoutSound.CopyTo(battle.VoicePhase, 0);
        battle.SendMessage(5, 3, owner);
        var actors = new List<SkirmishActor>();
        foreach (var a in row.GetProperty("actors").EnumerateArray())
        {
            int k = a.GetProperty("k").GetInt32(), slot = a.GetProperty("slot").GetInt32(); byte[] raw = Convert.FromHexString(a.GetProperty("raw").GetString()!);
            var actor = battle.Actors.FirstOrDefault(o => k == 2 && o.Record[3] == slot && o.Record[0] == 2 && o.Record[14] == 2) ?? battle.SpawnForTest(k, new(a.GetProperty("x").GetInt32(), a.GetProperty("y").GetInt32()), battle.TeamOfSlot(slot));
            Check(actor.Record[3] == slot && actor.Record.AsSpan(4, 8).SequenceEqual(raw.AsSpan(4, 8)) && actor.Record[13] == raw[13], $"The place, the plane of the template {k}, map {MapAssets.Current}");
            actor.Record.AsSpan(0x10, 4).CopyTo(raw.AsSpan(0x10)); if (raw.Length >= 0x2c && !actor.Structure) actor.Record.AsSpan(0x28, 4).CopyTo(raw.AsSpan(0x28));
            BinaryPrimitives.WriteUInt32LittleEndian(raw.AsSpan(0x1c), actor.Structure ? BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(0x1c)) : 0);
            raw.CopyTo(actor.Record, 0);
            if (a.GetProperty("goal") is { ValueKind: JsonValueKind.Number } goal) { actor.Target = actors[goal.GetInt32()].Id; BinaryPrimitives.WriteUInt32LittleEndian(actor.Record.AsSpan(0x1c), actor.Target); }
            actors.Add(actor);
        }
        var third = typeof(Skirmish).GetField("_aiRandom3", BindingFlags.NonPublic | BindingFlags.Instance)!; var start = row.GetProperty("start");
        battle.SeedForTest(start[0].GetByte(), start[1].GetByte()); third.SetValue(battle, start[2].GetByte());
        byte[] rng = Convert.FromHexString(row.GetProperty("rng").GetString()!); int random = 0, records = 0; bool parted = false, apart = false;
        battle.ArrivalSteps(steps, i =>
        {
            if (!parted && battle.RandomIndices.AsSpan(0, 2).SequenceEqual(rng.AsSpan(i * 3, 2))) random = i + 1; else parted = true;
            if ((i + 1) % every == 0) { if (!apart && BuildEventsDigest(battle) == row.GetProperty("digests")[(i + 1) / every - 1].GetString()) records = i + 1; else apart = true; }
            third.SetValue(battle, rng[i * 3 + 2]);   // the stand has no sound: 1416B takes no byte there
        });
        return (random, records);
    }
}
