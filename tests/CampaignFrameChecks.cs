using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void CampaignFrameChecks()
    {
        using var trace = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-frames.json");
        using var floors = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-frame-floors.json");
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        int previous = MapAssets.Current;
        try
        {
            foreach (var row in trace.RootElement.EnumerateArray())
            {
                int map = MapAssets.Current = row.GetProperty("map").GetInt32();
                int player = row.GetProperty("player").GetInt32();
                var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario,
                    templates, SkirmishMain.CampaignRules(scenario, player))
                    { ImprovedAi = false, FrameBudgetMs = 0, SearchTimeLimitMs = 0 };
                SkirmishMain.StartTweaks(battle);
                int army = 0;
                foreach (var value in row.GetProperty("voice").EnumerateArray()) battle.VoicePhase[army++] = value.GetByte();
                string Fog() => Convert.ToHexStringLower(SHA256.HashData(battle.FogMap));
                byte[] Indices(JsonElement f) => f.GetProperty("rng").EnumerateArray().Select(v => v.GetByte()).ToArray();
                var loaded = row.GetProperty("loaded");
                Check(battle.RandomIndices.SequenceEqual(Indices(loaded)) && Fog() == loaded.GetProperty("fog").GetString(),
                    $"C130 map {map} loaded RNG and fog");
                using var dump = Environment.GetEnvironmentVariable("C130_DUMP") == "1"
                    ? new StreamWriter(Godot.ProjectSettings.GlobalizePath($"res://build/c130-port-{map}.jsonl")) : null;
                void Dump()
                {
                    if (dump == null) return;
                    var slots = Enumerable.Range(0, battle.ParticipantCount);
                    int Place(SkirmishActor a) => a.PoolRecord == -1 ? battle.ObjectPool.OffsetOf(a.Source) : a.PoolRecord;
                    string Squads(int owner)
                    {
                        var block = battle.AiBlock(owner);
                        return block.IsEmpty ? "00" : Convert.ToHexString(block.Slice(0x9df, 1 + 82 * block[0x9df]));
                    }
                    dump.WriteLine(JsonSerializer.Serialize(new {
                        actors = battle.Actors.Where(a => Place(a) >= 0).Select(a =>
                            new { at = Place(a), building = a.Structure, raw = Convert.ToHexString(a.Record) }),
                        effects = Enumerable.Range(0, EffectRecords.Slots).Where(k => battle.Stones[k] != null)
                            .ToDictionary(k => k, k => Convert.ToHexString(battle.Stones[k]!)),
                        participants = slots.Select(k => Convert.ToHexString(battle.ParticipantView((byte)k))),
                        squads = slots.Select(Squads),
                        fog = Convert.ToHexString(battle.FogMap)
                    }));
                }
                Dump();
                int step = 0;
                int[] same = new int[4];
                var first = new string[4];
                foreach (var frame in row.GetProperty("frames").EnumerateArray())
                {
                    battle.Advance(1.0 / battle.Rules.TicksPerSecond);
                    Dump();
                    var expected = Indices(frame);
                    var actual = battle.RandomIndices;
                    void Compare(int i, string x, string y)
                    {
                        if (same[i] != step) return;
                        if (x == y) same[i]++;
                        else first[i] = $"{step+1}:{x}/{y}";
                    }
                    for (int i = 0; i < 3; i++) Compare(i, expected[i].ToString(), actual[i].ToString());
                    Compare(3, frame.GetProperty("fog").GetString()!, Fog());
                    if (battle.MessageTime != frame.GetProperty("time").GetUInt32())
                        throw new InvalidDataException($"C130 map {map} time at {step+1}, outcome {battle.Outcome}");
                    step++;
                }
                Godot.GD.Print($"C130 {map} prefixes {string.Join(',',same)} first {string.Join(' ',first)}");
                var minimum = floors.RootElement.GetProperty(map.ToString()).EnumerateArray().Select(v => v.GetInt32()).ToArray();
                Check(step == 300 && battle.UpdatesRun == 300 && minimum.Length == 4 &&
                    same.Zip(minimum).All(p => p.First >= p.Second), $"C130 map {map} RNG and fog prefixes");
            }
            Check(trace.RootElement.GetArrayLength() == 11, "C130 eleven fresh maps");
        }
        finally { MapAssets.Current = previous; }
    }
}
