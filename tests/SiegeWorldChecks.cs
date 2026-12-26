using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void SiegeWorldChecks()
    {
        RunSiege(false);
        RunSiege(true);
    }

    private void RunSiege(bool assault)
    {
        string arena = assault ? "siege-assault" : "siege-world";
        using var fixture = GameData.Read<JsonDocument>($"res://tests/fixtures/{arena}.json");
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        int previous = MapAssets.Current;
        var rows = new List<object>();
        var paths = new List<object>();
        var arrows = new List<object>();
        try
        {
            foreach (var row in fixture.RootElement.EnumerateArray())
            {
                int map = MapAssets.Current = row.GetProperty("map").GetInt32();
                byte owner = row.GetProperty("owner").GetByte();
                var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario,
                    templates, SkirmishMain.CampaignRules(scenario, owner))
                    { ImprovedAi = false, FrameBudgetMs = 0, SearchTimeLimitMs = 0 };
                SkirmishMain.StartTweaks(battle);
                battle.SendMessage(5, 3, owner);
                Check(battle.Diplomacy.Relations[owner,3] == 2 && battle.Diplomacy.Relations[3,owner] == 2,
                    $"C132 war with slot 3 on map {map}");
                var actors = new List<SkirmishActor>();
                foreach (var a in row.GetProperty("actors").EnumerateArray())
                {
                    int k = a.GetProperty("k").GetInt32(), slot = a.GetProperty("slot").GetInt32();
                    var actor = k == 2 && map != 2
                        ? battle.Actors.Single(o => o.Record[3] == owner && o.Record[0] == 2 && o.Record[14] == 2)
                        : battle.SpawnForTest(k,new(a.GetProperty("x").GetInt32(),a.GetProperty("y").GetInt32()),battle.TeamOfSlot(slot));
                    var raw = Convert.FromHexString(row.GetProperty("loaded")[actors.Count].GetString()!);
                    Check(actor.Record[3] == slot && actor.Record[14] == k &&
                        actor.Record.AsSpan(4,8).SequenceEqual(raw.AsSpan(4,8)), $"C132 slot, kind and position {map}/{k}");
                    if (k != 2 || map == 2)
                    {
                        var local = actor.Record;
                        local.AsSpan(16,4).CopyTo(raw.AsSpan(16));
                        if (!actor.Structure) local.AsSpan(40,4).CopyTo(raw.AsSpan(40));
                        raw.CopyTo(local,0);
                    }
                    actors.Add(actor);
                }
                if (assault)
                {
                    uint gate = row.GetProperty("actors")[1].GetProperty("ref").GetUInt32();
                    foreach (var actor in actors.Skip(3))
                    {
                        var target = actor.Record.AsSpan(0x1c, 4);
                        Check(BitConverter.ToUInt32(target) == gate && (actor.Record[20] & 0xf8) == 0x50,
                            $"C132 initial gate attack {map}/{actor.Id}");
                        actor.Target = actors[1].Id;
                        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(target, actor.Target);
                    }
                }
                battle.SeedForTest(row.GetProperty("rng")[0].GetByte(),row.GetProperty("rng")[1].GetByte());
                string[] Snapshot() => actors.Select(a=>Convert.ToHexString(a.Record)).ToArray();
                var loaded = Snapshot();
                var frames = new List<string[]>();
                var events = new List<long[]>();
                var fields = new int[] {3,20,25,28};
                long[] State() => actors.SelectMany(a => fields.Select(o => o==28 ?
                    (long)BitConverter.ToUInt32(a.Record,o) : a.Record[o])).ToArray();
                var prior = State();
                battle.ArrivalSteps(1500, i =>
                {
                    if (assault && i < 50)
                        paths.Add(new { map, step = i + 1, xy = actors.Skip(3).Select(a =>
                            new[] { BitConverter.ToInt32(a.Record, 4), BitConverter.ToInt32(a.Record, 8) }).ToArray() });
                    if (assault && i < 50)
                        foreach (var arrow in battle.Arrows)
                            arrows.Add(new[] { map, i + 1, BitConverter.ToInt32(arrow, 7), BitConverter.ToInt32(arrow, 12),
                                BitConverter.ToInt32(arrow, 24), BitConverter.ToInt32(arrow, 28) });
                    var now = State();
                    for (int j=0;j<now.Length;j++)
                        if (now[j]!=prior[j]) events.Add([i+1,j/4,fields[j%4],prior[j],now[j]]);
                    prior = now;
                    if ((i+1)%50==0) frames.Add(Snapshot());
                });
                Check(frames.Count==30 && battle.UpdatesRun==750,$"C132 map {map} 1500 steps");
                rows.Add(new { map, ids=actors.Select(a=>a.Id).ToArray(), loaded, frames, events });
            }
            Check(rows.Count==3,"C132 three arenas");
            var path=Godot.ProjectSettings.GlobalizePath(assault ? "res://build/siege-assault-port.json" : "res://build/siege-port.json");
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            File.WriteAllText(path,JsonSerializer.Serialize(rows));
            if (assault)
                File.WriteAllText(Path.Combine(Path.GetDirectoryName(path)!, "siege-arrows.json"), JsonSerializer.Serialize(arrows));
            if (assault)
                File.WriteAllText(Path.Combine(Path.GetDirectoryName(path)!, "siege-paths.json"), JsonSerializer.Serialize(paths));
        }
        finally { MapAssets.Current=previous; }
    }
}
