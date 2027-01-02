using System.Linq;
using Godot;
using Northwind;

/// <summary>02.01.2027: the strong neighbours build a ring of at least forty towers, in groups of three or four, each group closed in by one fence; a fence is never mended, only built anew over the broken one (docs/remake.md, «Кольцо башен», «Забор не чинится»).</summary>
public partial class TestRunner
{
    private void RemakeTowerRingChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            // The ring of the neighbour of map 1 at the top level, with stores enough.
            using var b = StrongBattle(1, 6); b.Recording = true; b.TakeTowerRings(); b.TakeSolidFences(); b.TakeTowerRings(); b.TakeTowerClusters(); int slot = b.Rules.EnemySlot;
            Check(b.TowerRings && b.Journal.Count(e => e.Op == "TowerRings") == 1 && b.TowersWanted >= Skirmish.RingTowers, $"The ring is one order of the journal and wants {b.TowersWanted} towers");
            int ticks = int.TryParse(System.Environment.GetEnvironmentVariable("RING_TICKS"), out int t) ? t : 60000; var watch = new SoakWatch(b);
            int Towers() => b.Actors.Count(a => a.Alive && a.Record[3] == slot && a.Index02 == 13 && a.ConstructionRemaining <= 0);
            bool Fenced(Vector2I a, System.Collections.Generic.HashSet<Vector2I> f) { for (int y = -2; y <= 3; y++) for (int x = -2; x <= 3; x++) if ((x is -2 or 3 || y is -2 or 3) && !f.Contains(a + new Vector2I(x, y))) return false; return true; }
            System.Collections.Generic.HashSet<Vector2I> Fence() => b.Actors.Where(a => a.Alive && a.Record[3] == slot && a.Index02 == 5).Select(a => a.Cell).ToHashSet();
            bool AllRinged() { var f = Fence(); return b.ClustersOf(slot).All(a => Fenced(a, f)); }
            for (int k = 0; k < ticks && !(Towers() >= Skirmish.RingTowers && k % 200 == 0 && AllRinged()); k++)
            {
                watch.Step(k, () => b.Advance(1 / 18.2)); if (k % 200 == 0) b.SetAiResources(slot, new(20000, 20000, 20000, 60));
                if (k % 6000 == 0) GD.Print($"ring {k}: towers {Towers()}, fence {b.Actors.Count(a => a.Alive && a.Record[3] == slot && a.Index02 == 5)}");
            }
            var fence = Fence(); var towers = b.Actors.Where(a => a.Alive && a.Record[3] == slot && a.Index02 == 13 && a.ConstructionRemaining <= 0).ToList(); var groups = b.ClustersOf(slot).ToList();
            int InGroup(Vector2I a) => towers.Count(t => t.Cell.X >= a.X && t.Cell.X <= a.X + 2 && t.Cell.Y >= a.Y && t.Cell.Y <= a.Y + 2);
            int fenced = groups.Count(a => Fenced(a, fence)), grouped = groups.Sum(InGroup);
            GD.Print($"ring: towers {towers.Count}, groups {groups.Count} ({string.Join(" ", groups.Select(InGroup))}), fenced {fenced}");
            Check(towers.Count >= Skirmish.RingTowers, $"The neighbour stands {towers.Count} towers round his settlement (at least {Skirmish.RingTowers})");
            Check(grouped == towers.Count && groups.All(a => InGroup(a) is 3 or 4 || InGroup(a) < 3 && groups.Last() == a), $"in groups of three or four ({string.Join(" ", groups.Select(InGroup))})");
            Check(fenced >= groups.Count - 1, $"and every group is closed in by one fence on all sides ({fenced} of {groups.Count}; {fence.Count} segments for {towers.Count} towers)");
            // With the stores rich the ring grows on beyond the forty.
            for (int k = 0; k < 9000; k++) { b.Advance(1 / 18.2); if (k % 200 == 0) b.SetAiResources(slot, new(20000, 20000, 20000, 60)); }
            int later = b.Actors.Count(a => a.Alive && a.Record[3] == slot && a.Index02 == 13);
            GD.Print($"ring later: towers {later}, groups {b.ClustersOf(slot).Count()}, {b.ClusterStatsForTest(slot)}");
            Check(b.TowersWanted > 1000 && later > Skirmish.RingTowers, $"With the stores rich the ring grows on beyond {Skirmish.RingTowers}, as far as his land allows ({later})");
            string twin = ImageTwin(b); Check(twin == "", $"The world of a save goes on in the same way ({twin})");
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
