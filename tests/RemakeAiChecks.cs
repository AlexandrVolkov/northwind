using System;
using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>The strong AI of the remake (docs/remake.md). AI_MAP=1 AI_LEVEL=0,1,5 AI_TICKS=20000 measures: a line for every settlement (level 0: the improved AI of the port).</summary>
public partial class TestRunner
{
    private Skirmish StrongBattle(int map, int level)
    {
        MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")); var rules = SkirmishMain.CampaignRules(scenario, map == 7 ? 1 : map == 9 ? 2 : 0);
        RemakeDirector.Rules(rules); rules.AiLevel = level; rules.TestMode = true; var b = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { ImprovedAi = true };
        SkirmishMain.StartTweaks(b); return b;
    }
    private static string StrongLine(Skirmish b, int slot)
    {
        var own = b.Actors.Where(a => a.Alive && a.Record[3] == slot).ToList(); int Of(int index) => own.Count(a => a.Index02 == index && a.ConstructionRemaining <= 0); var r = b.AiResources(slot);
        return $"slot {slot}: farms {Of(9)}, mines {Of(6)}, sawmills {Of(4)}, mills {Of(23)}, towers {Of(13)} ({string.Join(" ", own.Where(a => a.Index02 == 13).GroupBy(a => a.TowerKind).Select(g => $"{g.Key} {g.Count()}"))}), fence {own.Count(a => a.Index02 is 5 or 25)} in {b.FenceLines(slot)} lines, buildings {own.Count(a => a.Structure)}, soldiers {own.Count(a => !a.Structure && !a.Worker)}, workers {own.Count(a => a.Worker)}, stores {r.First}/{r.Second}/{r.Third}, people {r.Fourth}, barracks {Of(3)}, laboratory {own.Count(a => a.Index02 == 12 && !a.Smithy)}, smithy {own.Count(a => a.Smithy)} [{string.Join(" ", Enumerable.Range(0, Skirmish.UpgradeKinds).Where(k => b.UpgradeLevel(slot, (UpgradeKind)k) > 0).Select(k => $"{(UpgradeKind)k} {b.UpgradeLevel(slot, (UpgradeKind)k)}"))}], orders [{string.Join(" ", Enumerable.Range(0, 20).Select(k => b.AiBlock(slot).Slice(0x34f + k * 0x15, 0x15).ToArray()).Where(o => o[0] != 0xff).Select(o => $"{o[0]}/{o[1]:x2}/{o[3]:x2}/{o[8]}"))}], needs [{string.Join(" ", Enumerable.Range(0, 20).Select(k => b.AiBlock(slot).Slice(0x4f3 + k * 0x15, 0x15).ToArray()).Where(o => o[0] != 0xff).Select(o => $"{o[0]}/{o[1]:x2}/{o[3]:x2}/{o[8]}"))}], strength {BitConverter.ToUInt32(b.AiBlock(slot)[0x19f1..])}, waves {b.WavesLaunched}";
    }
    private void StrongAiChecks()
    {
        using (var port = StrongBattle(1, 0)) Check(port is { TowersWanted: 0, FencesWanted: 0, SoldiersWanted: 0 }, "Without the level the settlement is that of the port");
        int[] wanted = [0, 0, 0];
        foreach (int level in new[] { 1, 6, 10 })
        {
            using var b = StrongBattle(1, level); Check(b.TowersWanted > wanted[0] && b.SoldiersWanted > wanted[1] && b.FencesWanted >= wanted[2], $"The level {level} wants more than the one before"); wanted = [b.TowersWanted, b.SoldiersWanted, b.FencesWanted];
        }
        foreach (var (map, level) in new[] { (1, 6), (7, 5) })
        {
            using var b = StrongBattle(map, level); int slot = b.Rules.EnemySlot; var watch = new SoakWatch(b); int farms = Built(9), least = int.MaxValue;
            int Built(int index) => b.Actors.Count(a => a.Alive && a.Record[3] == slot && a.Index02 == index && a.ConstructionRemaining <= 0);
            for (int k = 0; k < 7000; k++) { watch.Step(k, () => b.Advance(1 / 18.2)); if (k % 64 == 0) least = Math.Min(least, Enumerable.Range(0, 20).Count(n => b.AiBlock(slot)[0x34f + n * 0x15] == 0xff)); }
            string line = StrongLine(b, slot); GD.Print($"map {map} level {level}: {line}");
            Check(Built(9) >= farms + 2 && Built(6) > 0 && Built(4) > 0, $"Map {map}: the settlement grows farms (from {farms}), a mine and a sawmill: {line}");
            Check(least > 0, $"Map {map}: its list of orders never fills up ({least} free places at the least)");
            if (map == 1) Check(b.Actors.Any(a => a.Record[3] == slot && a.TowerKind != TowerKind.Plain) && b.Actors.Any(a => a.Record[3] == slot && a.Index02 == 5), $"Map 1: it has a tower with a crown and a fence: {line}");
            Check(watch.Findings.All(f => f.Value.Count == 0), $"Map {map}: nothing breaks the invariants ({string.Join(" | ", watch.Findings.Where(f => f.Value.Count > 0).Select(f => f.Key + ": " + f.Value.FirstOrDefault()))})");
            string twin = ImageTwin(b); Check(twin == "", $"Map {map}: the world of a save goes on in the same way ({twin})");
        }
    }
    private void RemakeAiChecks()
    {
        string Env(string name) => System.Environment.GetEnvironmentVariable(name) ?? ""; int before = MapAssets.Current;
        int[] List(string name, int[] other) => Env(name) is { Length: > 0 } text ? text.Split(',').Select(int.Parse).ToArray() : other;
        try
        {
            if (Env("AI_TICKS") == "") { StrongAiChecks(); return; }
            int ticks = List("AI_TICKS", [20000])[0];
            foreach (int map in List("AI_MAP", [1])) foreach (int level in List("AI_LEVEL", [0, 1, 5, 10]))
            {
                using var b = StrongBattle(map, level); var clock = System.Diagnostics.Stopwatch.StartNew();
                uint gold = b.AiResources(3).Third; for (int k = 1; k <= ticks; k++) { b.Advance(1 / 18.2); if (Env("AI_GOLD") != "") { uint now = b.AiResources(3).Third; if (now != gold) GD.Print($"GOLD {k}: {gold} -> {now} ({string.Join(" ", b.Actors.Where(a => a.Alive && a.Record[3] == 3 && a.Structure && a.Repairing).Select(a => a.Source.TemplateName))}) queues {string.Join(" ", b.Actors.Where(a => a.Alive && a.Record[3] == 3 && a.Index02 is 2 or 3 or 12 or 22).Select(a => $"{a.Index02}:{a.Record[0x14]:x2}/{a.Record[0x22]}"))}"); gold = now; } if (k % (ticks / 8) == 0) foreach (int slot in b.AiSlots) GD.Print($"AI map {map} level {level} at {k}: {StrongLine(b, slot)}"); }
                GD.Print($"AI map {map} level {level}: {clock.ElapsedMilliseconds / (double)ticks:0.00} ms an update");
            }
        }
        finally { MapAssets.Current = before; }
    }
}
