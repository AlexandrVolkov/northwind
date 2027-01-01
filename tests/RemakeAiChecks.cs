using System;
using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>The strong AI of the remake (docs/remake.md). AI_MAP=1 AI_LEVEL=0,1,5 AI_TICKS=20000 measures (AI_DOORS=1: the doors are kept free from this update on; AI_SITES=1 with it: the lost sites are left alone; AI_SEED=3: another run of the random numbers): a line for every settlement (level 0: the improved AI of the port).</summary>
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
    /// <summary>Men with a load who stand still before a door of their settlement, and the buildings right beside it.</summary>
    private sealed class DoorWatch(Skirmish b)
    {
        private readonly System.Collections.Generic.Dictionary<uint, (Vector2 At, int Since)> _still = []; public readonly System.Collections.Generic.SortedDictionary<string, int> Jams = [];
        public static Vector2I Door(SkirmishActor a) => (Vector2I)((a.Position + new Vector2((sbyte)a.Parameters[0x53], (sbyte)a.Parameters[0x54])) / 32).Floor();
        public static bool Loads(SkirmishActor a) => a is { Alive: true, Structure: true } && a.Index02 is 2 or 4 or 6 && a.Source.TemplateFile == "ARMY__02.DAT";
        public static int Gap(Vector2I c, SkirmishActor a) { int x = a.Cell.X - a.Parameters[3] / 2, y = a.Cell.Y - a.Parameters[4] / 2; return Math.Max(Math.Max(x - c.X, c.X - x - a.Parameters[3] + 1), Math.Max(y - c.Y, c.Y - y - a.Parameters[4] + 1)); }
        public static SkirmishActor[] Near(Skirmish b, SkirmishActor house) => b.Actors.Where(a => a is { Alive: true, Structure: true } && a != house && (a.Parameters[0x77] & 3) != 0 && Gap(Door(house), a) <= 1).ToArray();
        public void Step(int tick)
        {
            if (tick % 91 != 0) return;
            foreach (var w in b.Actors) if (w is { Alive: true, Worker: true } && b.AiSlots.Contains(w.Record[3])) { if (!_still.TryGetValue(w.Id, out var s) || s.At != w.Position) _still[w.Id] = (w.Position, tick); }
            foreach (var h in b.Actors.Where(a => Loads(a) && b.AiSlots.Contains(a.Record[3])))
            {
                var men = b.Actors.Where(w => w is { Alive: true, Worker: true } && w.Record[0x31] != 0 && w.Record[3] == h.Record[3] && Math.Max(Math.Abs(w.Cell.X - Door(h).X), Math.Abs(w.Cell.Y - Door(h).Y)) <= 3).ToArray();
                if (men.Length < 2 || men.Any(w => tick - _still[w.Id].Since < 910)) continue;
                if (System.Environment.GetEnvironmentVariable("AI_JAM") != null && !Jams.Any(j => j.Key.Contains($"{h.Id:X} "))) { GD.Print($"JAM at {tick}, door {Door(h)}, slot {h.Record[3]}"); foreach (var a in b.Actors.Where(a => a.Alive && Math.Max(Math.Abs(a.Cell.X - Door(h).X), Math.Abs(a.Cell.Y - Door(h).Y)) <= 5)) GD.Print($"  {a.Source.TemplateName} {a.Id:X} of {a.Record[3]} {a.Cell - Door(h)} +14 {a.Record[0x14]:X2} +15 {a.Record[0x15]:X2} +17 {a.Record[0x17]:X2} +1C {(a.Record.Length > 0x31 ? BitConverter.ToUInt32(a.Record, 0x1c) : 0):X} +31 {(a.Record.Length > 0x31 ? a.Record[0x31] : 0)} goal {a.Goal} route {a.Route.Count}"); }
                string key = $"{h.Source.TemplateName} {h.Id:X} {h.Cell} men {string.Join(" ", men.Select(w => $"{w.Cell - Door(h)}:{w.Record[0x31]}/{w.Record[0x14]:X2}"))} near {string.Join(" ", Near(b, h).Select(a => a.Source.TemplateName))}"; Jams[key] = Jams.GetValueOrDefault(key) + 91;
            }
        }
    }
    private static string DoorLine(Skirmish b, DoorWatch watch) => $"cramped {string.Join("; ", b.Actors.Where(a => DoorWatch.Loads(a) && b.AiSlots.Contains(a.Record[3]) && DoorWatch.Near(b, a).Length > 0).Select(a => $"{a.Record[3]} {a.Source.TemplateName} {a.Cell} by {string.Join(",", DoorWatch.Near(b, a).Select(n => $"{n.Source.TemplateName}{(n.Smithy ? "*" : "")} {n.Cell}"))}"))} | jams {string.Join("; ", watch.Jams.Select(j => $"{j.Key} for {j.Value}"))}";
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
            if (map == 1)
            {   // 01.01.2027: the towers stand on the edge, each closed in by a fence on all sides
                var fence = b.Actors.Where(a => a.Alive && a.Record[3] == slot && a.Index02 == 5).Select(a => a.Cell).ToHashSet(); var towers = b.Actors.Where(a => a.Alive && a.Record[3] == slot && a.Index02 == 13 && a.ConstructionRemaining <= 0).ToList();
                bool Ringed(SkirmishActor t) { for (int y = -2; y <= 1; y++) for (int x = -2; x <= 1; x++) if ((x is -2 or 1 || y is -2 or 1) && !fence.Contains(t.Cell + new Vector2I(x, y))) return false; return true; }
                int ringed = towers.Count(Ringed); GD.Print($"map 1 towers {towers.Count}, closed in {ringed}");
                Check(ringed >= 1 && ringed >= towers.Count - 2, $"Map 1: its towers are closed in by fences on all sides ({ringed} of {towers.Count})");
            }
            Check(watch.Findings.All(f => f.Value.Count == 0), $"Map {map}: nothing breaks the invariants ({string.Join(" | ", watch.Findings.Where(f => f.Value.Count > 0).Select(f => f.Key + ": " + f.Value.FirstOrDefault()))})");
            string twin = ImageTwin(b); Check(twin == "", $"Map {map}: the world of a save goes on in the same way ({twin})");
        }
    }
    /// <summary>The complaint of 27.12: a smithy on the door of the sawmill. The strong AI does not put it there, and gets out of it in a mission begun before.</summary>
    private void OpenDoorChecks()
    {
        using var b = StrongBattle(1, 1); int slot = b.Rules.EnemySlot; var watch = new DoorWatch(b); SkirmishActor? mill = null; int tick = 0;
        void Run(int most, Func<bool> done) { for (int k = 0; k < most && !done(); k++) { b.Advance(1 / 18.2); watch.Step(++tick); } }
        Run(6000, () => (mill = b.Actors.Find(a => a.Alive && a.Record[3] == slot && a.Index02 == 4 && a.ConstructionRemaining <= 0 && b.Actors.Count(w => w.Alive && w.Worker && w.Record[3] == slot && w.Record[0x31] == 3) >= 3 && Clear(a.Cell + new Vector2I(-4, 1)))) != null);
        bool Clear(Vector2I c) => Enumerable.Range(-2, 4).All(x => Enumerable.Range(-1, 2).All(y => b.Occupancy.Cells[(c.Y + y) * b.Map.Width + c.X + x] == 0 && b.Occupancy.Cells[b.Map.Width * b.Map.Height + (c.Y + y) * b.Map.Width + c.X + x] == 0));
        Check(mill != null, "Map 1: a sawmill with room before its door"); var door = DoorWatch.Door(mill!);
        var smithy = b.SpawnForTest(12, mill!.Cell + new Vector2I(-4, 1), mill.Team); smithy.Record[3] = (byte)slot; smithy.Smithy = true;
        Run(1500, () => false); Check(!smithy.Removed && !mill.Removed, "Without the order both stay");
        string image = ImageTwin(b); b.TakeOpenDoors(); Run(400, () => smithy.Removed || mill.Removed); Check(smithy.Removed || mill.Removed, "With it one of the two is pulled down");
        watch.Jams.Clear(); Run(2500, () => false); Check(watch.Jams.Count == 0, $"The men go on: {DoorLine(b, watch)}"); image += ImageTwin(b); Check(image == "", $"The world of a save goes on in the same way ({image})");
        using var fresh = StrongBattle(1, 1); fresh.TakeOpenDoors(); var guard = new DoorWatch(fresh); for (int k = 1; k <= 7000; k++) { fresh.Advance(1 / 18.2); guard.Step(k); }
        string line = DoorLine(fresh, guard); GD.Print($"open doors: {line}"); Check(!line.Split('|')[0].Contains("Лесопилка (") && guard.Jams.Count == 0 && fresh.Actors.Any(a => a.Alive && a.Smithy), $"A new settlement has a smithy and no crowded door: {line}");
    }
    /// <summary>Asked for by the user, 27.12: a building knocked down before it is finished is not begun on the same ground again and again; the one who does it is hunted.</summary>
    private void WarySiteChecks()
    {
        (int Lost, int Elsewhere, bool Hunted, string Image) Siege(bool wary)
        {
            using var b = StrongBattle(1, 1); b.TakeOpenDoors(); if (wary) b.TakeWarySites(); int slot = b.Rules.EnemySlot, lost = 0; var elsewhere = new System.Collections.Generic.HashSet<uint>(); bool hunted = false, near = false; Vector2I? ground = null; SkirmishActor? foe = null; string image = "";
            for (int k = 0; k < 4000; k++)
            {
                b.Advance(1 / 18.2);
                foreach (var site in b.Actors.Where(a => a is { Alive: true, Structure: true, Removed: false } && a.Record[3] == slot && a.ConstructionRemaining > 0).ToList())
                {
                    if (ground == null)
                    {   // the first site: a soldier of the player stands beside it from now on
                        if (Enumerable.Range(1, 6).Select(r => site.Cell + new Vector2I(0, 2 + r)).FirstOrDefault(c => b.Occupancy.Cells[b.Map.Width * b.Map.Height + c.Y * b.Map.Width + c.X] == 0) is var c && c == default) continue;
                        ground = site.Cell; foe = b.SpawnForTest(1, c, 0); foe.Record[3] = (byte)b.Rules.PlayerSlot; b.Diplomacy.Hostile[slot] |= 1u << b.Rules.PlayerSlot; b.Diplomacy.Hostile[b.Rules.PlayerSlot] |= 1u << slot;
                    }
                    if (Math.Max(Math.Abs(site.Cell.X - ground.Value.X), Math.Abs(site.Cell.Y - ground.Value.Y)) <= 8) { b.StrikeForTest(site); lost++;  }
                    else elsewhere.Add(site.Id);
                }
                if (foe != null && !hunted && b.Actors.Any(a => a.Alive && a.Hunting == foe.Id)) { hunted = true; b.Advance(1 / 18.2); image = ImageTwin(b); }
                if (foe is { Alive: true } && hunted && !near && b.Actors.Any(a => a.Alive && a.Hunting == foe.Id && a.Target == foe.Id && a.Position.DistanceTo(foe.Position) < 5 * 32)) { near = true; }
                if (foe is { Alive: true } && k < 2500) foe.Health = 100;   // he does not fall while the places are counted
            }
            if (wary) Check(foe is not { Alive: true }, "He falls when he is no longer kept alive"); if (wary) Check(!b.Actors.Any(a => a.Alive && a.Hunting != 0), "The hunters go back to their settlement"); return (lost, elsewhere.Count, near, image);
        }
        var before = Siege(false); var after = Siege(true); string line = $"before: {before.Lost} lost there, {before.Elsewhere} begun elsewhere; now: {after.Lost} and {after.Elsewhere}"; GD.Print($"wary sites: {line}");
        Check(before.Lost > after.Lost && after.Lost is > 0 and <= 3, $"The settlement gives the ground up ({line})"); Check(after.Elsewhere > 0, $"It goes on building elsewhere ({line})"); Check(after.Hunted, "Its men are sent after the one who does it");
        Check(after.Image == "", $"The world of a save goes on in the same way ({after.Image})");
    }
    private void RemakeAiChecks()
    {
        string Env(string name) => System.Environment.GetEnvironmentVariable(name) ?? ""; int before = MapAssets.Current;
        int[] List(string name, int[] other) => Env(name) is { Length: > 0 } text ? text.Split(',').Select(int.Parse).ToArray() : other;
        try
        {
            if (Env("AI_TICKS") == "") { if (Env("AI_PART") is "" or "strong") StrongAiChecks(); if (Env("AI_PART") is "" or "doors") OpenDoorChecks(); if (Env("AI_PART") is "" or "sites") WarySiteChecks(); return; }
            int ticks = List("AI_TICKS", [20000])[0];
            foreach (int map in List("AI_MAP", [1])) foreach (int level in List("AI_LEVEL", [0, 1, 5, 10]))
            {
                using var b = StrongBattle(map, level); var clock = System.Diagnostics.Stopwatch.StartNew();
                foreach (int _ in Enumerable.Range(0, List("AI_SEED", [0])[0])) b.StirForTest(); int doors = List("AI_DOORS", [0])[0]; var watch = new DoorWatch(b);
                uint gold = b.AiResources(3).Third; for (int k = 1; k <= ticks; k++) { if (k == doors) { b.TakeOpenDoors(); if (Env("AI_SITES") != "") b.TakeWarySites(); } b.Advance(1 / 18.2); watch.Step(k); if (Env("AI_GOLD") != "") { uint now = b.AiResources(3).Third; if (now != gold) GD.Print($"GOLD {k}: {gold} -> {now} ({string.Join(" ", b.Actors.Where(a => a.Alive && a.Record[3] == 3 && a.Structure && a.Repairing).Select(a => a.Source.TemplateName))}) queues {string.Join(" ", b.Actors.Where(a => a.Alive && a.Record[3] == 3 && a.Index02 is 2 or 3 or 12 or 22).Select(a => $"{a.Index02}:{a.Record[0x14]:x2}/{a.Record[0x22]}"))}"); gold = now; } if (k % (ticks / 8) == 0) foreach (int slot in b.AiSlots) GD.Print($"AI map {map} level {level} at {k}: {StrongLine(b, slot)}"); }
                GD.Print($"DOORS map {map} level {level} open {b.OpenDoors}: {DoorLine(b, watch)}");
                GD.Print($"AI map {map} level {level}: {clock.ElapsedMilliseconds / (double)ticks:0.00} ms an update");
            }
        }
        finally { MapAssets.Current = before; }
    }
}
