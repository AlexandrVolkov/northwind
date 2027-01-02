using System.Linq;
using Godot;
using Northwind;

/// <summary>01.01.2027: the legends seen in the forest, left alone by the birds and the beasts, walking their squares, rising again after ten minutes and giving spoils (docs/legends.md, «Жизнь легенд»).</summary>
public partial class TestRunner
{
    private void RemakeLegendLifeChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            using var b = LegendHitBattle(); b.Recording = true; QuietLegendNeighbours(b);
            b.TakeLegendLife(); b.TakeLegendLife();
            Check(b.LegendsAlive && b.Journal.Count(e => e.Op == "LegendLife") == 1 && b.LegendSpoils == (300, 300, 1000), $"The life of the legends is one journal order, with its spoils {b.LegendSpoils}");
            // Seen in the forest by everybody, and drawn over the trees.
            var legend = b.LocalLegends[0].Actor!; var forest = Enumerable.Range(0, b.Map.Width * b.Map.Height).Select(i => new Vector2I(i % b.Map.Width, i / b.Map.Width))
                .First(c => b.InForestCell(c) && !b.Scouted(c, b.Rules.PlayerSlot));
            var raw = legend.Record.Take(12).ToArray(); var man = b.Actors.First(a => a.LegendName == null && !a.Structure && a.Record[3] != b.Rules.PlayerSlot && a.Alive); var manRaw = man.Record.Take(12).ToArray();
            void Put(SkirmishActor a, Vector2I c) { System.BitConverter.GetBytes((uint)(c.X * 32 + 16)).CopyTo(a.Record, 4); System.BitConverter.GetBytes((uint)(c.Y * 32 + 16)).CopyTo(a.Record, 8); }
            Put(legend, forest); Put(man, forest);
            Check(!b.HiddenFrom(legend, b.Rules.PlayerSlot) && b.HiddenFrom(man, b.Rules.PlayerSlot), "In an unscouted forest a legend is seen, an ordinary man is not");
            raw.CopyTo(legend.Record, 0); manRaw.CopyTo(man.Record, 0);
            Check(b.LocalLegends.All(s => Northwind.Remake.LegendModels.OverTrees(b, s.Actor!)), "Every legend is drawn over the trees, not the Leshy alone");
            // The birds and the beasts and the legends leave one another alone.
            var wolf = b.SpawnForTest(0, legend.Cell + new Vector2I(2, 0), 7, "ARMY__05.DAT");   // a bird
            Check(b.WildLeavesLegendForTest(wolf, legend) && !b.LegendTakesForTest(legend, wolf) && b.LegendTakesForTest(legend, b.Hero), "A beast does not seek a legend, nor a legend a beast; the leader it still takes");
            // A calm legend walks its square.
            var site = b.LocalLegends[1]; var walker = site.Actor!; var start = walker.Cell; b.WanderNowForTest(site); HordeSteps(b, 240);
            Check(site.Wanders > 0 && site.Square.HasPoint(walker.Cell) && (walker.Cell != start || walker.Goal != null), $"A calm legend walks within its square ({start} -> {walker.Cell}, walks {site.Wanders})");
            // The player's blow lays it low: the spoils are his and counted; ten minutes later it rises at home, whole.
            var fallen = b.LocalLegends[0]; var booked = new System.Collections.Generic.List<LedgerLine>(); b.Booked = l => booked.Add(l); var told = new System.Collections.Generic.List<LocalLegend>(); b.LegendFell = (s, won) => { if (won) told.Add(s); };
            fallen.Actor!.Health = 1; LegendControlledHit(b, b.Hero, fallen.Actor); HordeSteps(b, 2);
            var spoils = booked.Where(l => l.Kind == LedgerKind.Found && l.Slot == b.Rules.PlayerSlot).ToList(); b.Booked = null;
            Check(fallen.Fallen && told.Count == 1 && fallen.SpoilsOwner == b.Rules.PlayerSlot && spoils.Count == 1 && spoils[0] is { Metal: 300, Wood: 300, Gold: 1000 },
                $"The spoils go to the player's stores ({spoils.Count} entries)");
            Check(Northwind.Remake.RemakeOverlay.LegendSpoilsNotice(fallen) == $"Повержена местная легенда {fallen.Name}: золото +1000, металл +300, дерево +300", "and the notice tells them like the tribute's");
            var dead = fallen.Actor; HordeSteps(b, 60);
            Check(fallen.Fallen && ReferenceEquals(fallen.Actor, dead), "Before ten minutes it stays dead");
            b.RaiseLegendNowForTest(fallen); HordeSteps(b, 2);
            Check(!fallen.Fallen && fallen.Rises == 1 && fallen.Actor is { Alive: true } risen && !ReferenceEquals(risen, dead) && risen.Health == b.LegendMaximum && fallen.Square.HasPoint(risen.Cell) && b.IsLocalLegend(risen),
                "Ten minutes later it rises at home, whole");
            fallen.Actor!.Health = 1; LegendControlledHit(b, b.Hero, fallen.Actor); HordeSteps(b, 2); b.RaiseLegendNowForTest(fallen); HordeSteps(b, 2);
            Check(fallen.Rises == 2 && fallen.Actor is { Alive: true }, "and again, for ever");
            Check(System.Math.Abs(Skirmish.LegendRiseSeconds - 600) < 1e-9, "The term is ten minutes of the game");
        }
        finally { MapAssets.Current = previous; }
    }
}
