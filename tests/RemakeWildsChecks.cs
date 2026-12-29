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
        try { HostileChecks(); TopAiChecks(); HordePayChecks(); BeastChecks(); WideSiteChecks(); WildsSaveChecks(); TaxAndPeopleChecks(); MillChecks(); }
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
            Steps(b, 3 * Long, () => War(b, he));
            Check(own < foe * Skirmish.SureVictory && War(b, he), $"He does not count the armies and declares the war (G184 H01: the request 5 waited for twice the player's army; {own} against {foe}, planned {Planned()})");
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
        Check(b.Animals.Where(a => a.Alive && a.Source.RawRecordHex is null or "").All(a => a.Record[0x19] == a.Template.InitialCondition && a.Record[0x1a] == a.Template.InitialCondition && a.PoolRecord >= 0),
            $"The young have the health of their kind and a place in the pool (G186 B01, B02: {string.Join(" ", b.Animals.Where(a => a.Alive && a.Source.RawRecordHex is null or "").Select(a => a.Record[0x19]).Distinct())})");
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
        // Several updates in one frame (×4) meet the same moments as one update a frame, which is how a journal is played again (G183 W01).
        string Run(int perFrame)
        {
            using var w = StrongBattle(1, 1); w.TakeHordeIncome(); w.TakeWildBeasts(); w.TakeMillDetours(); int horde = w.Rules.HordeSlot;
            foreach (var a in w.Animals.Where(a => a.Alive && a.Source.TemplateIndex == 2).Skip(3).ToList()) w.StrikeForTest(a);
            for (int k = 0; k < 5200 / perFrame; k++) w.Advance(perFrame / 18.2);
            return $"{w.UpdatesRun} updates, {w.Animals.Count(a => a.Alive)} beasts, horde {w.AiResources(horde).Third}";
        }
        string one = Run(1), four = Run(4); Check(one == four, $"Four updates a frame meet the same moments as one ({one}; {four})");
        using (var none = StrongBattle(10, 1)) { none.TakeHordeIncome(); Check(none.HordePay == null, "No pay on a map without the horde (G183 W05)"); }
        foreach (bool image in new[] { true, false })
            using (var b = StrongBattle(1, 1))
            {
                b.Recording = true; b.TakeHostile(); b.TakeTopAi(); b.TakeWideSites(); b.TakeHordeIncome(); b.TakeWildBeasts(); b.TakeEvenTax(); b.TakeCrowds(); b.TakeMillDetours(); Steps(b, 300);
                var kept = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "wilds", image: image));
                Check(kept is { Hostile: true, TopAi: true, WideSites: true, HordeIncome: true, WildBeasts: true, EvenTax: true, Crowds: true, MillDetours: true } && kept.UpdatesRun == b.UpdatesRun && kept.Animals.Count(a => a.Alive) == b.Animals.Count(a => a.Alive) && kept.AiResources(kept.Rules.HordeSlot) == b.AiResources(b.Rules.HordeSlot),
                    $"The save keeps them (image {image}: {kept.Animals.Count(a => a.Alive)} of {b.Animals.Count(a => a.Alive)} beasts)");
                kept.Dispose();
            }
    }
}

public partial class TestRunner
{
    /// <summary>Map 1 of the campaign with the remake's rules and without the test mode, so that the stores move.</summary>
    private Skirmish PlainRemakeBattle()
    {
        MapAssets.Current = 1; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")); var rules = SkirmishMain.CampaignRules(scenario, 0);
        Northwind.Remake.RemakeDirector.Rules(rules); rules.AiLevel = 1; var b = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { ImprovedAi = true };
        SkirmishMain.StartTweaks(b); return b;
    }

    private void TaxAndPeopleChecks()
    {
        using var b = PlainRemakeBattle(); b.GrantPeople(100); var (goods, gold) = b.TributeNow; Check(goods == 2 * b.FreePeople && gold >= 8 * b.FreePeople, $"The original tax: 2 metal and wood a person ({goods}/{gold} for {b.FreePeople})");
        b.TakeEvenTax(); (goods, gold) = b.TributeNow; Check(goods == gold * Skirmish.EvenTaxPercent / 100 && goods > 200, $"Metal and wood are 30 % of the gold ({goods}/{gold})");
        var taxed = new System.Collections.Generic.List<string>(); b.Booked = e => { if (e.Kind == LedgerKind.Tax && e.Slot == b.Rules.PlayerSlot) taxed.Add($"{e.Metal}/{e.Wood}/{e.Gold}"); };
        Steps(b, b.NextTax.Updates + 4); b.Booked = null; string paid = taxed.FirstOrDefault() ?? "";
        Check(paid.StartsWith($"{gold * Skirmish.EvenTaxPercent / 100}/{gold * Skirmish.EvenTaxPercent / 100}/"), $"The collection pays them ({paid}, gold {gold})");
        Check(b.PeopleLimit < 10000, $"The original limit of the people ({b.PeopleLimit})");
        b.TakeCrowds(); uint before = b.FreePeople; Steps(b, 4000); Check(b.PeopleLimit == 10000 && b.FreePeople > before, $"Up to 10000 and still growing ({before} -> {b.FreePeople})");
    }

    private void MillChecks()
    {
        using var b = PlainRemakeBattle(); b.TakeMillDetours(); var home = b.PlayerCastle.Cell; var mills = new System.Collections.Generic.List<SkirmishActor>();
        b.SetResources(new ResourceQuad(20000, 20000, 20000, 0)); b.GrantPeople(40);
        foreach (var cell in (from r in Enumerable.Range(4, 30) from y in Enumerable.Range(-r, 2 * r + 1) from x in Enumerable.Range(-r, 2 * r + 1) where Math.Max(Math.Abs(x), Math.Abs(y)) == r select home + new Vector2I(x, y)))
        {
            if (mills.Count == 2) break;
            if (b.ProbeMill(cell).Status != ConstructionPlacementStatus.Clear || mills.Any(m => Math.Max(Math.Abs(m.Cell.X - cell.X), Math.Abs(m.Cell.Y - cell.Y)) < 12)) continue;
            if (!Enumerable.Range(-5, 11).SelectMany(dy => Enumerable.Range(-5, 11).Select(dx => cell + new Vector2I(dx, dy))).Any(b.Harvestable)) continue;
            var mill = b.SpawnForTest(4, cell, 0); mill.ConstructionRemaining = 0; mills.Add(mill);
        }
        Check(mills.Count == 2, $"Two sawmills near the forest ({mills.Count})"); if (mills.Count < 2) return;
        for (int k = 0; k < 10; k++) b.QueueWorker(); Steps(b, 1500);
        var men = b.Actors.Where(a => a is { Team: 0, Alive: true, Worker: true }).ToList();
        var tree = Enumerable.Range(0, 400).Select(k => mills[0].Cell + new Vector2I(k % 20 - 10, k / 20 - 10)).Where(b.Harvestable).OrderBy(c => (c - mills[0].Cell).LengthSquared()).First();
        b.GatherTimber(men.Select(a => a.Id), tree);
        // One loaded man sent to the other sawmill delivers there.
        SkirmishActor? carrier = null; Steps(b, 6000, () => (carrier = men.FirstOrDefault(a => a.Alive && a.Record[0x31] != 0)) != null);
        Check(carrier != null, $"A man has cut his wood ({men.Count} men)"); if (carrier == null) return;
        b.DetourForTest(carrier, mills[1]); int nearest = 99; uint wood = b.Wood;
        Steps(b, 3000, () => { nearest = Math.Min(nearest, Math.Max(Math.Abs(carrier.Cell.X - mills[1].Cell.X), Math.Abs(carrier.Cell.Y - mills[1].Cell.Y))); return carrier.Record[0x31] == 0; });
        Check(carrier.Record[0x31] == 0 && nearest <= 4 && carrier.DetourMill == 0, $"He takes it to the other sawmill (came within {nearest} cells, wood {wood} -> {b.Wood}, load {carrier.Record[0x31]}, {carrier.JobText}, +14 {carrier.Record[0x14]:x2}, at {carrier.Cell}, mill {mills[1].Cell}, alive {carrier.Alive}, detour {carrier.DetourMill})");
        Steps(b, 9000); GD.Print($"WILDS mills: {men.Count} men at one sawmill, {b.MillJams} jams in 9000 updates, the last {(b.MillJamDetoured ? "sent elsewhere" : "waited")}");
        // A sawmill burnt below its working health takes no wood: nobody is sent to it (G188 Q02).
        mills[1].Record[0x19] = (byte)mills[1].Parameters[0x46]; int jams = b.MillJams; bool sent = false;
        Steps(b, 9000, () => { sent |= b.Actors.Any(a => a.DetourMill == mills[1].Id); return false; });
        Check(!sent, $"Nobody goes to a burnt sawmill ({b.MillJams - jams} jams meanwhile)");
    }
}
