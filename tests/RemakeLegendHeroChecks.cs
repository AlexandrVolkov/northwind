using System.Linq;
using System.Reflection;
using Godot;
using Northwind;

/// <summary>31.12: the legends as strong as the leader at the top of his experience (docs/legends.md, «Сила предводителя»).</summary>
public partial class TestRunner
{
    private void RemakeLegendHeroChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            // A world from before 31.12: legends of 300 on the knight's base, one wounded, one dead.
            using var b = LegendHitBattle(); b.Recording = true; var sites = b.LocalLegends;
            void Set(string field, object value) => typeof(Skirmish).GetField(field, BindingFlags.NonPublic | BindingFlags.Instance)!.SetValue(b, value);
            Set("_legendHero", false); Set("_legendMaximum", 300); Set("_legendAttack", 150); Set("_legendArmour", 0);
            foreach (var s in sites) { b.ExtendVitalsForTest(s.Actor!, 300); s.Actor!.Record[0x16] = 0; }
            sites[1].Actor!.Health = 150; sites[2].Actor!.Health = 0;
            b.TakeHeroLegends(); b.TakeHeroLegends();
            Check(b.LegendsHeroLike && b.LegendMaximum == 300 && b.LegendAttack == 210 && b.Journal.Count(e => e.Op == "HeroLegends") == 1, "An older world takes the leader's strength once, by a journal order");
            Check(sites[0].Actor!.Health == 300 && sites[1].Actor!.Health == 150 && !sites[2].Actor!.Alive, $"The living keep their share, the dead stay dead ({sites[0].Actor!.Health}, {sites[1].Actor!.Health})");
            Check(sites.Take(2).All(s => s.Actor!.MaxHealth == 300 && s.Actor.Record[0x16] == Skirmish.LegendExperience && b.LegendArmour == 2), "and the leader's experience and the armour 2");
            // The leader's healing: at its turn a legend takes back up to 3 of what it lost since the last one.
            using var c = LegendHitBattle(); var site = c.LocalLegends[0]; var legend = site.Actor!; QuietLegendNeighbours(c);
            LegendControlledHit(c, c.Hero, legend); int hurt = legend.Health, lost = 300 - hurt;
            Check(site.Wound == lost && lost > 0, $"The blow is counted as a wound ({lost})");
            c.VisitForTest(legend, 0);
            Check(legend.Health == hurt + System.Math.Min(lost, Skirmish.LegendHeal) && site.Wound == 0, $"Its turn heals {Skirmish.LegendHeal} of it ({hurt} -> {legend.Health})");
            c.VisitForTest(legend, 0);
            Check(legend.Health == hurt + System.Math.Min(lost, Skirmish.LegendHeal), "and no more until the next blow");
            // The armour 2 of every legend, whatever its template's +44 (the swordsman's 0, the knight's 2): the same blow takes the same from each.
            using var e = LegendHitBattle(); QuietLegendNeighbours(e); var losses = new System.Collections.Generic.List<int>();
            foreach (var s in e.LocalLegends) { int full = s.Actor!.Health; LegendControlledHit(e, e.Hero, s.Actor); losses.Add(full - s.Actor.Health); }
            Check(losses.Distinct().Count() == 1 && losses[0] > 0 && e.LocalLegends.Any(s => s.Actor!.Parameters[0x44] == 0), $"The same blow wounds each legend alike, as through the armour 2 ({string.Join(", ", losses)})");
            // The fall of a legend is told once: a victory when the player's own man struck last.
            using var d = LegendHitBattle(); QuietLegendNeighbours(d); var told = new System.Collections.Generic.List<(string, bool)>(); d.LegendFell = (s, won) => told.Add((s.Name, won));
            var fallen = d.LocalLegends[0]; fallen.Actor!.Health = 1; LegendControlledHit(d, d.Hero, fallen.Actor); HordeSteps(d, 2);
            Check(!fallen.Actor.Alive && fallen.Fallen && told.Count == 1 && told[0] == (fallen.Name, true) && d.Events.Contains($"Повержена местная легенда: {fallen.Name}!"), $"The victory over {fallen.Name} is told once ({told.Count})");
            var other = d.LocalLegends[1]; var wolf = d.SpawnForTest(0, other.Actor!.Cell + new Vector2I(2, 0), 7, "ARMY__05.DAT"); other.Actor!.Health = 1; LegendControlledHit(d, wolf, other.Actor); HordeSteps(d, 2);
            Check(told.Count == 2 && told[1] == (other.Name, false) && d.Events.Contains($"Местная легенда {other.Name} пала"), "A legend that falls to someone else is told without a victory");
        }
        finally { MapAssets.Current = previous; }
    }
}
