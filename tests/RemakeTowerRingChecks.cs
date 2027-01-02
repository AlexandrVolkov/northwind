using System.Linq;
using Godot;
using Northwind;

/// <summary>02.01.2027: the strong neighbours build a ring of at least forty towers, each closed in by a fence; a fence is never mended, only built anew over the broken one (docs/remake.md, «Кольцо башен», «Забор не чинится»).</summary>
public partial class TestRunner
{
    private void RemakeTowerRingChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            // The ring of the neighbour of map 1 at the top level, with stores enough.
            using var b = StrongBattle(1, 6); b.Recording = true; b.TakeTowerRings(); b.TakeSolidFences(); b.TakeTowerRings(); int slot = b.Rules.EnemySlot;
            Check(b.TowerRings && b.Journal.Count(e => e.Op == "TowerRings") == 1 && b.TowersWanted >= Skirmish.RingTowers, $"The ring is one order of the journal and wants {b.TowersWanted} towers");
            int ticks = int.TryParse(System.Environment.GetEnvironmentVariable("RING_TICKS"), out int t) ? t : 60000; var watch = new SoakWatch(b);
            int Towers() => b.Actors.Count(a => a.Alive && a.Record[3] == slot && a.Index02 == 13 && a.ConstructionRemaining <= 0);
            bool AllRinged() { var f = b.Actors.Where(a => a.Alive && a.Record[3] == slot && a.Index02 == 5).Select(a => a.Cell).ToHashSet(); return b.Actors.Where(a => a.Alive && a.Record[3] == slot && a.Index02 == 13 && a.ConstructionRemaining <= 0)
                .All(tw => Enumerable.Range(-2, 4).All(y => Enumerable.Range(-2, 4).All(x => !(x is -2 or 1 || y is -2 or 1) || f.Contains(tw.Cell + new Vector2I(x, y))))); }
            for (int k = 0; k < ticks && !(Towers() >= Skirmish.RingTowers && k % 200 == 0 && AllRinged()); k++)
            {
                watch.Step(k, () => b.Advance(1 / 18.2)); if (k % 200 == 0) b.SetAiResources(slot, new(20000, 20000, 20000, 60));
                if (k % 6000 == 0) GD.Print($"ring {k}: towers {Towers()}, fence {b.Actors.Count(a => a.Alive && a.Record[3] == slot && a.Index02 == 5)}");
            }
            var fence = b.Actors.Where(a => a.Alive && a.Record[3] == slot && a.Index02 == 5).Select(a => a.Cell).ToHashSet(); var towers = b.Actors.Where(a => a.Alive && a.Record[3] == slot && a.Index02 == 13 && a.ConstructionRemaining <= 0).ToList();
            bool Ringed(SkirmishActor tower) { for (int y = -2; y <= 1; y++) for (int x = -2; x <= 1; x++) if ((x is -2 or 1 || y is -2 or 1) && !fence.Contains(tower.Cell + new Vector2I(x, y))) return false; return true; }
            int ringed = towers.Count(Ringed); var home = b.Actors.First(a => a.Alive && a.Record[3] == slot && a.Index02 == 2).Cell;
            foreach (var open in towers.Where(x => !Ringed(x)).Take(6)) GD.Print($"open ring at {open.Cell}: {string.Join(" ", Enumerable.Range(-2, 4).SelectMany(y => Enumerable.Range(-2, 4).Select(x => open.Cell + new Vector2I(x, y))).Where(c => !fence.Contains(c) && (c.X - open.Cell.X is -2 or 1 || c.Y - open.Cell.Y is -2 or 1)).Select(c => $"{c}:{b.ActorOf(b.Occupancy.Cells[b.Map.Width * b.Map.Height + c.Y * b.Map.Width + c.X])?.Source.TemplateName ?? "-"}/{b.TerrainByte(c) & 7}"))}");
            GD.Print($"places: {b.TowerPlaceStatsForTest(slot)}");
            GD.Print($"ring: towers {towers.Count}, closed in {ringed}, distance {towers.Min(x => x.Cell.DistanceTo(home)):0}..{towers.Max(x => x.Cell.DistanceTo(home)):0}");
            Check(towers.Count >= Skirmish.RingTowers, $"The neighbour stands {towers.Count} towers round his settlement (at least {Skirmish.RingTowers})");
            Check(ringed >= towers.Count - 3, $"and closes them in by fences on all sides ({ringed} of {towers.Count})");
            Check(watch.Findings.All(f => f.Value.Count == 0), $"Nothing breaks the invariants ({string.Join(" | ", watch.Findings.Where(f => f.Value.Count > 0).Select(f => f.Key + ": " + f.Value.FirstOrDefault()))})");
            // No fence is mended: neither the neighbour's nor the player's, neither by itself nor by «Ремонт».
            var theirs = b.Actors.First(a => a.Alive && a.Record[3] == slot && a.Index02 == 5 && a.ConstructionRemaining <= 0); theirs.Health = theirs.Template.InitialCondition / 2; int hurt = theirs.Health;
            for (int k = 0; k < 600; k++) { b.Advance(1 / 18.2); if (k % 200 == 0) b.SetAiResources(slot, new(20000, 20000, 20000, 60)); }
            Check(theirs.Alive && theirs.Health == hurt && !theirs.Repairing, $"A neighbour's broken fence stays broken ({hurt} -> {theirs.Health})");
        }
        finally { MapAssets.Current = previous; }
        {   // the player's fence: no «Ремонт», no repair by itself; a new segment from the factory over it takes its place
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.AutoRepair = true;
            using var p = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
            p.AiEnabled = false; p.TakeSolidFences(); p.SetResources(new(20000, 20000, 20000, 200)); var castle = p.PlayerCastle.Cell; p.LineIndex = 5;
            var factory = p.SpawnForTest(15, castle + new Vector2I(6, 6), 0); p.Advance(1 / 18.2);
            Vector2I spot = default; bool found = false;
            for (int y = castle.Y - 12; y <= castle.Y + 12 && !found; y++) for (int x = castle.X - 12; x <= castle.X + 12 && !found; x++) { var a = new Vector2I(x, y); if (p.Inside(a) && p.BridgeCellFree(a) && (a - castle).Length() > 4) { spot = a; found = true; } }
            var broken = p.SpawnForTest(5, spot, 0); for (int k = 0; k < 40; k++) p.Advance(1 / 18.2);
            Check(found && broken is { Alive: true, ConstructionRemaining: <= 0 } && Skirmish.IsFence(broken), $"A fence of the player stands at {spot}");
            broken.Health = broken.Template.InitialCondition / 2; int half = broken.Health;
            Check(!p.StartRepair(broken) && !broken.Repairing, "«Ремонт» does not mend a fence");
            for (int k = 0; k < 600; k++) p.Advance(1 / 18.2);
            Check(broken.Health == half && !broken.Repairing, $"nor does the repair by itself ({half} -> {broken.Health})");
            uint oldId = broken.Id; var cell = broken.Cell; int laid = p.BuildBridge(cell, cell);
            Check(laid == 1 && broken.Removed && p.Actors.Any(a => a.Alive && !a.Removed && a.Team == 0 && Skirmish.IsFence(a) && a.Cell == cell && a.Id != oldId), $"A new segment from the factory goes over the broken one and takes its place ({laid} laid)");
        }
    }
}
