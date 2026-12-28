using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>The levels of the buildings of the remake (docs/remake.md, «Уровни зданий»): the price and the time, what every building gets, the long queue, the towers that improve by themselves, the save, the AI, the panel.</summary>
    private async System.Threading.Tasks.Task RemakeGradeChecks()
    {
        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        await Frames(2); var director = RemakeDirector.Install(GetTree()); RemakeSettings.Keep = false; RemakeSettings.ImproveAlone(false); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game);
        await Frames(3); var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); game.SetProcess(false);
        void Run(Skirmish w, double seconds) { for (int k = 0; k < seconds * 18.2; k++) w.Advance(1 / w.Rules.TicksPerSecond); }
        Skirmish Fresh(bool on = true, int level = 0)
        {
            SkirmishMain.ExtraRules = x => { RemakeDirector.Rules(x); x.Grades = on; x.PlayerStartBoost = 20; x.Fauna = false; x.AiLevel = level; }; game.Restart(); var w = game.Battle; w.SetAutoGrades(false); w.GrantPeople(200); byte p = (byte)w.Rules.PlayerSlot, e = (byte)w.Rules.EnemySlot;
            w.Diplomacy.Hostile[p] |= 1u << e; w.Diplomacy.Hostile[e] |= 1u << p; w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p] = 1; return w;
        }
        var b = Fresh(); int me = b.Rules.PlayerSlot, he = b.Rules.EnemySlot;
        Vector2I Site(int index) { for (int r = 4; r < 24; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++) { var c = b.PlayerCastle.Cell + new Vector2I(x, y); if (b.ProbeIndex(index, c).Status == ConstructionPlacementStatus.Clear) return c; } throw new InvalidOperationException($"no site for {index}"); }
        SkirmishActor House(int index) { var a = b.SpawnForTest(index, Site(index), 0); Run(b, .2); return a; }
        // What is spawned for a check stands as its foundation: the picture of the finished building.
        void Look(IEnumerable<SkirmishActor> houses) { foreach (var a in houses) BitConverter.TryWriteBytes(a.Record.AsSpan(1), (ushort)(a.Index02 switch { 3 => 903, 4 => 932, 6 => 1030, 9 => 1159, 12 => 1676, 13 => 1616, 15 => 1648, 22 => 2789, 23 => 2808, 24 => 2834, _ => a.Frame })); }
        void Rich() => b.SetResources(new(20000, 20000, 20000, 200));

        // The work: the price, the time, the way back, the save.
        Rich(); var farm = House(9); Check(farm is { Grade: 0, ConstructionRemaining: <= 0 } && b.CanImprove(farm), "A finished farm can be improved"); int people = (int)b.Population.FarmSupport; var purse = b.Resources;
        Check(b.Improve(farm) && !b.Improve(farm) && purse.Second - b.Resources.Second == 15 && purse.Third - b.Resources.Third == 25, $"Half of its price ({purse.Second - b.Resources.Second}, {purse.Third - b.Resources.Third})");
        Check(b.CancelImprove(farm) && b.Resources == purse && !b.CancelImprove(farm), "The whole price comes back"); b.Improve(farm); Run(b, 20); Check(farm.Grade == 0 && b.GradeWork(farm).Share is > .4 and < .6, "Half of the work");
        var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "", image: true)); Check(again.Find(farm.Id) is { } half && Math.Abs(half.GradeLeft - farm.GradeLeft) < 1e-9, "The image keeps the work"); again.Dispose();
        Run(b, 22); Check(farm.Grade == 1, "The first level after 40 seconds"); Run(b, 3); Check((int)b.Population.FarmSupport == people + 5, $"It feeds half as many more ({people}, {b.Population.FarmSupport})");
        b.SetGradeForTest(farm, 3); Run(b, 3); Check((int)b.Population.FarmSupport == people + 20 && !b.CanImprove(farm), "Three times the people at the end"); Check(b.Toughness(farm) == 300, "Three times the walls");
        var tax = b.NextTax; var church = House(24); Check(b.PriceOf(church).Fourth == 10, "The church takes ten people"); Check(b.NextTax.Gold == tax.Gold, "The church alone gives nothing, as in the original"); uint free = b.FreePeople; b.SetGradeForTest(church, 1); Check(b.NextTax.Gold - tax.Gold == 4 * (int)free, "The tithe: half of the tax more"); b.SetGradeForTest(church, 3); Check(b.NextTax.Gold - tax.Gold == 16 * (int)free, "and twice as much more");
        var (updates, goods, gold) = b.NextTax; long told = 0; b.Booked += l => { if (l.Slot == me && l.Kind == LedgerKind.Tax) told += l.Gold; }; Run(b, updates / 18.2 + 1); Check(told >= 24 * (long)free && told % 24 == 0, $"The tax brings it ({told}, {free} people)"); b.Booked = null;

        // The mill: the training, the smithy, the improving.
        b = Fresh(); Rich(); var barracks = House(3); double Train() { Rich(); b.QueueBarracksMilitia(barracks); b.StartProduction(barracks); uint last = b.LastRecruitId; int n = 0; for (; n < 4000 && b.LastRecruitId == last; n++) b.Advance(1 / b.Rules.TicksPerSecond); Run(b, 6); return n; }
        var mill = House(23); Run(b, 15); double plain = Train(); b.SetGradeForTest(mill, 1); double one = Train(); b.SetGradeForTest(mill, 2); double two = Train(); b.SetGradeForTest(mill, 3); double three = Train(); GD.Print($"A militiaman with a mill: {plain}, {one}, {two}, {three} updates");
        Check(plain / one is > 1.4 and < 1.6 && plain / two is > 1.85 and < 2.15 && plain / three is > 2.7 and < 3.3, "The mill makes the training 1.5, 2, 3 times faster"); Check(b.MillSpeed(me) == 3 && b.MillSpeed(he) == 1, "Each people has its own");
        var smithy = b.BuildSmithy(Site(12))!; for (int k = 0; k < 200 && smithy.ConstructionRemaining > 0; k++) Run(b, 1); b.Forge(smithy, UpgradeKind.FootAttack); Run(b, 21); Check(b.UpgradeLevel(me, UpgradeKind.FootAttack) == 1, "The smithy forges three times faster"); b.SetGradeForTest(smithy, 3); Check(b.WorkSpeed(smithy) == 4, "and four times with its own last level"); b.Improve(barracks); Run(b, 14); Check(barracks.Grade == 1, "and the masons work so");
        var lab = House(12); lab.Record[0x22] = lab.Record[0x23] = 1; double Pays() { if (lab.Record[0x15] != 0) BitConverter.TryWriteBytes(lab.Record.AsSpan(0x24), 5000); long paid = 0; b.Booked = l => { if (l.Kind == LedgerKind.Research && l.Slot == me) paid -= l.Gold; }; Run(b, 1024 / 18.2); b.Booked = null; return paid; }
        b.SetGradeForTest(mill, 0); double slow = Pays(); b.SetGradeForTest(mill, 1); double quick = Pays(); b.SetGradeForTest(mill, 3); double quickest = Pays(); GD.Print($"The laboratory pays {slow}, {quick}, {quickest} in 1024 updates"); Check(slow > 0 && quick == slow * 1.5 && quickest == slow * 3, "The research goes 1.5 and 3 times faster"); b.SetGradeForTest(lab, 3); double both = Pays(); b.SetGradeForTest(mill, 0); double own = Pays(); b.SetGradeForTest(lab, 2); double some = Pays(); GD.Print($"with its own level {both}, {own}, {some}"); Check(both == slow * 4 && own == slow * 2 && some == slow * 1.5, "The level of the laboratory is added");

        // The loads.
        b = Fresh(); Rich(); var saw = House(4); b.SetGradeForTest(saw, 2); long wood = 0; b.Booked = l => { if (l.Kind == LedgerKind.Mined && l.Slot == me) wood += l.Wood; }; uint had = b.Wood; saw.Record[0x23] = 1; saw.Record[0x24] = 1; Run(b, 1); Check(b.Wood - had == 20 && wood == 20, $"The sawmill of the second level gives 20 for a load ({b.Wood - had}, {wood})");
        foreach (byte ore in new byte[] { 1, 2 })
        {
            long mined = 0; b.Booked = l => { if (l.Kind == LedgerKind.Mined && l.Slot == me) mined += l.Gold + l.Metal; }; var castle = b.PlayerCastle; var worker = b.SpawnForTest(10, castle.Cell + new Vector2I(4, 6), 0); var stores = b.Resources;
            Check(b.HaulForTest(worker, ore, 3) && mined == 300 && b.Gold - stores.Third == (ore == 1 ? 300u : 0) && b.Metal - stores.First == (ore == 2 ? 300u : 0), $"A load from a mine of the third level is worth 300 ({mined})");
        }
        b.Booked = null;

        // The long queue and three at once.
        barracks = House(3); Rich(); b.CancelRecruitment(barracks); int taken = 0; while (taken < 40 && b.OrderUnit(barracks, 0)) taken++; Check(taken == 5, $"Five orders without a level ({taken}, {b.Orders(barracks).Count}, {barracks.Grade})"); b.CancelRecruitment(barracks);
        b.SetGradeForTest(barracks, 2); for (int k = 0; k < 5; k++) b.OrderUnit(barracks, 0); b.StartProduction(barracks); Run(b, 3); Check(b.Orders(barracks).Count(o => o.Share >= 0) == 2, "Two at once from the second level"); b.CancelRecruitment(barracks); Rich();
        foreach (var (grade, most) in new[] { (1, 8), (2, 10), (3, 15) }) { b.SetGradeForTest(barracks, grade); taken = 0; while (taken < 40 && b.OrderUnit(barracks, (byte)(taken % 2))) taken++; Check(taken == most && b.Orders(barracks).Count == most, $"{most} orders at the level {grade} ({taken})"); if (grade < 3) { b.CancelRecruitment(barracks); Check(Skirmish.QueueCount(barracks) == 0, "All are taken back at once"); } }
        purse = b.Resources; b.StartProduction(barracks); Run(b, 3); var work = b.Orders(barracks); Check(work.Count(o => o.Share >= 0) == 3 && work.Count == 15, $"Three in work ({work.Count(o => o.Share >= 0)} of {work.Count})"); Check(purse.Fourth - b.Resources.Fourth == 3, "Three are paid for");
        again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "", image: true)); Run(again, 5); Run(b, 5); Check(again.Orders(again.Find(barracks.Id)!).SequenceEqual(b.Orders(barracks)), "The image goes on in the same way"); again.Dispose();
        int people0 = (int)b.FreePeople; Check(b.CancelOrderAt(barracks, 101) && b.Orders(barracks).Count == 14 && b.FreePeople == people0 + 1, "One of the side is taken back with its man"); Check(b.CancelOrderAt(barracks, 7) && b.Orders(barracks).Count == 13 && !b.CancelOrderAt(barracks, 30), "and one that waits");
        int came = 0, from = (int)(b.Elapsed * 10); b.Booked = l => { if (l.Kind == LedgerKind.Made && l.Slot == me) came++; }; for (int k = 0; k < 900 && Skirmish.QueueCount(barracks) > 0; k++) { Run(b, 1); if (k % 20 == 0) b.SetResources(b.Resources with { Fourth = 100 }); } b.Booked = null; Check(came == 13, $"All of them come out ({came}) in {(int)(b.Elapsed * 10 - from) / 10} s");
        for (int k = 0; k < 6; k++) b.OrderUnit(barracks, 0); b.StartProduction(barracks); Run(b, 3); b.StopProduction(barracks); Run(b, 1); Check(b.Orders(barracks) is { Count: 6 } still && still.TrueForAll(o => o.Share < 0), "«Отмена» stops all three and keeps the queue"); b.StartProduction(barracks); Run(b, 3); Check(b.Orders(barracks).Count(o => o.Share >= 0) == 3, "and they begin again");
        Check(b.HandOver(barracks, (byte)he) && barracks.Lines == null && barracks.Waiting == null && barracks.Grade == 3, "Who takes the barracks gets the level, not the work");

        // The towers.
        (int Shots, int Lost) Shoot(TowerKind kind, int grade)
        {
            b = Fresh(); var tower = b.SpawnForTest(13, Site(13), 0); tower.TowerKind = kind; b.SetGradeForTest(tower, grade); Run(b, 6); b.SeedForTest(7, 9); int index = kind == TowerKind.Plain ? 0 : 3; var foe = b.SpawnForTest(index, index == 0 ? Near(tower) : tower.Cell + new Vector2I(7, 0), 1); var at = foe.Position; int shots = 0, lost = 0, load = 0, full = foe.Health;
            for (int k = 0; k < 60 * 18; k++)
            {
                b.Advance(1 / b.Rules.TicksPerSecond); if (tower.Record[0x24] < load) shots++; load = tower.Record[0x24]; if (foe.Health < full) { lost += full - foe.Health; foe.Health = full; }
                if (index == 0 && foe.Position != at) Teleport(b, foe, (uint)at.X, (uint)at.Y);
            }
            return (shots, lost);
        }
        Vector2I Near(SkirmishActor from) { for (int r = 3; r < 8; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++) if (Math.Max(Math.Abs(x), Math.Abs(y)) == r && b.ProbeIndex(13, from.Cell + new Vector2I(x, y)).Status == ConstructionPlacementStatus.Clear) return from.Cell + new Vector2I(x, y); throw new InvalidOperationException("no place"); }
        foreach (var kind in new[] { TowerKind.Catapult, TowerKind.Ballista, TowerKind.Plain })
        {
            var all = Enumerable.Range(0, 4).Select(g => Shoot(kind, g)).ToArray(); GD.Print($"{kind} in a minute, shots and damage by level: {string.Join(", ", all)}");
            Check(all[1].Shots / (float)all[0].Shots is > 1.15f and < 1.35f && all[2].Shots / (float)all[0].Shots is > 1.4f and < 1.6f && all[3].Shots / (float)all[0].Shots is > 1.9f and < 2.1f, "The speed"); if (kind != TowerKind.Plain) Check(all[1].Lost > all[0].Lost && all[3].Lost > all[1].Lost && all[3].Lost > all[0].Lost * 2.5, "The damage");
        }
        b = Fresh(); var guard0 = b.SpawnForTest(13, Site(13), 0); foreach (int g in new[] { 1, 2, 3 }) { b.SetGradeForTest(guard0, g); Check(guard0.Parameters[0x72] == 9 + g && guard0.Parameters[0x47] == Convert.FromHexString(guard0.Template.RawRecordHex)[0x47] + g, "A cell more for a level"); }
        b = Fresh(); var second = b.SpawnForTest(13, Site(13), 0); second.TowerKind = TowerKind.Scout; second.NoAutoGrade = true; b.SetGradeForTest(second, 1); Check(Skirmish.ScoutSight(second) == 15 && Reach.Of(second)!.Value.Radius == 15.5f * 32, "The scout sees further");
        for (int far = 13; far <= 24; far += 11) { b.SetGradeForTest(second, far == 13 ? 1 : 3); Run(b, 1); Check(b.Scouted(second.Cell + new Vector2I(0, far), me) && !b.Scouted(second.Cell + new Vector2I(0, far == 13 ? 16 : 25), me), $"The sight of the scout to {far}"); }

        // The improving by itself: the order of the user, ten prices in the stores, no third level while a building is below the second.
        b = Fresh(); b.SetAutoGrades(true); b.SetResources(new(0, 0, 0, 50)); foreach (var a in b.Actors.Where(a => a.Team == 0 && a.Structure && Skirmish.Gradable(a) && a != b.PlayerCastle).ToList()) b.StrikeForTest(a); Run(b, 12);
        foreach (int kind in new[] { 22, 15, 3, 23, 13, 6, 4, 24, 9 }) House(kind); farm = b.Actors.First(a => a is { Team: 0, Index02: 9, Alive: true }); b.SetResources(new(99999, 149, 249, 50)); Run(b, 5); Check(farm.GradeLeft <= 0 && b.NextAutoGrade() == farm, "Less than ten prices: it waits");
        b.SetResources(new(99999, 150, 250, 50)); Run(b, 3); Check(farm.GradeLeft > 0 && b.Wood == 135, $"Ten prices: it begins ({b.Wood})"); b.CancelImprove(farm); b.SetAutoGrades(false); Rich(); Run(b, 5); Check(farm.GradeLeft <= 0 && b.NextAutoGrade() == null, "Switched off"); b.SetAutoGrades(true);
        var turns = new List<(int Kind, int Level)>(); b.SetCheats(SkirmishCheats.FastBuildings); var was = b.Actors.Where(a => a.Team == 0).ToDictionary(a => a.Id, a => a.Grade);
        int[] order = [9, 24, 4, 6, 13, 23, 3, 15, 22, 2]; b.SetResources(new(99999, 99999, 99999, 50)); Check(b.AutoGradeTurns().Select(a => (int)a.Index02).SequenceEqual(order), $"The farms, the church, the sawmills, the mines, the towers, the mills, the barracks, the factory, the stables, the castle ({string.Join(" ", b.AutoGradeTurns().Select(a => a.Index02))})");
        b.SetCheats(default); var every = b.AutoGradeTurns(); Run(b, 3); Check(every.TrueForAll(a => a.GradeLeft > 0) && b.NextAutoGrade() == null, "All of them at the same time");
        foreach (var a in every) b.CancelImprove(a); b.SetGradeForTest(every[0], 1); var dear = b.AutoGradeNeeds(every[1]); var cheap = b.AutoGradeNeeds(every[0]); b.SetResources(new(99999, 99999, cheap.Third, 50)); Run(b, 3); Check(every[0].GradeLeft > 0 && every.Count(a => a.GradeLeft > 0) == 1 && cheap.Third < dear.Third, "Only what the stores are enough for");
        b.CancelImprove(every[0]); b.SetGradeForTest(every[0], 0); b.SetGradeForTest(every[1], 1); dear = b.AutoGradeNeeds(every[1]); b.SetResources(new(99999, 99999, dear.Third - 1, 50)); Run(b, 3); Check(every[1].GradeLeft <= 0 && every.Count(a => a.GradeLeft > 0) > 1, "Who is too dear does not hold up the others");
        foreach (var a in every) { b.CancelImprove(a); b.SetGradeForTest(a, 0); } b.SetCheats(SkirmishCheats.FastBuildings); bool early = false;
        for (int k = 0; k < 18 * 300 && b.NextAutoGrade() is not null | b.Actors.Any(a => a.Team == 0 && a.GradeLeft > 0); k++) { if (k % 18 == 0) b.SetResources(new(99999, 99999, 99999, 50)); b.Advance(1 / b.Rules.TicksPerSecond); early |= every.Exists(a => a is { Grade: 2, GradeLeft: > 0 } or { Grade: 3 }) && every.Exists(a => a.Grade < 2); foreach (var a in b.Actors) if (was.TryGetValue(a.Id, out byte old) && a.Grade > old) { was[a.Id] = a.Grade; turns.Add((a.Index02, a.Grade)); } }
        GD.Print($"By itself: {string.Join(" ", turns)}"); Check(!early && every.TrueForAll(a => a.Grade == 3), "No third level before all have the second; in the end all have the third");
        again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "", image: true)); Check(!again.NoAutoGrades && again.GradesAtOnce && again.PlayerCastle.Grade == 3, "The image keeps the levels"); again.Dispose(); b.SetCheats(default);

        // The toughness, the castle.
        int Beaten(int index, int grade)
        {
            b = Fresh(); foreach (var t in b.Actors.Where(a => a.Team == 0 && a.Index02 == 13)) t.Health = 0; var house = index == 2 ? b.PlayerCastle : House(index); house.NoAutoRepair = true; b.SetGradeForTest(house, grade); b.SeedForTest(3, 5); int lost = 0; for (int k = 0; k < 300; k++) { int before = house.Health; b.BlowForTest(house, 5); lost += before - house.Health; house.Health = before; } return lost;
        }
        int bare = Beaten(9, 0), l1 = Beaten(9, 1), l3 = Beaten(9, 3), keep = Beaten(2, 3); GD.Print($"300 blows of 5: {bare}, level 1 {l1}, level 3 {l3}, the castle {keep}"); Check(bare == 1500 && l1 is > 930 and < 1070 && l3 is > 440 and < 560 && keep is > 290 and < 410, "The walls bear 1.5 and 3 times more, those of the castle more still");
        int Burns(int grade)
        {
            b = Fresh(); var house = House(3); house.NoAutoRepair = true; b.SetGradeForTest(b.PlayerCastle, grade); b.IgniteForTest(house); int full = house.Health; Run(b, 60); return full - house.Health;
        }
        int wild = Burns(0), fought = Burns(1), quickly = Burns(3); GD.Print($"A fire takes in a minute {wild}, with the castle 1 {fought}, 3 {quickly}"); Check(wild > 10 && fought < wild / 2 && quickly <= fought && !b.Stones.Any(r => r[0] is OriginalBurnRules.Small or OriginalBurnRules.Medium or OriginalBurnRules.Large), "The people of the castle put it out");
        double Raise(int grade) { b = Fresh(); Rich(); b.SetGradeForTest(b.PlayerCastle, grade); var site = b.BuildBarracks(Site(3))!; int n = 0; for (; n < 9000 && site.ConstructionRemaining > 0; n++) b.Advance(1 / b.Rules.TicksPerSecond); return n; }
        double r0 = Raise(0), r1 = Raise(1), r2 = Raise(2), r3 = Raise(3); GD.Print($"A barracks is raised in {r0}, {r1}, {r2}, {r3} updates"); Check(r0 / r1 is > 1.2 and < 1.3 && r0 / r2 is > 1.45 and < 1.55 && r0 / r3 is > 1.9 and < 2.1, "The castle builds faster");
        float radius = (float)b.Rules.Economy.BuildRadius; Check(b.ReachCentres().First().Radius == 2 * radius, "The border is twice as wide");

        // The panel.
        b = Fresh(); Rich(); barracks = House(3); mill = House(23); church = House(24); var guard = b.SpawnForTest(13, Site(13), 0); guard.NoAutoGrade = true; b.SetGradeForTest(mill, 2); b.SetGradeForTest(church, 1); Run(b, 1); Look([barracks, mill, church, guard]);
        game.SelectOne(barracks.Id); var card = overlay.Panel.Commands.Card(); var button = card.Find(c => c.Grade == GradeAct.Improve)!; Check(button is { Cell: 8, Key: "F", Enabled: true } && card.Select(c => c.Cell).Distinct().Count() == card.Count, "The button has its own cell");
        overlay.Panel.Pointer = overlay.Panel.CellRect(8).GetCenter(); game.FocusWorld(barracks.Position); game.QueueRedraw(); await RemakeShot("remake-grades-barracks"); Check(overlay.Panel.Commands.PressKey("F", false) && barracks.GradeLeft > 0 && !overlay.Panel.Commands.PressKey("F", false), "F begins the work, F does not end it"); Run(b, 15); overlay.Panel.Pointer = null; await RemakeShot("remake-grades-work");
        overlay.Panel.Press(overlay.Panel.CellRect(8).GetCenter(), MouseButton.Left); Check(barracks.GradeLeft <= 0, "A click takes it back"); b.SetGradeForTest(barracks, 3); for (int k = 0; k < 13; k++) overlay.Producers.Order(k % 3 == 0 ? 1 : 0); Run(b, 10); Check(b.Orders(barracks).Count == 13, "The panel fills the long queue"); game.QueueRedraw(); await RemakeShot("remake-grades-queue");
        Check(Enumerable.Range(0, 15).All(k => overlay.Panel.InfoRect.Encloses(overlay.Panel.OrderRect(k, 15))), "It fits into its box"); overlay.Panel.Press(overlay.Panel.OrderRect(1, 15).GetCenter(), MouseButton.Left); Check(b.Orders(barracks).Count == 12, "A click takes one out");
        // What the level gives: the panel and the pointer.
        Check(overlay.Panel.GradeLines(mill).Count == 3 && overlay.Panel.GradeLines(mill)[1].Contains("100 %") && overlay.Panel.GradeLines(guard).Count == 0, "The lines of the level; none without a level"); overlay.Panel.TipAt = mill.Position; var words = overlay.Panel.TipLines(); Check(words.Count == 4 && words[0].Text.EndsWith("уровень II"), $"The hint under the pointer ({string.Join("; ", words.Select(t => t.Text))})"); game.SelectOne(mill.Id); game.FocusWorld(mill.Position); await RemakeShot("remake-grades-mill"); overlay.Panel.TipAt = null;
        var pit = House(6); b.SetGradeForTest(pit, 3); foreach (var (better, shot) in new[] { (pit, "mine"), (church, "church"), (b.PlayerCastle, "keep") }) { if (better.Grade == 0) b.SetGradeForTest(better, 2); game.SelectOne(better.Id); game.FocusWorld(better.Position); game.QueueRedraw(); await RemakeShot($"remake-grades-gives-{shot}"); }
        b.SetGradeForTest(b.PlayerCastle, 0); b.SetGradeForTest(guard, 2); game.SelectOne(guard.Id); await RemakeShot("remake-grades-gives-tower"); b.SetGradeForTest(guard, 0);
        game.SelectOne(guard.Id); Run(b, 1); card = overlay.Panel.Commands.Card(); Check(card.Find(c => c.Grade == GradeAct.Auto) is { Armed: false } && overlay.Panel.Commands.PressKey("G", false) && !guard.NoAutoGrade, "The switch of the tower"); b.SetGradeForTest(guard, 2); overlay.Panel.Pointer = overlay.Panel.CellRect(8).GetCenter(); game.FocusWorld(guard.Position); await RemakeShot("remake-grades-tower"); overlay.Panel.Pointer = null;
        game.SelectOne(b.PlayerCastle.Id); card = overlay.Panel.Commands.Card(); Check(card.Exists(c => c.Grade == GradeAct.Improve) && card.Select(c => c.Cell).Distinct().Count() == card.Count, "The castle has the button too"); overlay.Panel.Pointer = overlay.Panel.CellRect(card.Find(c => c.Grade == GradeAct.Improve)!.Cell).GetCenter(); game.FocusWorld(b.PlayerCastle.Position); await RemakeShot("remake-grades-castle"); overlay.Panel.Pointer = null;

        // The window of the levels, the look.
        b = Fresh(); b.SetResources(new(400, 400, 400, 30)); int[] kinds = [9, 9, 9, 9, 4, 6, 3, 15, 22, 23, 24, 12, 13, 13]; var shown = kinds.Select(House).ToList(); shown[13].TowerKind = TowerKind.Catapult; for (int k = 0; k < shown.Count; k++) b.SetGradeForTest(shown[k], k % 4); b.SetGradeForTest(shown[13], 2);
        Look(shown); overlay.Panel.Press(overlay.Panel.HousesButton.GetCenter(), MouseButton.Left); Check(overlay.Panel.HousesOpen && !overlay.WindowOpen, "The window opens, the battle goes on"); var houses = overlay.Panel.Houses(); Check(houses.All(a => a.Grade < 3) && houses.Select(a => (int)a.Grade).SequenceEqual(houses.Select(a => (int)a.Grade).Order()) && houses.Count >= 12, $"The lowest first ({houses.Count})");
        var low = houses[0]; overlay.Panel.Press(overlay.Panel.RaiseRect(0).GetCenter(), MouseButton.Left); Check(low.GradeLeft > 0, "The button of a line improves"); Run(b, 12); Check(overlay.Panel.Houses()[0] == low, "What is improved stands first"); overlay.Panel.Press(overlay.Panel.HouseRow(1).Position + new Vector2(20, 20), MouseButton.Left); Check(game.Selection.Single() == overlay.Panel.Houses()[1].Id, "A line shows its building");
        game.FocusWorld(b.PlayerCastle.Position); await RemakeShot("remake-grades-window"); overlay.Panel.Press(overlay.Panel.LevelRect(2).GetCenter(), MouseButton.Left); Check(overlay.Panel.Houses().All(a => a.Grade == 1) && overlay.Panel.Houses().Count > 0, "The filter of the level"); overlay.Panel.Press(overlay.Panel.LevelRect(0).GetCenter(), MouseButton.Left);
        overlay.Panel.Press(overlay.Panel.AutoRect.GetCenter(), MouseButton.Left); Check(RemakeSettings.AutoGrade, "The switch in the window"); overlay.Panel.Press(overlay.Panel.AutoButton.GetCenter(), MouseButton.Left); Check(!RemakeSettings.AutoGrade, "and at the edge"); overlay.Panel.Press(overlay.Panel.HousesButton.GetCenter(), MouseButton.Left); Check(!overlay.Panel.HousesOpen, "It closes");
        foreach (int g in new[] { 0, 1, 2, 3 }) { foreach (var a in shown) b.SetGradeForTest(a, g); game.QueueRedraw(); if (g is 1 or 2 or 3) await RemakeShot($"remake-grades-look-{g}"); }

        // The journal, the AI, the rule off.
        b = Fresh(); farm = House(9); b = Fresh(); Rich(); var laid = b.PlayerCastle; b.GrantPeople(1); var journal = SkirmishSave.Capture(b, "grades"); b = SkirmishMain.RestoreSkirmish(journal); b.Improve(b.PlayerCastle); Run(b, 42); int level = b.PlayerCastle.Grade; again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "grades")); Check(level == 1 && again.PlayerCastle.Grade == 1, "The journal repeats the order"); again.Dispose();
        b = Fresh(level: 9); foreach (int k in new[] { 9, 9, 9, 4, 23, 3, 13 }) for (int r = 5; r < 20; r++) { var c = b.Actors.First(a => a.Record[3] == he && a.Index02 == 2).Cell + new Vector2I(r, k % 5 - 2); if (b.ProbeIndex(k, c).Status == ConstructionPlacementStatus.Clear) { b.SpawnForTest(k, c, 1); break; } }
        for (int k = 0; k < 40; k++) { b.SetWallet(1, new(9000, 9000, 9000, 20)); Run(b, 15); } var theirs = b.Actors.Where(a => a.Alive && a.Record[3] == he && a.Grade > 0).ToList(); GD.Print($"The AI in ten minutes: {string.Join(", ", theirs.Select(a => $"{a.Title} {a.Grade}"))}"); Check(theirs.Count >= 5, "The rich AI improves its buildings");
        b = Fresh(false); Rich(); farm = House(9); Check(!b.Improve(farm) && b.QueueLimit(b.PlayerCastle) == 5 && b.MillSpeed(me) == 1 && !overlay.Panel.Commands.Card().Exists(c => c.Grade != GradeAct.None), "Without the rule there are no levels");
        director.QueueFree(); game.QueueFree(); await Frames(1); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
}
