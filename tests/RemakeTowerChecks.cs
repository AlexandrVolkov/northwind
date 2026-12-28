using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>The towers of the remake (docs/remake.md): the machines and the scout, their price and work, what they hit, the forest, the save.</summary>
    private async System.Threading.Tasks.Task RemakeTowerChecks()
    {
        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        await Frames(2); var director = RemakeDirector.Install(GetTree()); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game);
        await Frames(3); var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); game.SetProcess(false);
        void Run(Skirmish w, double seconds) { for (int k = 0; k < seconds * 18.2; k++) w.Advance(1 / w.Rules.TicksPerSecond); }
        Skirmish Fresh(bool on = true)
        {
            SkirmishMain.ExtraRules = x => { RemakeDirector.Rules(x); x.TowerKinds = on; x.PlayerStartBoost = 20; x.Fauna = false; }; game.Restart(); var w = game.Battle; w.GrantPeople(60); byte p = (byte)w.Rules.PlayerSlot, e = (byte)w.Rules.EnemySlot;
            w.Diplomacy.Hostile[p] |= 1u << e; w.Diplomacy.Hostile[e] |= 1u << p; w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p] = 1; return w;
        }
        // A bare field for the tower with the lane to its right.
        Vector2I Field(Skirmish w)
        {
            var home = w.PlayerCastle.Cell;
            for (int r = 6; r < 60; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++)
            {
                if (Math.Max(Math.Abs(x), Math.Abs(y)) != r) continue; var c = home + new Vector2I(x, y);
                if (Enumerable.Range(-2, 13).All(k => Enumerable.Range(-3, 7).All(v => w.CanStand(w.Hero, c + new Vector2I(k, v)) && !w.InForestCell(c + new Vector2I(k, v))))) return c;
            }
            throw new InvalidOperationException("no field");
        }
        var b = Fresh(false); var tower = b.SpawnForTest(13, Field(b), 0); Run(b, 1);
Check(b.BuildTower(TowerKind.Scout, tower.Cell + new Vector2I(6, 0)) == null, "Without the rule there are no such towers");

        var found = new Dictionary<TowerKind, (int Kills, int Damage)>();
        foreach (var kind in new[] { TowerKind.Plain, TowerKind.Catapult, TowerKind.Ballista })
        {
            int kills = 0, wall = 0, told = 0; double time = 0;
            for (byte seed = 0; seed < 4; seed++)
            {
                b = Fresh(); tower = b.SpawnForTest(13, Field(b), 0); tower.TowerKind = kind; Run(b, 6); b.SeedForTest((byte)(seed * 40), seed);
                var men = Enumerable.Range(0, 12).Select(k => b.SpawnForTest(k % 2 == 0 ? 0 : 18, tower.Cell + new Vector2I(9 + k / 6, k % 6 - 3), 1)).ToArray();   // militia and knights by halves
                b.Booked = l => { if (l.Kind == LedgerKind.Slain && l.Other == (int)tower.Id && men.Contains(l.Actor!)) told++; }; double start = b.Elapsed; b.Attack(men.Select(a => a.Id), tower.Id); foreach (var a in men) a.Target = tower.Id;
                Run(b, 45); kills += men.Count(a => !a.Alive); time += b.Elapsed - start;
                b = Fresh(); tower = b.SpawnForTest(13, Field(b), 0); tower.TowerKind = kind; Run(b, 6); var house = b.SpawnForTest(3, tower.Cell + new Vector2I(7, 0), 1); int full = house.Health, before = full; for (int k = 0; k < 1092; k++) { b.Advance(1 / b.Rules.TicksPerSecond); wall += Math.Max(0, before - house.Health); before = house.Health; }
            }
            found[kind] = (kills, wall); Check(told > 0 && told <= kills && told > kills * .6, $"The kills of the tower are told ({kind}: {told} of {kills}, the others by the castle and the men around)"); GD.Print($"{kind}: {kills} of 48 men in 45 s, {wall / 4} of a barracks in 60 s");
        }
        Check(found[TowerKind.Plain].Damage == 0 && found[TowerKind.Catapult].Damage > 0 && found[TowerKind.Ballista].Damage > 0, "The machines break buildings, the arrows do not");
        Check(found[TowerKind.Catapult].Kills > 0 && found[TowerKind.Ballista].Kills > 0, "The machines kill men");

        // Under construction and under repair a tower is silent, whole or only damaged it shoots; the repair begins at the half. Without the late repair (older journals) it shoots on.
        Vector2I Free(Skirmish w) { for (int r = 4; r < 24; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++) { var c = w.PlayerCastle.Cell + new Vector2I(x, y); if (w.ProbeIndex(13, c).Status == ConstructionPlacementStatus.Clear) return c; } throw new InvalidOperationException("no site"); }
        foreach (var kind in new[] { TowerKind.Plain, TowerKind.Catapult, TowerKind.Ballista }) foreach (bool late in new[] { true, false })
        {
            b = Fresh(); b.SetLateRepair(late); var guard = b.BuildIndex(13, Free(b))!; guard.TowerKind = kind; var target = b.SpawnForTest(0, guard.Cell + new Vector2I(4, 0), 1); int full = guard.MaxHealth;
            // The shots by the state of the tower: the loading falls back only at a shot. The man stands where he is.
            (int Built, int Mended, int Ready) Shots(int updates)
            {
                int built = 0, mended = 0, ready = 0;
                for (int k = 0; k < updates; k++)
                {
                    target.Health = target.MaxHealth; target.Target = 0; target.Goal = null; target.Route.Clear(); target.Record[0x2d] = 0; target.Record.AsSpan(0x1c, 4).Clear(); target.Record[0x14] &= 0xb8;
                    bool under = guard.ConstructionRemaining > 0, mends = guard.Repairing; byte load = guard.Record[0x24]; b.Advance(1 / b.Rules.TicksPerSecond); if (guard.Record[0x24] >= load) continue; if (under) built++; else if (mends && guard.Repairing) mended++; else ready++;
                }
                return (built, mended, ready);
            }
            var raised = Shots(600); Check(guard.ConstructionRemaining <= 0 && raised.Built == 0 && raised.Ready > 0, $"{kind}: no shots before the tower stands ({raised})");
            guard.Health = full / 2 + 1; var scratched = Shots(200); if (late) Check(guard.Health == full / 2 + 1 && scratched is { Mended: 0, Ready: > 0 }, $"{kind}: above the half it shoots and is not mended ({scratched}, {guard.Health})");
            guard.Health = full / 2; var mending = Shots(130); Check(guard.Repairing && guard.Health > full / 2 + 1 && (late ? mending.Mended == 0 : mending.Mended > 0), $"{kind}, late {late}: silent while it is mended ({mending}, {guard.Health})");
            if (!late) continue; var saved = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "mending", image: true)); Check(saved.LateRepair && saved.Find(guard.Id) is { Repairing: true } kept && kept.Health == guard.Health, $"{kind}: the save keeps the repair ({saved.LateRepair}, {saved.Find(guard.Id)?.Repairing}, {saved.Find(guard.Id)?.Health} of {guard.Health}, {saved.UpdatesRun} of {b.UpdatesRun})"); saved.Dispose();
            var healed = Shots(400); Check(!guard.Repairing && guard.Health == full && healed is { Mended: 0, Ready: > 0 }, $"{kind}: whole again it shoots ({healed}, {guard.Health})");
        }
        // The tower of an AI is mended from the half too, his other buildings at once.
        b = Fresh(); b.ImprovedAi = true; b.SetLateRepair(true); Run(b, 1); var theirs = b.SpawnForTest(13, Field(b), 1); var hut = b.SpawnForTest(3, theirs.Cell + new Vector2I(6, 0), 1); b.SetAiResources(theirs.Record[3], new(5000, 5000, 5000, 50));
        theirs.Health = theirs.MaxHealth / 2 + 1; hut.Health = hut.MaxHealth - 10; b.Advance(8 / b.Rules.TicksPerSecond); Check(!theirs.Repairing && hut.Repairing, "A scratch does not silence the tower of an AI"); theirs.Health = theirs.MaxHealth / 2; b.Advance(8 / b.Rules.TicksPerSecond); Check(theirs.Repairing, "but the half begins the repair"); b = Fresh(); b.SetLateRepair(true); Run(b, 3); var repeated = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "late")); Check(repeated.LateRepair && repeated.UpdatesRun == b.UpdatesRun, "The journal repeats the late repair"); repeated.Dispose();

        // The stone of a tower breaks up over the enemies around the place, but not over the friends; not in a match with the first numbers.
        (int Near, int Friend) Splinters(int balance)
        {
            int near = 0, friend = 0;
            for (byte seed = 0; seed < 4; seed++)
            {
                b = Fresh(); b.Rules.Balance = balance; tower = b.SpawnForTest(13, Field(b), 0); tower.TowerKind = TowerKind.Catapult; Run(b, 6); b.SeedForTest((byte)(seed * 40), seed); var spot = tower.Cell + new Vector2I(6, 0);
                var foes = Enumerable.Range(0, 6).Select(k => b.SpawnForTest(0, spot + new Vector2I(k % 3, k / 3), 1)).ToArray(); var own = Enumerable.Range(0, 3).Select(k => b.SpawnForTest(0, spot + new Vector2I(k, 2), 0)).ToArray();
                foreach (var a in foes.Concat(own)) { a.Parameters = (byte[])a.Parameters.Clone(); a.Parameters[0x45] = 120; a.Parameters[0x71] = 0; a.Health = 120; }
                int blows = 0, was = foes.Sum(a => a.Health); for (int k = 0; k < 20 * 18; k++) { foreach (var a in foes.Concat(own)) { a.Target = 0; a.Goal = null; a.Route.Clear(); a.Record[0x2d] = 0; a.Record[0x14] &= 0xb8; a.Record.AsSpan(0x1c, 4).Clear(); } int[] each = [.. foes.Select(a => a.Health)], mine = [.. own.Select(a => a.Health)]; b.Advance(1 / b.Rules.TicksPerSecond); if (foes.Zip(each).Count(p => p.Second - p.First.Health >= 5) > 1) blows++; if (blows > 0 || balance == 0) friend += own.Zip(mine).Count(p => p.Second - p.First.Health == 5); }
                near += blows;
            }
            return (near, friend);
        }
        var first = Splinters(0); var now = Splinters(1); GD.Print($"Stones of a tower that hit two or more: {first.Near} with the first numbers, {now.Near} now; friends hit by splinters {now.Friend}"); Check(first.Near == 0 && now is { Near: > 3, Friend: 0 }, "The splinters strike the enemies around");

        // The order: the list of the factory, the price, the work; the save keeps it.
        b = Fresh(); Vector2I Site(int index) { for (int r = 4; r < 24; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++) { var c = b.PlayerCastle.Cell + new Vector2I(x, y); if (b.ProbeIndex(index, c).Status == ConstructionPlacementStatus.Clear) return c; } throw new InvalidOperationException("no site"); }
        void Finish(SkirmishActor a) { for (int k = 0; k < 600 && a.ConstructionRemaining > 0; k++) Run(b, 1); Run(b, 1); }
        var factory = b.BuildIndex(15, Site(15))!; Finish(factory); game.SelectOne(factory.Id); var card = overlay.Panel.Commands.Card(); var towers = card.Where(c => c.Tower != TowerKind.Plain).ToArray();
        Check(towers.Any(c => c.Tower == TowerKind.Scout) && card.Select(c => c.Cell).Distinct().Count() == card.Count, $"The factory offers {string.Join(", ", card.Select(c => c.Key + " " + c.Label))}");
        overlay.Panel.Pointer = overlay.Panel.CellRect(towers[^1].Cell).GetCenter(); game.FocusWorld(factory.Position); await RemakeShot("remake-tower-card"); overlay.Panel.Pointer = null;
        overlay.Panel.Commands.PressKey(towers[^1].Key, false); Check(game is { PlacingFactory: true, PlacingTower: TowerKind.Scout }, "Its key begins the placing");
        long gold = b.Gold, folk = b.FreePeople; var plainSite = Site(13); var usual = b.BuildIndex(13, plainSite)!; Check(gold - b.Gold == 200 && usual.TowerKind == TowerKind.Plain, "The plain tower costs what it did"); gold = b.Gold; folk = b.FreePeople;
        tower = b.BuildTower(TowerKind.Scout, Site(13))!; Check(tower is { TowerKind: TowerKind.Scout } && gold - b.Gold == 85 && folk - b.FreePeople == 4, $"The tower with a scout does not shoot and costs a half: 85 gold and 4 men ({gold - b.Gold}, {folk - b.FreePeople})");
        { var (plainPrice, archer, stone) = (b.TowerPrice(TowerKind.Plain), Skirmish.Price(b.TemplateOf(1)), Skirmish.Price(b.TemplateOf(16))); var price = b.TowerPrice(TowerKind.Catapult);
          Check(price.First == plainPrice.First - Math.Min(plainPrice.First, archer.First) + stone.First / 2 && new[] { TowerKind.Catapult, TowerKind.Ballista, TowerKind.Scout }.All(k => b.TowerPrice(k).Fourth == 4), $"A machine adds half of its price, all take 4 men: {string.Join(", ", Enum.GetValues<TowerKind>().Select(k => $"{k} {b.TowerPrice(k)}"))}; archer {archer}"); }
        Check(!b.Scouted(tower.Cell, b.Rules.PlayerSlot), "He sees nothing until it is ready"); Finish(tower); Check(b.Scouted(tower.Cell, b.Rules.PlayerSlot) && tower.Health == tower.MaxHealth, "The scout looks out");
        var data = SkirmishSave.Capture(b, "towers"); var again = SkirmishMain.RestoreSkirmish(data); var same = again.Find(tower.Id);
        Check(b.Journal.Any(e => e.Op == "BuildTower") && same is { TowerKind: TowerKind.Scout } && again.Gold == b.Gold, $"The save keeps it ({same?.TowerKind}, {again.Gold}, {b.Gold})"); again.Dispose();

        // The forest: the plain tower does not see the man in it, with a scout near by it does; so does the player.
        b = Fresh(); var wood = Vector2I.Zero; var place = Vector2I.Zero; var home = b.PlayerCastle.Cell;
        foreach (var c in from y in Enumerable.Range(4, b.Map.Height - 8) from x in Enumerable.Range(4, b.Map.Width - 8) let c = new Vector2I(x, y) where b.InForestCell(c) orderby (c - home).LengthSquared() select c)
        {
            foreach (var d in new[] { Vector2I.Right, Vector2I.Left, Vector2I.Up, Vector2I.Down })
                if (Enumerable.Range(-1, 3).All(u => Enumerable.Range(-1, 3).All(v => b.CanStand(b.Hero, c + d * 3 + new Vector2I(u, v)) && b.CanStand(b.Hero, c + d * 9 + new Vector2I(u, v))))) { wood = c; place = d; break; }
            if (wood != Vector2I.Zero) break;
        }
        Check(wood != Vector2I.Zero, "There is a wood with a field beside it");
        tower = b.SpawnForTest(13, wood + place * 3, 0); var foe = b.SpawnForTest(18, wood, 1); var plain = b.SearchWorldForTest((byte)b.Rules.PlayerSlot);
        uint Seen() => OriginalTargetRules.FindEnemy(tower.Id, tower.Record, tower.Parameters, true, plain).Target;
        Check(b.HiddenFrom(foe, b.Rules.PlayerSlot) && Seen() != foe.Id, "The wood hides the man"); var scout = b.SpawnForTest(13, wood + place * 9, 0); Check(Seen() != foe.Id, "A plain tower more changes nothing");
        scout.TowerKind = TowerKind.Scout; Check(!b.HiddenFrom(foe, b.Rules.PlayerSlot) && Seen() == foe.Id, $"The scout shows him to the other tower and to the player (hidden {b.HiddenFrom(foe, b.Rules.PlayerSlot)}, target {b.Find(Seen())?.Source.TemplateName} at {b.Find(Seen())?.Cell}, man {foe.Id} at {foe.Cell})"); Check(b.HiddenFrom(b.SpawnForTest(18, wood, 0), b.Rules.EnemySlot), "but not to the enemy");
        int whole = foe.Health; for (int k = 0; k < 20 && foe.Alive && foe.Health == whole; k++) { Teleport(b, foe, (uint)(wood.X * 32 + 16), (uint)(wood.Y * 32 + 16)); Run(b, 1); } Check(foe.Health < whole, "and the tower hits him"); scout.Health = 0; Run(b, 1); Check(!b.Scouted(wood, b.Rules.PlayerSlot), "A fallen scout tower sees nothing");

        // The pictures of all four side by side.
        b = Fresh(); var row = Field(b); for (int k = 0; k < 4; k++) { var t = b.SpawnForTest(13, row + new Vector2I(k * 3, 0), 0); t.TowerKind = (TowerKind)k; t.TowerFacing = 1; }
        Run(b, 8); foreach (var t in b.Actors.Where(a => a.Index02 == 13)) BitConverter.TryWriteBytes(t.Record.AsSpan(1), (ushort)1616); game.FocusWorld(new Vector2(row.X + 5, row.Y) * 32); await RemakeShot("remake-towers");
        director.QueueFree(); game.QueueFree(); await Frames(1); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
}
