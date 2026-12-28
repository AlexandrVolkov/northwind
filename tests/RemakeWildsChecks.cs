using System;
using System.Linq;
using Godot;
using Northwind;

/// <summary>The neighbours who come, the highest level, the room between the buildings, the pay of the horde and the beasts that breed (docs/remake.md, asked for by the user, 28.12). WILDS_MEASURE=1 also measures the settlements of
/// the map 1 with and without the room (`WILDS_TICKS` updates).</summary>
public partial class TestRunner
{
    private void RemakeWildsChecks()
    {
        int before = MapAssets.Current;
        try { HostileChecks(); TopAiChecks(); HordePayChecks(); BeastChecks(); WideSiteChecks(); WildsSaveChecks(); }
        finally { MapAssets.Current = before; }
    }

    private void HostileChecks()
    {
        const int Long = 2200; bool War(Skirmish b, int slot) => b.Diplomacy.AtWar(slot, b.Rules.PlayerSlot);
        // No soldier of the player near him: the original and the long peace keep the peace for ever.
        using (var b = PeaceBattle(true, 0, 0, out int he)) { b.AgePeaceForTest(he, 5000); Steps(b, Long); Check(!War(b, he), "Without the order a neighbour whose land nobody enters stays at peace"); }
        using (var b = PeaceBattle(true, 0, 0, out int he))
        {
            b.TakeHostile(); Steps(b, Long); Check(!War(b, he), "The hostile neighbour keeps the young peace");
            b.AgePeaceForTest(he, 1800); Steps(b, Long, () => War(b, he)); Check(War(b, he), $"When the peace is over he comes without a reason ({b.Diplomacy.Relations[he, b.Rules.PlayerSlot]})");
        }
        // Weaker than the player: he plans the war all the same and gathers his army for it (the request 5 of 23690); he declares it when the army is ready.
        using (var b = PeaceBattle(true, 0, 0, out int he))
        {
            var tower = b.SpawnForTest(13, b.PlayerCastle.Cell + new Vector2I(12, 0), 0); tower.ConstructionRemaining = 0; for (int k = 0; k < 30; k++) b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(-6 - k % 6, -3 + k / 6), 0);
            var (own, foe) = b.Compare((byte)he); b.TakeHostile(); b.AgePeaceForTest(he, 5000); int me = b.Rules.PlayerSlot;
            bool Planned() { var ai = b.AiBlock(he).ToArray(); return Enumerable.Range(0, 20).Any(k => ai[0x697 + k * 0x15] == 1 && ai[0x697 + k * 0x15 + 1] == me); }
            Steps(b, Long, () => Planned() || War(b, he));
            Check(own < foe * Skirmish.SureVictory && !b.Restrained((byte)he, (byte)me) && (Planned() || War(b, he)), $"He does not count the armies and prepares the war ({own} against {foe})");
        }
        // The hermits and the beasts are left alone.
        using (var b = StrongBattle(1, 1)) { b.TakeHostile(); Check(!b.Provoked(6, (byte)b.Rules.PlayerSlot) && !b.Provoked(7, (byte)b.Rules.PlayerSlot), "Hermits and beasts are not provoked"); }
    }

    private void TopAiChecks()
    {
        using var b = StrongBattle(1, 1); int wanted = b.SoldiersWanted; double peace = b.PeaceTime;
        b.TakeTopAi(); Check(wanted == 29 && b.SoldiersWanted == 110 && b.TowersWanted == 12 && b.PeaceTime == peace, $"The first map plays at the level 10 and keeps its peace ({wanted} -> {b.SoldiersWanted}, peace {b.PeaceTime})");
        using var o = StrongBattle(1, 0); o.TakeTopAi(); Check(!o.TopAi && o.SoldiersWanted == 0, "The original AI stays itself");
    }

    private void HordePayChecks()
    {
        using var b = StrongBattle(1, 1); int horde = b.Rules.HordeSlot; Check(horde >= 0, "The map 1 has a horde");
        b.TakeHordeIncome(); var pay = b.HordePay!; Check(pay.SequenceEqual(new uint[] { 125, 125, 125 }), $"A quarter of 500 metal, wood and gold of the scenario ({string.Join("/", pay)})");
        Steps(b, (int)(Skirmish.HordePayUpdates - b.UpdatesRun % Skirmish.HordePayUpdates) - 2); var had = b.AiResources(horde); Steps(b, 4); var got = b.AiResources(horde);
        Check(got.First - had.First == 125 && got.Second - had.Second == 125 && got.Third - had.Third == 125 && got.Fourth == had.Fourth, $"Paid at the turn of the tax ({had} -> {got})");
        Steps(b, 10); Check(b.AiResources(horde).Third <= got.Third + 1, "and not again until the next");
        using var p = StrongBattle(1, 1); Check(p.HordePay == null && !p.HordeIncome, "No pay without the order");
    }

    private void BeastChecks()
    {
        using var b = StrongBattle(1, 1); int Count(int template) => b.Animals.Count(a => a.Alive && a.Source.TemplateIndex == template && a.Record[3] == 7);
        int wolves = Count(2), bears = Count(3); b.TakeWildBeasts();
        Check(wolves > 0 && bears > 0 && b.BeastCap(7, 2) == 2 * wolves && b.BeastCap(7, 3) == 2 * bears, $"Twice as many may live ({wolves} wolves, {bears} bears)");
        Check(Count(2) == 2 * wolves && Count(3) == 2 * bears, $"Twice as many at once ({Count(2)} wolves, {Count(3)} bears)");
        Check(b.Animals.Where(a => a.Alive).All(a => b.InForestCell(a.Cell)), "All of them in the forest");
        Steps(b, 200); Check(Count(2) >= 2 * wolves - 2, $"The young live ({Count(2)} wolves after 200 updates)");
        // All the bears die and one wolf is left.
        foreach (var a in b.Animals.Where(a => a.Alive && a.Source.TemplateIndex is 2 or 3).Skip(1).ToList()) b.StrikeForTest(a);
        Steps(b, 20); int left = Count(2), gone = Count(3); Steps(b, Skirmish.BreedUpdates * 3);
        Check(left == 1 && Count(2) == 4 && gone == 0 && Count(3) == 0, $"One wolf has a young every {Skirmish.BreedUpdates} updates, the bears are gone ({left} -> {Count(2)} wolves, {Count(3)} bears)");
        string twin = ImageTwin(b); Check(twin == "", $"The world of a save goes on in the same way ({twin})");
    }

    /// <summary>The gaps between the buildings the settlements raise during the run, to the nearest other building: the least of all, and the least between two that want two cells (not a mine, a tower or a house of the troops).</summary>
    private static (int Built, int Closest, int ClosestWide) Gaps(Skirmish b, System.Collections.Generic.HashSet<uint> old)
    {
        static Rect2I Ground(SkirmishActor a) => new(a.Cell.X - a.Parameters[3] / 2, a.Cell.Y - a.Parameters[4] / 2, a.Parameters[3], a.Parameters[4]);
        static bool Counts(SkirmishActor a) => a.Alive && a.Structure && (BitConverter.ToUInt32(a.Parameters, 0x40) & 0x80) == 0 && (a.Parameters[0x77] & 3) != 0;
        static bool Wide(SkirmishActor a) => (BitConverter.ToUInt32(a.Parameters, 0x40) & 0xf00) is not (0 or 0x400 or 0x900);
        var ai = b.Actors.Where(a => Counts(a) && a.Record[3] != b.Rules.PlayerSlot).ToList(); var fresh = ai.Where(a => !old.Contains(a.Id)).ToList(); int closest = 99, wide = 99;
        foreach (var a in fresh) foreach (var o in ai.Where(o => o != a && o.Record[3] == a.Record[3]))
        {
            var g = Ground(a); var h = Ground(o); int gap = Math.Max(0, Math.Max(Math.Max(h.Position.X - g.End.X, g.Position.X - h.End.X), Math.Max(h.Position.Y - g.End.Y, g.Position.Y - h.End.Y)));
            closest = Math.Min(closest, gap); if (Wide(a) && Wide(o)) wide = Math.Min(wide, gap);
        }
        return (fresh.Count, closest, wide);
    }
    private void WideSiteChecks()
    {
        int ticks = int.TryParse(System.Environment.GetEnvironmentVariable("WILDS_TICKS"), out int t) ? t : 6000; bool measure = System.Environment.GetEnvironmentVariable("WILDS_MEASURE") == "1";
        foreach (bool wide in measure ? new[] { false, true } : [true])
        {
            using var b = StrongBattle(1, 10); b.TakeOpenDoors(); if (wide) b.TakeWideSites(); var old = b.Actors.Select(a => a.Id).ToHashSet();
            Steps(b, ticks); var (built, closest, apart) = Gaps(b, old);
            if (measure) GD.Print($"WILDS wide {wide}: built {built}, closest {closest}, closest of two farms or houses {apart}; {StrongLine(b, b.Rules.EnemySlot)}");
            if (wide) Check(built >= 3 && closest >= 1 && apart >= 2, $"The new buildings stand apart ({built} built, closest {closest}, two cells between farms and houses: {apart})");
        }
        using (var p = StrongBattle(1, 0)) { p.TakeWideSites(); Check(!p.WideSites, "Not for the original AI"); }
    }

    private void WildsSaveChecks()
    {
        foreach (bool image in new[] { true, false })
            using (var b = StrongBattle(1, 1))
            {
                b.Recording = true; b.TakeHostile(); b.TakeTopAi(); b.TakeWideSites(); b.TakeHordeIncome(); b.TakeWildBeasts(); Steps(b, 300);
                var kept = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "wilds", image: image));
                Check(kept is { Hostile: true, TopAi: true, WideSites: true, HordeIncome: true, WildBeasts: true } && kept.UpdatesRun == b.UpdatesRun && kept.Animals.Count(a => a.Alive) == b.Animals.Count(a => a.Alive) && kept.AiResources(kept.Rules.HordeSlot) == b.AiResources(b.Rules.HordeSlot),
                    $"The save keeps them (image {image}: {kept.Animals.Count(a => a.Alive)} of {b.Animals.Count(a => a.Alive)} beasts)");
                kept.Dispose();
            }
    }
}
