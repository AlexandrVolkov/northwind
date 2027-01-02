using System;
using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>The second list of the comforts of the remake (docs/remake.md, «Удобства 38–70»): who works by himself, what is told before it is too late, whom one button chooses.</summary>
public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeComfortChecks()
    {
        bool drawn = DisplayServer.GetName() != "headless";
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false; RemakeSettings.ImproveAlone(false); await Frames(2); var director = RemakeDirector.Install(GetTree()); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); string campaign = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"northwind-{Guid.NewGuid():N}.sav"); game.CampaignSavePath = campaign; int map = MapAssets.Current; AddChild(game);
        await Frames(3); var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); game.SetProcess(false); overlay.SetProcess(false);
        Skirmish b = null!;
        async System.Threading.Tasks.Task Fresh() { game.Restart(); b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; b.Rules.TestMode = false; b.SetResources(new(9000, 9000, 9000, 60)); overlay._Process(.01); await Frames(1); foreach (var beast in b.Actors.Where(a => a is { Team: not 0, Structure: false } && (a.Cell - b.PlayerCastle.Cell).Length() < 40)) beast.Health = 0; }
        void Run(double seconds, Func<bool>? done = null) { for (int k = 0; k < seconds * b.Rules.TicksPerSecond && done?.Invoke() != true; k++) { b.Advance(1.001 / b.Rules.TicksPerSecond); overlay._Process(.055); } }
        async System.Threading.Tasks.Task Shot(string name) { if (!drawn) return; overlay._Process(0); game.QueueRedraw(); foreach (var layer in game.GetChildren().OfType<CanvasItem>()) layer.QueueRedraw(); await RemakeShot(name); }
        try
        {
            string only = System.Environment.GetEnvironmentVariable("COMFORT") ?? "";   // one part of the checks
            foreach (var (name, part) in new (string, Func<System.Threading.Tasks.Task>)[] { ("work", WorkChecks), ("mines", MineChecks), ("moving", MovingChecks), ("back", BackChecks), ("aim", AimChecks), ("keys", KeyChecks), ("squad", SquadChecks), ("unrest", UnrestChecks), ("wounded", WoundedChecks), ("absence", AbsenceChecks), ("settlement", SettlementChecks), ("ground", GroundChecks), ("march", MarchChecks), ("lab", LabChecks), ("quicklab", QuickLabChecks), ("battle", BattleChecks), ("handy", HandyChecks), ("tribute", TributeChecks), ("trade", TradeChecks), ("veterans", VeteranChecks), ("strip", StripChecks), ("advice", AdviceChecks), ("things", ThingChecks), ("shades", ShadeChecks), ("ruins", RuinChecks), ("land", LandChecks), ("marks", MarkChecks), ("trek", TrekChecks), ("horde", HordeChecks), ("dragon", DragonShots) })   // the march last: it ends on another map
                 if (only == "" || only == name) await part();
        }
        finally { foreach (var (id, _, usual) in RemakeSettings.Helps) RemakeSettings.Turn(id, usual); RemakeSettings.Leave(AbsenceOrder.AsOriginal); RemakeSettings.Keep = kept; MapAssets.Current = map; System.IO.File.Delete(campaign); game.QueueFree(); director.QueueFree(); await Frames(2); }

        // The settings of a map the leader leaves wait there for him (docs/remake-state.md).
        async System.Threading.Tasks.Task BackChecks()
        {
            await Fresh(); int start = MapAssets.Current; string file = SkirmishMain.SlotFile("remakeback"); var home = b.PlayerCastle.Cell; var men = Enumerable.Range(0, 3).Select(k => b.SpawnForTest(0, home + new Vector2I(k, 6), 0)).ToList(); var hand = b.SpawnForTest(10, home + new Vector2I(4, 6), 0); Run(.2);
            game.SelectOne(men[0].Id); overlay.Groups.Assign(game, 4); overlay.Rally.Set(b.PlayerCastle, home + new Vector2I(6, 6)); Check(overlay.Chain.Patrol([men[2].Id], men[2].Cell + new Vector2I(6, 5)), "A patrol"); game.FocusWorld(b.PlayerCastle.Position); overlay.UsePlace(1, true); b.Stop([hand.Id]);
            var smithy = b.SpawnForTest(12, home + new Vector2I(12, 8), 0); smithy.Smithy = true; var barracks = b.SpawnForTest(3, home + new Vector2I(-12, 8), 0); b.SetResources(new(9000, 9000, 9000, 60)); Run(.1); 
            bool foot = b.Forge(smithy, UpgradeKind.FootAttack), walls = b.Forge(smithy, UpgradeKind.Walls), learns = b.Learn(barracks, SkillKind.Shields); Check(foot && walls && learns, $"The smith and the teacher have work ({foot} {walls} {learns}, {smithy.Standing} {smithy.ConstructionRemaining} {barracks.Standing} {barracks.ConstructionRemaining})"); var goal = overlay.Rally.Of(b.PlayerCastle.Id); Check(goal != null, "A rally point");
            var gone = b; Check(game.TravelTo(2) && game.Battle != gone, "The leader leaves"); overlay._Process(.01); Check(overlay.Groups.Members(game.Battle, 4).Count == 0 && !overlay.UsePlace(1, false), "Nothing of it on the other map"); game.Battle.FrameBudgetMs = 0;
            int me = game.Battle.Rules.PlayerSlot; game.Battle.SetUpgradeForTest(me, UpgradeKind.FootAttack, 1); game.Battle.TeachForTest(me, SkillKind.Shields);
            try
            {
                Check(game.SaveGame(file, "Место"), "A save there");
                foreach (bool loaded in new[] { false, true })
                {
                    if (loaded) { Check(game.LoadGame(file) && MapAssets.Current == 2, "The save is loaded"); overlay._Process(.01); overlay.ShowSummary(false); }
                    Check(game.TravelTo(start), "He is back"); b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; string way = loaded ? " after a load" : "";
                    Check(overlay.Groups.Members(b, 4).Select(a => a.Id).SequenceEqual([men[0].Id]) && overlay.Rally.Of(b.PlayerCastle.Id) == goal && overlay.Chain.Patrols(men[2].Id), $"The group, the rally point and the patrol are there{way}"); Check(overlay.UsePlace(1, false), $"the place of the camera too{way}"); overlay._Process(.01);
                    var forge = b.Find(smithy.Id)!; var left = forge.Forge!.Where(k => k != 0xff).ToArray(); Check(b.UpgradeLevel(me, UpgradeKind.FootAttack) == 1 && left.SequenceEqual([(byte)UpgradeKind.Walls]) && Skirmish.LessonOf(b.Find(barracks.Id)!) == null && b.HasLearned(me, SkillKind.Shields), $"What he has learned elsewhere is not made twice{way} ({string.Join(" ", left)})");
                    Check(b.Journal.Any(e => e.Op == "Outrun"), $"and its price is back{way}");
                }
            }
            finally { System.IO.File.Delete(file); }
            // The passage is the last thing here: the next part begins anew.
            MapAssets.Current = start;
        }
        // Whom the units strike by themselves (docs/target-choice.md).
        async System.Threading.Tasks.Task AimChecks()
        {
            await Fresh(); int me = b.Rules.PlayerSlot; Run(.1); Check(b.CarefulAim, "The careful aim is on"); var at = b.PlayerCastle.Cell + new Vector2I(4, 6); var own = b.SpawnForTest(0, at, 0); var other = b.SpawnForTest(0, at + new Vector2I(3, 0), 1); Run(.1); byte them = other.Record[3];
            var hostile = b.Diplomacy.Hostile.ToArray(); void War(bool on) { if (on) { b.Diplomacy.Hostile[me] |= 1u << them; b.Diplomacy.Hostile[them] |= 1u << me; } else { b.Diplomacy.Hostile[me] &= ~(1u << them); b.Diplomacy.Hostile[them] &= ~(1u << me); } }
            War(true); Check(overlay.Marches.IsFoe(b, other), "An enemy is a foe of the march"); War(false); other.Target = own.Id; Check(!b.Diplomacy.AtWar(me, them) && !overlay.Marches.IsFoe(b, other), "A neighbour at peace is none, whatever he had in mind before"); other.Target = 0;
            // A volley ends with the war.
            War(true); b.TeachForTest(me, SkillKind.Volley); var bow = b.SpawnForTest(1, at + new Vector2I(0, 3), 0); bow.Record[0x16] = 127; other.Record[0x19] = 120; other.Record[0x1a] = 120; b.Attack([bow.Id], other.Id); Run(10, () => bow.VolleyLeft > 0); int left = bow.VolleyLeft; War(false); b.Stop([bow.Id]); Run(.6); Check(left > 0 && bow.VolleyLeft == 0, $"A volley ends with the war ({left}, {bow.VolleyLeft}, {b.Diplomacy.AtWar(me, them)})"); hostile.CopyTo(b.Diplomacy.Hostile, 0);
            // The journal knows a fence from a bridge.
            b.LineIndex = 5; b.BuildBridge(at, at + new Vector2I(4, 0)); var line = b.Journal[^1]; b.LineIndex = 7; b.Replay([line]); Check(line.Op == "BuildBridge" && b.LineIndex == 5, "A fence is repeated as a fence"); b.LineIndex = 7;
        }
        // A window keeps the keys and the clicks from the map (docs/remake-keys.md).
        async System.Threading.Tasks.Task KeyChecks()
        {
            await Fresh(); var men = new[] { b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(3, 6), 0), b.SpawnForTest(10, b.PlayerCastle.Cell + new Vector2I(4, 6), 0) }; Run(.1); void Press(Key key, bool ctrl = false) => overlay._UnhandledInput(new InputEventKey { PhysicalKeycode = key, Keycode = key, Pressed = true, CtrlPressed = ctrl });
            game.SelectOne(men[0].Id); overlay.ToggleJournal(); Press(Key.F6); Press(KeySettings.Of("M")); Press(Key.Key1, true); Check(overlay.JournalPage != null && !overlay.Alarm.On && game.PendingOrder == 0 && overlay.Groups.Members(b, 1).Count == 0, "Behind the journal no key gives an order"); Press(KeySettings.Of("journal")); Check(overlay.JournalPage == null, "its own key closes it"); Press(KeySettings.Of("M")); Check(game.PendingOrder == 2, "and the keys are back"); game.CancelOrder();
            bool fog = game.ShowFog; Press(Key.F4, true); Check(game.ShowFog == fog, "Ctrl+F4 opens nothing"); string? why = KeySettings.Bind("graphics", Key.Y) ?? KeySettings.Bind("graphics", Key.F12); Check(why == null && KeySettings.Of("graphics") == Key.F12 && KeySettings.ByNames, $"F12 can be given back ({why})");
            foreach (bool grid in new[] { false, true })
            {
                KeySettings.Use(grid); ControlGroups.SelectUnits(game, [.. men.Select(a => a.Id)]); var card = overlay.Panel.Commands.Card(); var letters = card.Where(c => c.Key != "").Select(c => c.Key).ToList();
                Check(letters.Distinct().Count() == letters.Count && card.Select(c => c.Cell).Distinct().Count() == card.Count, $"Soldiers and workers together: every order has its letter and its place ({string.Join(" ", card.Select(c => $"{c.Cell}{c.Key}"))})");
            }
            KeySettings.Use(false); await Frames(1);
        }
        // 38, 39: the workers and the mine.
        async System.Threading.Tasks.Task WorkChecks()
        {
            await Fresh(); var home = b.PlayerCastle.Cell; SkirmishActor? Build(Func<Vector2I, ConstructionPlacement> probe, Func<Vector2I, SkirmishActor?> build, Func<Vector2I, int>? worth = null) => (from y in Enumerable.Range(-20, 41) from x in Enumerable.Range(-20, 41) let c = home + new Vector2I(x, y) where probe(c).Status == ConstructionPlacementStatus.Clear orderby -(worth?.Invoke(c) ?? 0), (c - home).LengthSquared() select c).Select(build).FirstOrDefault(m => m != null);
            var mine = Build(c => b.ProbeMine(c), c => b.BuildMine(c), c => b.MineDepositAt(c).Count > 0 ? 1 : 0)!; Run(240, () => mine.ConstructionRemaining <= 0); Check(mine.ConstructionRemaining <= 0 && Foreman.Stock(mine) > 0, $"The mine stands ({Foreman.Stock(mine)})");
            var men = Enumerable.Range(0, 3).Select(k => b.SpawnForTest(10, home + new Vector2I(3 + k, 6), 0)).ToArray(); Run(6); Check(men.All(Foreman.Idle), "New workers wait"); b.Stop([men[2].Id]);
            Run(12); Check(men.All(Foreman.Idle), $"New men wait for their first order (the user, 28.12: {string.Join(", ", men.Select(a => a.JobText))})");
            b.WorkMine([men[0].Id, men[1].Id], mine.Id); Run(2); b.Move([men[0].Id, men[1].Id], home + new Vector2I(4, 8)); Run(30, () => men.Take(2).All(a => !Foreman.Idle(a)) && Foreman.Hands(b, mine) == 2);
            Check(men.Take(2).All(a => !Foreman.Idle(a)) && Foreman.Hands(b, mine) == 2, $"Who has served the mine goes back after ten seconds ({string.Join(", ", men.Select(a => a.JobText))}, {Foreman.Hands(b, mine)})"); Check(Foreman.Idle(men[2]), "Who was told to stand stands");
            game.SelectOne(mine.Id); await Shot("remake-mine"); RemakeSettings.Turn("work", false); var fourth = b.SpawnForTest(10, home + new Vector2I(2, 7), 0); Run(20); Check(Foreman.Idle(fourth), "Switched off, nobody is sent"); RemakeSettings.Turn("work", true);
            int told = overlay.Journal.Entries.Count(e => e.Text.StartsWith("Руда кончается")); BitConverter.TryWriteBytes(mine.Record.AsSpan(0x24), 1050u); Run(120, () => Foreman.Stock(mine) <= 1000); Run(1); Check(overlay.Journal.Entries.Count(e => e.Text.StartsWith("Руда кончается")) == told + 1, "The end of the ore is told ahead");
            // The mine is gone: the forest, once there is a sawmill.
            var mill = Build(c => b.ProbeMill(c), c => b.BuildMill(c))!; Run(240, () => mill.ConstructionRemaining <= 0); BitConverter.TryWriteBytes(mine.Record.AsSpan(0x24), 0u); Run(60, () => men[0].LastJob is { Kind: WorkerJobKind.Timber }); Check(men[0].LastJob is { Kind: WorkerJobKind.Timber }, $"Without ore he goes to the forest ({men[0].JobText}, {men[0].LastJob})");
        }
        // 44, 45: the wounded and the experienced.
        async System.Threading.Tasks.Task SquadChecks()
        {
            await Fresh(); var home = b.PlayerCastle.Cell; var men = Enumerable.Range(0, 8).Select(k => b.SpawnForTest(k % 2, home + new Vector2I(4 + k % 4, 10 + k / 4), 0)).ToArray(); foreach (var (a, k) in men.Select((a, k) => (a, k))) { a.Record[0x16] = (byte)(k * 16); if (k is 1 or 5) a.Health = 3; }
            var all = men.Select(a => a.Id).ToList(); var card = overlay.Panel.Commands; ControlGroups.SelectUnits(game, all); Check(card.Card().Select(c => c.Cell).Distinct().Count() == card.Card().Count, "Every order has a cell of its own"); await Shot("remake-squad");
            Check(card.PressKey("E", false) && game.Selection.SetEquals(men.Where((_, k) => k >= 2).Select(a => a.Id)), $"E chooses the experienced ({game.Selection.Count})"); ControlGroups.SelectUnits(game, all); Check(card.PressKey("W", false) && game.Selection.SetEquals([men[1].Id, men[5].Id]), "W chooses the wounded");
            ControlGroups.SelectUnits(game, all); Check(card.PressKey("R", false) && men.Count(a => a.Goal != null) == 2, $"R sends the wounded alone ({men.Count(a => a.Goal != null)})"); Run(25); Check(new[] { men[1], men[5] }.All(a => a.Alive && (a.Cell - home).Length() < 7), $"They come to the castle ({men[1].Cell}, {men[5].Cell}, {home})");
            foreach (var a in men) a.Health = a.MaxHealth; Check(card.Card().Single(c => c.Act == UnitAct.Heal) is { Enabled: false }, "Without wounded the button rests");
        }
        // 47: the dying run home and live.
        async System.Threading.Tasks.Task WoundedChecks()
        {
            await Fresh(); var home = b.PlayerCastle.Cell; SkirmishActor[] Dying() => [.. Enumerable.Range(0, 6).Select(k => b.SpawnForTest(k % 2, home + new Vector2I(-8 + k % 3 * 2, 12 + k / 3), 0)).Select(a => { a.Health = 1 + a.Index02 % 2; return a; })];
            var men = Dying(); Run(60); Check(men.All(a => a.Alive && (a.Cell - home).Length() < 9 && a.Health > 2), $"The dying come home and mend ({string.Join(", ", men.Select(a => $"{a.Cell} {a.Health}"))}, {home})");
            b.Rules.WoundedHome = false; men = Dying(); Run(60); Check(men.Count(a => !a.Alive) >= 5, $"Without the rule they fall as in the original ({men.Count(a => !a.Alive)})"); b.Rules.WoundedHome = true;
        }
        // 51: what the settlement does while its leader is away.
        async System.Threading.Tasks.Task AbsenceChecks()
        {
            async System.Threading.Tasks.Task<(uint Spent, int Built)> Away(AbsenceOrder order)
            {
                await Fresh(); RemakeSettings.Leave(order); Run(1); Check(b.Absence == order && b.Journal.Any(e => e.Op == "Absence") == (order != AbsenceOrder.AsOriginal), $"The order {order} is in the journal");
                b.PlayerCastle.Health -= 60; for (int k = 0; k < 4; k++) b.SpawnForTest(10, b.PlayerCastle.Cell + new Vector2I(3 + k, 6), 0); var before = b.Resources; int stood = b.Actors.Count(a => a is { Team: 0, Structure: true });
                b.BeginAbsence((byte)b.Rules.PlayerSlot, 1); Check(b.PlayerLed, "The settlement is led by itself"); for (int k = 0; k < 1024; k++) b.Advance(1.001 / b.Rules.TicksPerSecond); b.EndAbsence(); var after = b.Resources;
                return ((before.First - Math.Min(before.First, after.First)) + (before.Second - Math.Min(before.Second, after.Second)) + (before.Third - Math.Min(before.Third, after.Third)), b.Actors.Count(a => a is { Team: 0, Structure: true }) - stood);
            }
            var usual = await Away(AbsenceOrder.AsOriginal); var defend = await Away(AbsenceOrder.DefendOnly); var nothing = await Away(AbsenceOrder.SpendNothing); GD.Print($"absence: {usual}, {defend}, {nothing}");
            Check(usual.Spent > 0 && nothing is { Spent: 0, Built: 0 }, $"Told to spend nothing the settlement keeps its stores ({usual}, {defend}, {nothing})"); RemakeSettings.Leave(AbsenceOrder.AsOriginal);
        }
        // 50: the squad over the edge, the leader last.
        async System.Threading.Tasks.Task TrekChecks()
        {
            await Fresh(); var home = b.PlayerCastle.Cell; int from = MapAssets.Current; Check(b.CampaignPlace != null && b.CampaignFile != null, "The map lies in the campaign");
            var many = Enumerable.Range(0, 100).Select(k => b.SpawnForTest(0, home + new Vector2I(-12 + k % 20, 12 + k / 20), 0)).ToList(); int fits = b.RoomFor(many, 0, 0), sent = 0; var dos = new FileSaveDos(b.CampaignFile!); foreach (var a in many) if (b.SendAheadForTest(a, 0, 0, 100, 100, dos)) sent++; else break; dos.Close(); Check(fits == sent && fits is > 50 and < 100 && b.RoomFor(b.Actors.Where(a => a is { Team: 0, Structure: false }), 0, 0) == 0, $"The window knows how many fit ({fits}, {sent})");
            await Fresh(); foreach (var foe in b.Actors.Where(a => a is { Team: not 0, Structure: false, Scenery: false })) foe.Health = 0;
            var men = Enumerable.Range(0, 6).Select(k => b.SpawnForTest(k % 2, b.Hero.Cell + new Vector2I(1 + k % 3, 1 + k / 3), 0)).ToArray(); ControlGroups.SelectUnits(game, [b.Hero.Id, .. men.Select(a => a.Id)]); var card = overlay.Panel.Commands; Check(card.PressKey("U", false) && overlay.TrekOpen, "U opens the window"); var trek = overlay.Trek;
            Check(trek.Men.Count == 6 && trek.Fits == 6 && trek.Side is { Edge.Count: > 0 }, $"Six go ({string.Join(", ", trek.Ways.Select(w => $"{w.Direction}: {w.Map}, {w.Edge.Count}"))})"); await Shot("remake-trek"); overlay.Panel.Press(overlay.Panel.SideRect(3).GetCenter(), MouseButton.Left); Check(trek.Chosen == 4, "South: the towers of the enemy stand on the way to the east"); overlay.Panel.Press(overlay.Panel.GoRect.GetCenter(), MouseButton.Left); Check(!overlay.TrekOpen && trek.Running, "«Выступить»");
            int to = trek.Side!.Map; bool ahead = false; int kept = -1; var first = b;
            for (int k = 0; k < 400 * b.Rules.TicksPerSecond && game.Battle == first; k++)
            { b.Advance(1.001 / b.Rules.TicksPerSecond); ahead |= men.All(a => a.Removed) && b.Hero is { Alive: true, Removed: false }; overlay._Process(.055); if (k == 100) { var state = trek.Keep(); trek.Restore(state); kept = trek.Left; } if (!game.CheckBorderCrossing() && !first.Hero.Alive) break; }
            Check(kept == 6 && ahead && MapAssets.Current == to && to != from, $"The men first, then the leader ({kept}, {ahead}, {from} to {MapAssets.Current}, {string.Join(", ", men.Select(a => $"{a.Cell} {a.Removed}"))}, {first.Hero.Cell})");
            Check(game.Battle.Actors.Count(a => a is { Team: 0, Alive: true, Structure: false, Hero: false, Worker: false }) >= 6, $"All six are with him ({game.Battle.Actors.Count(a => a is { Team: 0, Alive: true, Structure: false, Hero: false, Worker: false })})");
            // 52: what he has left behind.
            overlay._Process(.01); var left = first.CampaignPlace; var note = overlay.Left.Of((left!.Value.X, left.Value.Y)); Check(note is { Buildings: > 0 } && note == LeftNotes.Count((left.Value.X, left.Value.Y), first) && note.Metal is > 3000 and < 4600, $"The map of the campaign tells of the place he has left ({note})");
            var again = overlay.Left.Keep(); overlay.Left.Restore([]); overlay.Left.Restore(again); Check(overlay.Left.Of((left.Value.X, left.Value.Y)) == note, "and a save keeps it"); game.ToggleCampaignMap(); await Shot("remake-left"); game.ToggleCampaignMap();
        }
        // The bushes, the marked places (62) and the growing border.
        async System.Threading.Tasks.Task GroundChecks()
        {
            await Fresh(); foreach (var foe in b.Actors.Where(a => a is { Team: not 0, Structure: false } && (!a.Scenery || Skirmish.IsMageUnit(a)))) foe.Health = 0;
            var home = b.PlayerCastle.Cell; for (int k = 0; k < 3; k++) b.QueueWorker(); SkirmishActor[] Men() => [.. b.Actors.Where(a => a is { Team: 0, Worker: true, Alive: true })]; Run(200, () => Men().Length >= 3); Run(3); var men = Men(); Check(men.Length >= 3, $"The workers are there ({men.Length})"); var cells = Enumerable.Range(0, b.Map.Width * b.Map.Height).Select(k => new Vector2I(k % b.Map.Width, k / b.Map.Width)).ToList();
            var bush = cells.Where(b.Bush).OrderBy(c => c.DistanceSquaredTo(home)).First(); Check(!b.Harvestable(bush) && b.Fellable(bush) && !b.BuildCellFree(b.TemplateOf(9), bush), $"A bush stands in the way at {bush}, the castle at {home}"); b.Rules.ClearBushes = false; Check(!b.Fellable(bush), "In the port it is not for the axe"); b.Rules.ClearBushes = true;
            game.SelectOne(men[0].Id); game.FocusWorld((Vector2)bush * 32); await Shot("remake-bush"); game.IssueOrder((Vector2)bush * 32 + Vector2.One * 16); int before = cells.Count(b.Bush); Run(90, () => !b.Bush(bush)); Check(!b.Bush(bush) && b.BuildCellFree(b.TemplateOf(9), bush) && b.CanFell(men[0]), $"The worker cuts it and carries nothing ({men[0].Cell} {men[0].JobText})"); await Shot("remake-bush-gone");
            RemakeSettings.Turn("work", false); Run(120, () => cells.Count(b.Bush) <= before - 3); Check(men[0].Alive && men[0].Clearing && cells.Count(b.Bush) <= before - 3, $"He goes on with the bushes near by ({before} to {cells.Count(b.Bush)}, {men[0].JobText})"); b.Stop([men[0].Id]); Run(2); Check(Foreman.Idle(men[0]), "until he is told to stop");
            // A building on the bushes.
            var farm = b.TemplateOf(9); var site = cells.Where(c => b.WantsClearing(farm, c, out var on) && on.Count > 0 && game.Explored(c)).OrderBy(c => c.DistanceSquaredTo(home)).Cast<Vector2I?>().FirstOrDefault(); if (site == null) { game.ShowFog = false; site = cells.Where(c => b.WantsClearing(farm, c, out _)).OrderBy(c => c.DistanceSquaredTo(home)).First(); } var middle = (Vector2)site.Value * 32 + Vector2.One * 16;
            game.SelectOne(b.PlayerCastle.Id); game.BeginFarmPlacement(); Check(game.PlacingBuilding && !game.PlacementClear(site.Value) && overlay.OrderAt(middle, MouseButton.Left) && overlay.Plans.Places.Count == 1 && game.PlacingBuilding, $"The farm is marked on the bushes and the next one is in hand ({site}, {overlay.Notice})"); game.EndPlacement(); Run(2); game.FocusWorld(middle); await Shot("remake-plan");
            var state = overlay.Plans.Keep(); overlay.Plans.Restore([]); overlay.Plans.Restore(state); SkirmishActor? Farm() => b.Actors.FirstOrDefault(a => a is { Team: 0, Alive: true, Index02: 9 }); Run(200, () => Farm() != null); Check(Farm() is { } made && made.Cell.DistanceTo(site.Value) < 2 && overlay.Plans.Places.Count == 0, $"The workers clear the place and the farm is begun ({string.Join(", ", Men().Select(a => $"{a.Cell} {a.JobText}"))}, {string.Join(", ", overlay.Plans.Places.Select(overlay.Plans.Waits))}; {site}, bushes {string.Join(", ", overlay.Plans.Places.SelectMany(overlay.Plans.Bushes))}, trees {string.Join(", ", Men().Select(Skirmish.TreeOf))}, {string.Join(" ", b.Journal.TakeLast(12).Select(e => $"{e.Op} {string.Join(",", e.Ints)}"))})");
            // A building ahead of its price.
            Run(200, () => Farm() is { ConstructionRemaining: <= 0 }); b.SetResources(new(0, 10, 0, 60)); var next = cells.Where(c => b.ProbeFarm(c).Status == ConstructionPlacementStatus.Clear && game.Explored(c) && c.DistanceTo(home) > 6).OrderBy(c => c.DistanceSquaredTo(home)).First(); game.SelectOne(b.PlayerCastle.Id); game.BeginFarmPlacement(); if (!game.PlacingBuilding) { b.SetResources(new(9000, 9000, 9000, 60)); game.BeginFarmPlacement(); b.SetResources(new(0, 10, 0, 60)); }
            Check(overlay.OrderAt((Vector2)next * 32 + Vector2.One * 16, MouseButton.Left) && overlay.Plans.Places.Count == 1, $"A farm is marked with empty stores ({overlay.Notice})"); Run(3); Check(overlay.Plans.Places.Count == 1 && overlay.Plans.Waits(overlay.Plans.Places[0]).Contains("20"), $"It waits ({overlay.Plans.Waits(overlay.Plans.Places[0])})"); b.SetResources(new(500, 500, 500, 60)); Run(3); Check(overlay.Plans.Places.Count == 0 && b.Actors.Count(a => a is { Team: 0, Alive: true, Index02: 9 }) == 2, "and is begun when there is enough");
            // The border.
            float radius = b.Rules.Economy.BuildRadius; float Off(Vector2I c) => ((Vector2)c * 32 + Vector2.One * 16).DistanceTo(b.PlayerCastle.Position); b.SetResources(new(9000, 9000, 9000, 60)); var far = cells.Where(c => b.ProbeBarracks(c).Status == ConstructionPlacementStatus.Clear && Off(c) <= radius).OrderByDescending(Off).First(); var beyond = cells.Where(c => Off(c) > radius + 300 && ((Vector2)(c - far) * 32).Length() < radius - 40).ToList();
            Check(beyond.TrueForAll(c => b.ProbeFarm(c).Status != ConstructionPlacementStatus.Clear), "Beyond the border nothing can be built"); var post = b.BuildBarracks(far)!; Run(2); Check(beyond.TrueForAll(c => b.ProbeFarm(c).Status != ConstructionPlacementStatus.Clear), "An unfinished building does not carry the border"); Run(300, () => post.ConstructionRemaining <= 0); b.SetResources(new(9000, 9000, 9000, 60));
            var outside = beyond.Where(c => b.ProbeFarm(c).Status == ConstructionPlacementStatus.Clear).Cast<Vector2I?>().FirstOrDefault(); Check(outside != null && b.BuildFarm(outside.Value) != null, $"A finished one does ({far}, then {outside})"); game.FocusWorld(post.Position); game.SelectOne(b.PlayerCastle.Id); game.BeginFarmPlacement(); await Shot("remake-border"); game.EndPlacement();
            var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "ground", 1, image: true)); Check(again.Map.Cells.SequenceEqual(b.Map.Cells) && again.Rules.GrowingReach && again.Rules.ClearBushes, "A save keeps the cleared ground"); again.Dispose(); game.ShowFog = true; RemakeSettings.Turn("work", true);
        }
        // 48, 49: the squad in step, the numbers of a fighter.
        async System.Threading.Tasks.Task MarchChecks()
        {
            async System.Threading.Tasks.Task<float> Spread(bool together)
            {
                await Fresh(); foreach (var foe in b.Actors.Where(a => a is { Team: not 0, Structure: false } && (!a.Scenery || Skirmish.IsMageUnit(a)))) foe.Health = 0;
                var men = new[] { 18, 1, 21, 21, 1, 18 }.Select((kind, k) => b.SpawnForTest(kind, b.PlayerCastle.Cell + new Vector2I(-8 + k * 2, 10), 0)).ToArray(); ControlGroups.SelectUnits(game, [.. men.Select(a => a.Id)]); var card = overlay.Panel.Commands;
                Check(card.Card().Select(c => c.Cell).Distinct().Count() == card.Card().Count, "Every order has a cell of its own"); if (together) { Check(card.PressKey("L", false) && men.All(a => a.Together != 0) && card.Card().Single(c => c.Act == UnitAct.Together).Armed, "L keeps the squad together"); await Shot("remake-together"); }
                b.Move(men.Select(a => a.Id), b.PlayerCastle.Cell + new Vector2I(0, 34)); Run(7); float spread = men.Max(a => a.Position.Y) - men.Min(a => a.Position.Y);
                if (together) { Check(card.PressKey("L", false) && men.All(a => a.Together == 0), "and lets them go again"); Check(b.Journal.Count(e => e.Op == "Together") == 2, "Both orders stand in the journal"); }
                return spread;
            }
            float apart = await Spread(false), close = await Spread(true); Check(close < apart / 2, $"The horsemen wait for the knights ({apart} px, together {close} px)");
            await Fresh(); var first = b.Actors.Where(a => a is { Team: 0, Alive: true, Structure: false, Worker: false }).Select(a => a.Id).ToList(); if (first.Count > 1)
            { b.WalkTogether(first, true); b.Advance(.2); var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "together")); Check(first.All(id => again.Find(id)!.Together == first.Min()), "A save repeats the order"); again.Dispose(); }
            var at = b.PlayerCastle.Cell + new Vector2I(0, 12); var knight = b.SpawnForTest(18, at, 0); var militia = b.SpawnForTest(0, at + new Vector2I(2, 0), 0); var archer = b.SpawnForTest(1, at + new Vector2I(4, 0), 0); var enemy = b.SpawnForTest(18, at + new Vector2I(3, 3), 1);
            Check((Fighter.Blow(knight), Fighter.Armour(knight), Fighter.Range(archer), Fighter.Blow(archer)) == (5, 2, 7, 4), $"The numbers of the original ({Fighter.Line(knight)}; {Fighter.Line(archer)})");
            var arson = b.SpawnForTest(17, at + new Vector2I(9, 0), 0); var tower = b.SpawnForTest(13, at + new Vector2I(12, 4), 0); int plain = Fighter.Blow(tower); tower.TowerKind = TowerKind.Catapult; int stone = Fighter.Blow(tower); tower.TowerKind = TowerKind.Scout; Check((Fighter.Blow(arson), plain, stone, Fighter.Blow(tower)) == (4, 4, 10, 0) && Fighter.Line(tower).StartsWith("Не стреляет, видит на "), $"The fire, the towers ({Fighter.Line(arson)}; {plain}, {stone}; {Fighter.Line(tower)})"); arson.Record[0x19] = tower.Record[0x19] = 0; Run(1);
            Check(Skirmish.Gender("Башня с катапультой", ("готов", "готова", "готовы")) == "готова" && Skirmish.Gender("Ворота", ("готов", "готова", "готовы")) == "готовы" && Skirmish.Gender("Замок", ("готов", "готова", "готовы")) == "готов", "The words agree");
            Check(Fighter.Blows([militia], enemy) == 4 && Fighter.Blows([archer], enemy) == 5 && Fighter.Blows([militia], militia) == 2 && Fighter.Blows([archer], b.PlayerCastle) == null && Fighter.Blows([militia, archer], enemy) == 2, "The militia needs four blows for a knight, two for one of their own, an arrow does not bite a castle");
            enemy.Record[0x20] = 0xff; game.SelectOne(militia.Id); overlay.Panel.TipAt = enemy.Position - new Vector2(0, 8); var tip = overlay.Panel.TipLines(); Check(tip.Count == 5 && tip[4].Text == "Начать войну: два щелчка" && tip[3].Text.EndsWith("упадёт за 4 удара"), $"The tip at the pointer ({string.Join(" | ", tip.Select(t => t.Text))})");
            game.FocusWorld(enemy.Position); await Shot("remake-tip"); ControlGroups.SelectUnits(game, [militia.Id, archer.Id]); Check(overlay.Panel.TipLines()[3].Text == "Отряд из 2: упадёт за 2 общих удара", overlay.Panel.TipLines()[3].Text);
            RemakeSettings.Turn("tips", false); Check(overlay.Panel.TipLines().Count == 0, "Switched off"); RemakeSettings.Turn("tips", true); overlay.Panel.TipAt = null;
        }
        // 55-58: the retreat, the lines, the careful leader, the shared targets.
        async System.Threading.Tasks.Task BattleChecks()
        {
            var card = overlay.Panel.Commands; void Letter(Key key) => overlay._UnhandledInput(new InputEventKey { PhysicalKeycode = key, Keycode = key, Pressed = true });
            // A free field of this size, not nearer to the castle than ten cells: whoever is made on a taken cell falls at once.
            Vector2I Field(int w, int h) => (from y in Enumerable.Range(-25, 51) from x in Enumerable.Range(-25, 51) let c = b.PlayerCastle.Cell + new Vector2I(x, y) where Math.Max(Math.Abs(x), Math.Abs(y)) >= 10 && Enumerable.Range(0, w * h).All(k => b.Inside(c + new Vector2I(k % w, k / w)) && b.CanStand(b.Hero, c + new Vector2I(k % w, k / w))) orderby x * x + y * y select c).First();
            async System.Threading.Tasks.Task<(int Home, int Alive)> Leave(bool retreat)
            {
                await Fresh(); foreach (var foe in b.Actors.Where(a => a is { Team: not 0, Structure: false, Scenery: false })) foe.Health = 0; Run(2); var at = Field(6, 2);
                var men = Enumerable.Range(0, 6).Select(k => b.SpawnForTest(0, at + new Vector2I(k, 0), 0)).ToArray(); var foes = Enumerable.Range(0, 6).Select(k => b.SpawnForTest(0, at + new Vector2I(k, 1), 1)).ToArray(); foreach (var a in men.Concat(foes)) a.Record[0x19] = 100; foreach (var a in foes) a.Detached = true;
                void Chase() { for (int k = 0; k < 6; k++) if (men[k].Alive && foes[k].Alive) foes[k].Target = men[k].Id; }
                b.Attack(men.Select(a => a.Id), foes[2].Id); for (int k = 0; k < 8; k++) { Chase(); Run(.4); } foreach (var a in men) a.Record[0x19] = 100; var goal = b.PlayerCastle.Cell + new Vector2I(0, 5); ControlGroups.SelectUnits(game, men.Select(a => a.Id).ToList());
                if (retreat) { Check(card.PressKey("T", false) && card.Aim == UnitAct.Retreat && card.Card().Single(c => c.Act == UnitAct.Retreat).Armed, "T takes the retreat"); Check(overlay.OrderAt((Vector2)goal * 32 + Vector2.One * 16, MouseButton.Left) && men.All(a => a.Withdraws != null) && card.Aim == UnitAct.None, $"The click sends them ({overlay.Notice}; {string.Join(", ", men.Select(a => $"{a.Cell} {a.Health} {a.Goal} {a.Withdraws} {a.Alive} {a.Removed} {a.Dying} {a.Team} {a.Record[3]}"))})"); await Shot("remake-retreat"); }
                else b.Move(men.Select(a => a.Id), goal);
                for (int k = 0; k < 60; k++) { Chase(); foreach (var a in men.Where(a => a.Alive)) a.Record[0x19] = 100; Run(.4); } return (men.Count(a => a.Alive && (a.Cell - goal).Length() < 5), men.Count(a => a.Alive));
            }
            var walk = await Leave(false); var back = await Leave(true); Check(back.Home >= 5 && back.Home > walk.Home, $"The retreat gets home, «Идти» does not (walk {walk}, retreat {back})");
            Check(b.Actors.All(a => a.Team != 0 || a.Withdraws == null || (a.Goal != null)), "Whoever has come may fight again");
            await Fresh(); var first = b.Actors.Where(a => a is { Team: 0, Alive: true, Structure: false, Worker: false }).Select(a => a.Id).ToList(); Check(b.Retreat(first, b.PlayerCastle.Cell + new Vector2I(0, 16)), "A retreat to be saved"); b.Advance(.2);
            var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "retreat")); Check(first.Any(id => b.Find(id)!.Withdraws != null) && first.All(id => again.Find(id)!.Withdraws == b.Find(id)!.Withdraws && again.Find(id)!.Cell == b.Find(id)!.Cell), "A save repeats it"); again.Dispose();
            // 56
            await Fresh(); foreach (var foe in b.Actors.Where(a => a is { Team: not 0, Structure: false, Scenery: false })) foe.Health = 0; Run(2); var home = Field(9, 12); var squad = Enumerable.Range(0, 12).Select(k => b.SpawnForTest(k % 2, home + new Vector2I(2 + k % 4, k / 4), 0)).ToArray(); Run(1);
            ControlGroups.SelectUnits(game, squad.Select(a => a.Id).ToList()); var front = home + new Vector2I(4, 9); var plan = Formation.Plan(b, squad.Select(a => a.Id), front); Check(plan.Count == 12 && plan.Select(p => p.Cell).Distinct().Count() == 12, "Everybody has a cell of his own");
            double Mean(int kind) => plan.Where(p => p.Unit.Source.TemplateIndex == kind).Average(p => p.Cell.Y); Check(Mean(0) > Mean(1) + .9, $"The militia stands before the archers ({Mean(0)}, {Mean(1)})");
            Check(card.PressKey("F", false) && card.Aim == UnitAct.Form, "F takes the lines"); overlay.FrontAt = (Vector2)front * 32 + Vector2.One * 16; game.FocusWorld((Vector2)(home + new Vector2I(4, 5)) * 32); await Shot("remake-form"); overlay.FrontAt = null;
            Check(overlay.OrderAt((Vector2)front * 32 + Vector2.One * 16, MouseButton.Left), "The click orders them"); Run(25); Check(plan.Count(p => (p.Unit.Cell - p.Cell).Length() < 1.5) >= 11, $"They stand in lines ({string.Join(", ", plan.Select(p => $"{p.Unit.Cell} {p.Cell}"))})"); await Shot("remake-lines");
            // 57
            await Fresh(); foreach (var foe in b.Actors.Where(a => a is { Team: not 0, Structure: false, Scenery: false })) foe.Health = 0; Run(2); b.Move([b.Hero.Id], b.PlayerCastle.Cell + new Vector2I(0, 14)); Run(20); var hero = b.Hero; var hunter = b.SpawnForTest(0, hero.Cell + new Vector2I(2, 0), 1); hero.Health = hero.MaxHealth / 3 - 1; hunter.Detached = true; hunter.Target = hero.Id; Run(1); Check(hero.Withdraws == null, "Switched off he stays");
            hero.Health = hero.MaxHealth / 3 - 1; hunter.Target = hero.Id; overlay.Panel.Press(overlay.Panel.CarefulRect.GetCenter(), MouseButton.Left); Check(RemakeSettings.On("careful"), "The switch at the portrait"); Run(1); Check(hero.Withdraws != null && overlay.Notice.StartsWith("Герой ранен"), $"He withdraws ({overlay.Notice}, {hero.Health} of {hero.MaxHealth}, {hero.Cell}; {hunter.Cell} {hunter.Alive} {hunter.Rules.Damage} {hunter.Standing} {b.Diplomacy.AtWar(b.Rules.PlayerSlot, hunter.Record[3])} {b.HiddenFrom(hunter, b.Rules.PlayerSlot)} {b.PlayerCastle.Alive} {hero.Hero} {b.Hero == hero} {hero.Goal})"); await Shot("remake-careful");
            b.Move([hero.Id], hero.Cell + new Vector2I(3, 0)); Run(1); Check(hero.Withdraws == null, "The order of the player is not disputed"); RemakeSettings.Turn("careful", false);
            // 58
            await Fresh(); foreach (var foe in b.Actors.Where(a => a is { Team: not 0, Structure: false, Scenery: false })) foe.Health = 0; Run(2); var line = Field(6, 9); var archers = Enumerable.Range(0, 9).Select(k => b.SpawnForTest(1, line + new Vector2I(k % 5, k / 5), 0)).ToArray(); var targets = Enumerable.Range(0, 3).Select(k => b.SpawnForTest(0, line + new Vector2I(2 * k, 6), 1)).ToArray(); foreach (var t in targets) t.Record[0x20] = 0xff;
            foreach (var t in targets) { t.Detached = true; t.Target = archers[0].Id; } for (int k = 0; k < 2; k++) b.Attack([archers[0].Id], targets[0].Id); Check(b.AtWar(archers[0], targets[0]), "The second order is the war"); overlay.Marches.Order(archers.Select(a => a.Id), line + new Vector2I(2, 8)); overlay.TickOrders(); overlay.TickOrders(); var shared = archers.GroupBy(a => a.Target).Select(g => (g.Key, Count: g.Count())).ToList(); Check(shared.Count == 3 && shared.All(g => g.Count >= 2), $"Nine archers take three targets ({string.Join(", ", shared)}; {Fighter.Life(targets[0])} by {Fighter.Wound(archers[0], targets[0])})");
        }
        // 59, 61, 65, 70: the right button, the slow fight, the gates, the keys.
        async System.Threading.Tasks.Task HandyChecks()
        {
            void Letter(Key key) => overlay._UnhandledInput(new InputEventKey { PhysicalKeycode = key, Keycode = key, Pressed = true });
            await Fresh(); var home = b.PlayerCastle.Cell; game.ShowFog = false; Run(1); var men = Enumerable.Range(0, 2).Select(k => b.SpawnForTest(0, home + new Vector2I(3 + k, 6), 0)).ToArray(); Run(1); ControlGroups.SelectUnits(game, [.. men.Select(a => a.Id)]);
            var works = b.SpawnForTest(6, (from y in Enumerable.Range(-12, 25) from x in Enumerable.Range(-12, 25) let c = home + new Vector2I(x, y) where b.ProbeMill(c).Status == ConstructionPlacementStatus.Clear orderby c.DistanceSquaredTo(men[0].Cell) select c).First(), 1); Run(1); works.Record[0x20] = 0xff; Check(works.Alive && (b.PlayerObjectClass(works) & 0x13) == 0x12 && overlay.RightClick(works) == ("Народ мирный: захватить нельзя", true), $"A peaceful neighbour ({works.Title}, {works.Alive}: {overlay.RightClick(works)})");
            Letter(Key.O); Check(overlay.Smash && overlay.RightClick(works).Text == "Начать войну: два щелчка", $"O: the war ({overlay.RightClick(works)})"); for (int k = 0; k < 2; k++) Check(overlay.OrderAt(works.Position, MouseButton.Right), $"The click strikes ({k}, {overlay.MapActive}, {game.Pick(works.Position)?.Title} {b.At(works.Position)?.Title} {works.VisibleTo} {b.TerrainByte(works.Cell)} {game.Explored(works.Cell)}, {overlay.RightClick(works)}, {works.Alive}, {b.Outcome}, {game.Selection.Count})"); Check(b.AtWar(men[0], works) && men.All(a => a.Target == works.Id), "Two clicks begin it");
            Check(overlay.RightClick(works).Text == "Сломать", "At war it breaks the building"); game.FocusWorld(works.Position); overlay.Panel.TipAt = works.Position; await Shot("remake-smash"); Letter(Key.O); Check(!overlay.Smash && overlay.RightClick(works) == ("Захватить", true) && !overlay.OrderAt(works.Position, MouseButton.Right), $"O again: the port captures ({overlay.RightClick(works)})"); overlay.Panel.TipAt = null; game.ShowFog = true;
            // 61
            overlay.SetSpeed(1); Letter(Key.Minus); Check(game.Speed == .5f && overlay.Notice == "Скорость ×½", $"− slows the fight ({overlay.Notice})"); Letter(Key.Equal); Check(game.Speed == 1, "+ brings it back"); overlay.Panel.Press(overlay.Panel.SpeedRect(0).GetCenter(), MouseButton.Left); Check(game.Speed == .5f, "The button ×½"); overlay.SetSpeed(1);
            // 65
            Check(overlay.Gates.Toggle() == "Ворот у вас нет", "No gates yet"); foreach (int dx in new[] { -8, 10 }) { var at = (from y in Enumerable.Range(-9, 19) from x in Enumerable.Range(-9, 19) let c = home + new Vector2I(x, y) where b.ProbeIndex(14, c).Status == ConstructionPlacementStatus.Clear orderby c.DistanceSquaredTo(home + new Vector2I(dx, 0)) select c).First(); Check(b.BuildIndex(14, at) != null, "A gate is begun"); }
            Run(300, () => overlay.Gates.All().Count == 2); Check(overlay.Gates.All().Count == 2, "Two gates stand"); overlay.TurnGates(true); Check(overlay.Gates.All().All(g => g.GateMode == 2), "By themselves for their people"); Letter(Key.End); Check(overlay.Gates.AllShut, "End shuts all"); game.FocusWorld(overlay.Gates.All()[0].Position); Run(4); overlay.Panel.Pointer = overlay.Panel.GatesRect.GetCenter(); await Shot("remake-gates"); overlay.Panel.Pointer = null;
            overlay.Panel.Press(overlay.Panel.GatesRect.GetCenter(), MouseButton.Left); Check(overlay.Gates.All().All(g => g.GateMode == 1), "The button opens all"); overlay.TurnGates(true); b.SpawnForTest(10, home + new Vector2I(4, 7), 0); RemakeSettings.Turn("gates", true); overlay.RingAlarm(); Check(overlay.Alarm.On && overlay.Gates.AllShut, "The alarm shuts them"); overlay.RingAlarm(); Check(overlay.Gates.All().All(g => g.GateMode == 2), "and its end brings back what was"); RemakeSettings.Turn("gates", false);
            // 70
            overlay.Panel.KeysShown = true; await Shot("remake-keys"); overlay.Panel.KeysShown = false; overlay.SettingsPage = 0; await Shot("remake-binds"); overlay.SettingsPage = null;
        }
        // 63: what is in work, what is idle.
        async System.Threading.Tasks.Task StripChecks()
        {
            await Fresh(); var home = b.PlayerCastle.Cell; var panel = overlay.Panel; RemakePanel.Work Of(SkirmishActor a) => panel.Works().Single(w => w.Building == a); Run(1); Check(Of(b.PlayerCastle).Idle, "The castle waits");
            Vector2I Free(int kind) => (from y in Enumerable.Range(-18, 37) from x in Enumerable.Range(-18, 37) let c = home + new Vector2I(x, y) where b.ProbeIndex(kind, c).Status == ConstructionPlacementStatus.Clear && c.DistanceTo(home) > 6 orderby c.DistanceSquaredTo(home) select c).First();
            var barracks = b.BuildBarracks(Free(3))!; Run(4); Check(Of(barracks) is { Idle: false } raised && raised.Text.StartsWith("строится") && raised.Share is > 0 and < 1, $"It is being built ({Of(barracks)})"); Run(200, () => barracks.ConstructionRemaining <= 0); Run(1); Check(Of(barracks).Idle, "Built, it waits");
            var lab = b.SpawnForTest(12, home + new Vector2I(12, 0), 0); lab.Record[0x22] = 5; lab.Record[0x23] = 4; b.SetResources(new(9000, 9000, 9000, 60)); Check(Of(lab).Idle, "The laboratory waits for a choice"); b.StartLabLesson(lab, 16); b.BuildFarm(Free(2)); for (int k = 0; k < 3; k++) b.OrderUnit(barracks, 0); b.StartProduction(barracks); Run(10, () => Of(barracks).Share > 0 && Of(lab).Share > 0);
            Check(Of(barracks) is { Idle: false, Queue: 3, Share: > 0 } && Of(lab) is { Idle: false }, $"In work ({Of(barracks)}; {Of(lab)})"); int place = panel.Works().FindIndex(w => w.Building == barracks); panel.Pointer = panel.WorkRect(place).GetCenter(); await Shot("remake-strip"); panel.Pointer = null;
            game.FocusWorld(Vector2.Zero); panel.Press(panel.WorkRect(place).GetCenter(), MouseButton.Left); await Frames(2); Check(game.Selection.SetEquals([barracks.Id]) && game.VisibleWorld().HasPoint(barracks.Position), $"A click chooses it and shows it ({string.Join(",", game.Selection)}, {barracks.Id}, {barracks.Position}, {game.VisibleWorld()}, {overlay.MapActive})"); Check(panel.Covers(panel.ToScreen(panel.WorkRect(place).GetCenter())), "The map does not get the click");
            b.SetResources(new(0, 0, 0, 60)); Run(60, () => Of(barracks).Stuck); Check(Of(barracks).Stuck, $"Without money it says so ({Of(barracks)})"); RemakeSettings.Turn("strip", false); Check(panel.Works().Count == 0, "It can be switched off"); RemakeSettings.Turn("strip", true);
            b.SetResources(new(9000, 9000, 9000, 60)); b.PlayerCastle.GradeLeft = 0; Check(b.Improve(b.PlayerCastle) && Of(b.PlayerCastle) is { Idle: false } better && better.Text.StartsWith("улучшается до уровня"), $"A house that rises is not idle ({Of(b.PlayerCastle)})");
            panel.HousesOpen = true; panel.Press(panel.TradeRect.GetCenter(), MouseButton.Left); Check(panel.TradeOpen && !panel.HousesOpen, "The trade takes the place of the window of the houses"); panel.TradeOpen = false;
        }
        // 64, 67, 68, 69: the adviser, the things, the summary, the loudness.
        async System.Threading.Tasks.Task AdviceChecks()
        {
            await Fresh(); var panel = overlay.Panel; Run(8); Check(panel.Advised() is { Id: "workers" }, $"No worker yet ({panel.Advised()})"); panel.Pointer = panel.AdviceRect.GetCenter(); await Shot("remake-advice"); panel.Pointer = null; Check(panel.Covers(panel.ToScreen(panel.AdviceRect.GetCenter())), "The badge takes the mouse");
            b.SpawnForTest(10, b.PlayerCastle.Cell + new Vector2I(3, 6), 0); b.SetResources(new(9000, 9000, 9000, 60)); Run(8); Check(panel.Advised() == null, $"All is well ({panel.Advised()})"); b.SetResources(new(20, 9000, 9000, 60)); Run(1); Check(panel.Advised() == null, "Not at once"); Run(7); Check(panel.Advised() is { Id: "mine2" }, $"No metal ({panel.Advised()})");
            panel.Press(panel.AdviceRect.GetCenter(), MouseButton.Left); Check(panel.Advised() is not { Id: "mine2" }, "A click puts it away"); Run(20, () => { b.SetResources(new(9000, 9000, 9000, 0)); return panel.Advised() is { Id: "people" or "room" }; }); Check(panel.Advised() is { Id: "people" or "room" }, $"No people ({panel.Advised()}, {b.Population})"); RemakeSettings.Turn("adviser", false); Check(panel.Advised() == null, "Switched off"); RemakeSettings.Turn("adviser", true);
            // 67
            foreach (int code in Enumerable.Range(4, 32).Where(c => c != 34)) Check(RemakePanel.ItemText(code, b.ItemRules.Entries[code], b.Rules.TicksPerSecond).Length == 2, $"The words for {code} {b.ItemName((byte)code)}");
            b.Inventory[0] = 16; b.Inventory[1] = 31; game.OpenInventory(); void Pointer(int x, int y) { game.InventoryMouse = (0, x, y); game._Process(1 / 70.0); } for (int k = 0; k < 60; k++) Pointer(300, 240); var row = game.InventoryWindow!.Widgets().First(w => (w[0] & 0x7f) == 5 && w[2] == 16); int left = BitConverter.ToInt32(row, 4) + 24, top = BitConverter.ToInt32(row, 8) + 24; for (int k = 0; k < 6; k++) Pointer(left, top);
            Check(game.InventoryWindow.Shown == 16, $"The pointer is over the ball ({game.InventoryWindow.Shown})"); await Shot("remake-thing"); game.InventoryMouse = (2, 300, 240); game._Process(1 / 70.0); for (int k = 0; k < 60; k++) Pointer(300, 240); Check(!game.InventoryActive && overlay.MapActive, "The window goes"); game.InventoryMouse = null; b.Inventory[0] = b.Inventory[1] = 0;
            // 69
            Check(Volume.Share("ARMY__00.FX", 2, true) == 1 && Volume.Of("ARMY__02.FX", 13, true) == Volume.Kind.World && Volume.Of("WORK.FX", 4, false) == Volume.Kind.Signals, "The kinds of sounds"); overlay.SettingsPage = 4; panel.Press(panel.LoudRect(0, 1).GetCenter(), MouseButton.Left); Check(RemakeSettings.Loudness(Volume.Kind.Battle) == 25 && Volume.Share("ARMY__00.FX", 2, true) == .25f && Volume.Share("MAP_1.FX", 2, true) == 1, "The battle is quieter, the world is not");
            await Shot("remake-sound"); RemakeSettings.SetLoudness(Volume.Kind.Battle, 100); overlay.SettingsPage = null;
            // 68
            await Fresh(); Run(1); overlay.Journal.Note("Построено: Казарма", b.PlayerCastle.Position); string file = ProjectSettings.GlobalizePath("user://summary-check.json"); Check(game.SaveGame(file, "Игра") && game.LoadGame(file), "A save is loaded"); b = game.Battle; System.IO.File.Delete(file); Check(overlay is { SummaryOpen: true, WindowOpen: true } && panel.Summary().Events.Exists(e => e.Contains("Казарма")), "The summary opens"); overlay._Process(0); Check(game.TimeStopped, "The time stands"); await Shot("remake-summary");
            overlay._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.R, Keycode = Key.R, Pressed = true }); Check(!overlay.SummaryOpen, "Any key goes on");
        }
        // The things of the leader with the mouse of the real screen: the picture is where the click is, the tool aims at the cell under the pointer.
        async System.Threading.Tasks.Task ThingChecks()
        {
            var size = GetTree().Root.Size; if (!drawn) GetTree().Root.Size = new Vector2I(1280, 720); await Fresh(); await Frames(2); game._Process(0); System.Array.Clear(b.Inventory); game.FocusWorld(b.Hero.Position + new Vector2(13, 7)); await Frames(2); ThingsByMouse(game, 1.3f, out var picture); await picture(Shot);
            void Pass(uint buttons, Vector2 at, int n = 4) { game.InventoryScreen = (buttons, at); for (int k = 0; k < n; k++) game._Process(1 / 70.0); }
            void Send(InputEvent e) => overlay._UnhandledInput(e); var aside = game.ClassicToScreen(new(100, 240)); System.Array.Clear(b.Inventory); b.Inventory[0] = 16;
            var key = new InputEventKey { PhysicalKeycode = Key.I, Keycode = Key.I, Pressed = true }; var click = new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = aside };
            foreach (InputEvent way in new InputEvent[] { key, click })
            {
                game.SelectOne(b.Hero.Id); Send(key); Pass(0, aside, 60); Check(game.InventoryActive && game.Hud.InventoryRows().Count() == 1 && overlay.Panel.ItemHelp() is { Name: "Вещи предводителя" }, $"I opens the things ({game.InventoryActive}, {overlay.Panel.ItemHelp()})");
                Send(way); Pass(0, aside); Check(!game.InventoryActive && !game.InventoryShown && overlay.MapActive, $"{way.GetType().Name} closes them");
            }
            Send(key); Pass(0, aside, 60); var row = game.Hud.InventoryRows().First().Rect; click.Position = game.HudOrigin + row.GetCenter() * game.HudScale; Send(click); Check(game.InventoryActive, "A click on a thing does not close the window"); Send(key); Pass(0, aside);
            b.Inventory[0] = 0; Send(key); Pass(0, aside); Check(overlay.Panel.ItemHelp() is { Name: "Вещей у предводителя нет" }, "Nothing to show is said"); await Shot("remake-things-none"); Send(key); Pass(0, aside); Check(overlay.MapActive, "and closed"); game.InventoryScreen = null; if (!drawn) GetTree().Root.Size = size;
        }
        // 60: who stands behind a house or in the forest.
        async System.Threading.Tasks.Task RuinChecks()
        {   // The ruins lie under the men: a man in front of, in and behind the ruins of every kind is seen whole.
            await Fresh(); Check(game.RuinsUnder, "The ruins lie on the ground"); var home = b.PlayerCastle.Cell; var houses = new List<SkirmishActor>();
            foreach (int kind in new[] { 13, 3, 4, 6, 12, 9 })
            {
                var spots = (from y in Enumerable.Range(-18, 37) from x in Enumerable.Range(-18, 37) let c = home + new Vector2I(x, y) where b.ProbeIndex(kind, c).Status == ConstructionPlacementStatus.Clear && c.DistanceTo(home) > 6 orderby c.DistanceSquaredTo(home) select c).ToList();
                if (spots.Count == 0) continue; var house = b.BuildIndex(kind, spots[0]); if (house == null) continue; b.SetResources(new(9000, 9000, 9000, 60)); Run(200, () => house.ConstructionRemaining <= 0); houses.Add(house);
            }
            Check(houses.Count >= 4, $"Buildings of many kinds ({houses.Count})"); foreach (var house in houses) b.Demolish(house); Run(8); Check(b.PoolRuins.Count >= houses.Count && b.Ruins.Count == 0, $"Their ruins lie there ({b.PoolRuins.Count} of {houses.Count})");
            int n = 0; foreach (var house in houses)
            {
                foreach (int dy in new[] { -1, 0, 1 }) b.SpawnForTest(0, house.Cell + new Vector2I(dy, dy), 0);
                game.FocusWorld(house.Position); await Frames(2); await Shot($"remake-ruins-{n++}");
            }
        }
        async System.Threading.Tasks.Task ShadeChecks()
        {
            await Fresh(); var castle = b.PlayerCastle; var hiding = new List<string>(); SkirmishActor open = b.SpawnForTest(0, castle.Cell + new Vector2I(3, 6), 0); SkirmishActor? man = null; Run(.2);
            foreach (int kind in new[] { 13, 3, 4, 12 })
            {
                var at = (from y in Enumerable.Range(-18, 37) from x in Enumerable.Range(-18, 37) let c = castle.Cell + new Vector2I(x, y) where b.ProbeIndex(kind, c).Status == ConstructionPlacementStatus.Clear && c.DistanceTo(castle.Cell) > 6 orderby c.DistanceSquaredTo(castle.Cell) select c).First(); var house = b.BuildIndex(kind, at)!; b.SetResources(new(9000, 9000, 9000, 60)); Run(200, () => house.ConstructionRemaining <= 0);
                foreach (var c in from y in Enumerable.Range(1, 6) from x in Enumerable.Range(-3, 7) select at + new Vector2I(x, -y)) { if (!b.CanStand(open, c)) continue; var one = b.SpawnForTest(0, c, 0); if (!one.Alive) continue; game.FocusWorld(house.Position); await Frames(2); if (overlay.Shades.Hidden().Contains(one)) { hiding.Add($"{house.Title} {c - at}"); man ??= one; if (man == one) await Shot("remake-shades"); } if (one != man) b.StrikeForTest(one); }
            }
            GD.Print("SHADES ", string.Join("; ", hiding)); Check(man != null, "Somebody can hide behind a house");
            var tree = Enumerable.Range(0, b.Map.Width * b.Map.Height).Select(k => new Vector2I(k % b.Map.Width, k / b.Map.Width)).Where(c => b.InForestCell(c) && b.CanStand(open, c) && b.CanStand(open, c + Vector2I.Right)).OrderBy(c => c.DistanceSquaredTo(castle.Cell + new Vector2I(0, 5))).First(); SkirmishActor inside = b.SpawnForTest(0, tree, 0), foe = b.SpawnForTest(0, tree + Vector2I.Right, 3); Run(.2);
            game.FocusWorld(inside.Position); await Frames(2); var hidden = overlay.Shades.Hidden(); await Shot("remake-shades-forest"); Check(hidden.Contains(inside) && !hidden.Contains(open) && !hidden.Contains(foe), $"In the forest: the own one only ({string.Join(", ", hidden.Select(a => $"{a.Title} {a.Team} {a.Cell}"))}; {tree}, {foe.Cell}, {foe.Alive})");
            // The scout tower shows both, and the trees still stand over them; the pointer is there in every window.
            var scout = b.SpawnForTest(13, castle.Cell + new Vector2I(3, 8), 0); scout.TowerKind = TowerKind.Scout; b.SetGradeForTest(scout, 3); Run(.1);
            GD.Print($"SCOUT {scout.Cell} {tree} {b.Scouted(foe.Cell, b.Rules.PlayerSlot)}"); if (b.Scouted(foe.Cell, b.Rules.PlayerSlot) && b.Scouted(inside.Cell, b.Rules.PlayerSlot)) { hidden = overlay.Shades.Hidden(); Check(!b.HiddenFrom(foe, b.Rules.PlayerSlot) && b.UnderTrees(foe) && b.UnderTrees(inside) && hidden.Contains(foe) && hidden.Contains(inside), "Shown by the scout they are outlines, not whole figures over the trees"); } else Check(false, "The scout tower has the wood in its sight");
            game.FocusWorld(inside.Position); await Frames(2); await Shot("remake-scouted-forest");
            Check(overlay.Pointer.Shown && !overlay.Pointer.Plain && game.Hud.PointerElsewhere, "The pointer over the battle");
            async System.Threading.Tasks.Task Cursor((ushort First, ushort Last) family, Vector2? over = null)
            {
                await Frames(2); if (!drawn) return; Input.WarpMouse(game.GetCanvasTransform() * (over ?? open.Position + new Vector2(60, 60))); await Frames(2); game.ScrollMap(.001); game.Hud._Process(.1);
                Check(game.CursorFamily == family && game.Hud.CursorFrame >= family.First && game.Hud.CursorFrame <= family.Last, $"The pointer itself has the sign ({game.CursorFamily}, {game.Hud.CursorFrame}, wanted {family})");
            }
            // The right button: the cursor and the ring of the tools of the panel, the arrows for a walk and the skull over a foe.
            game.Selection.Clear(); game.Selection.Add(open.Id); game.FocusWorld(open.Position); await Frames(2); var field = open.Position + new Vector2(0, 40); overlay._Process(.9);
            Check(overlay.SignAt(field) == null, "The plain arrow over the ground"); game.IssueOrder(field); Check(overlay.SignAt(field) == OriginalOrderCursor.Move, "The right button on the ground: the arrows of a walk"); await Cursor(OriginalOrderCursor.Move); await Shot("remake-right-walk");
            overlay._Process(.9); Check(overlay.SignAt(field) == null, "and the arrow again");
            // A worker sent into the forest: the chips of the tool «Рубить лес».
            var axe = b.SpawnForTest(b.WorkerTemplate.TemplateIndex, open.Cell + new Vector2I(1, 0), 0); game.Selection.Clear(); game.Selection.Add(axe.Id);
            var wood = Enumerable.Range(0, b.Map.Width * b.Map.Height).Select(k => new Vector2I(k % b.Map.Width, k / b.Map.Width)).Where(c => b.Harvestable(c) && b.At((Vector2)c * 32 + Vector2.One * 16) == null).OrderBy(c => c.DistanceSquaredTo(axe.Cell)).First(); var trunk = (Vector2)wood * 32 + Vector2.One * 16; overlay._Process(.9);
            game.FocusWorld(trunk); await Frames(2); game.IssueOrder(trunk); Check(overlay.SignAt(trunk) == OriginalOrderCursor.Timber, $"The worker is sent to fell: the chips ({axe.Title}, {overlay.SignAt(trunk)})"); await Cursor(OriginalOrderCursor.Timber, trunk); await Shot("remake-right-timber");
            overlay._Process(.9); game.Selection.Clear(); game.Selection.Add(open.Id); game.IssueOrder(trunk); Check(overlay.SignAt(trunk) == OriginalOrderCursor.Move, "A soldier only goes there"); overlay._Process(.9); game.FocusWorld(open.Position); await Frames(2);
            var prey = (from y in Enumerable.Range(-4, 9) from x in Enumerable.Range(-4, 9) let c = open.Cell + new Vector2I(x, y) where !b.InForestCell(c) && b.CanStand(open, c) && c.DistanceTo(open.Cell) > 2 orderby c.DistanceSquaredTo(open.Cell) select b.SpawnForTest(0, c, 1)).First();
            Check(overlay.SignAt(prey.Position) == null, "A peaceful neighbour is no prey"); game.IssueOrder(prey.Position); game.IssueOrder(prey.Position); overlay._Process(.9); Check(b.AtWar(open, prey), "Two clicks begin the war");
            Check(b.Attackable(prey) && overlay.SignAt(prey.Position) is { } skull && skull == OriginalOrderCursor.For(2, b.PlayerObjectClass(prey)) && skull != OriginalOrderCursor.Target, $"The skull over a foe ({overlay.RightClick(prey)}, {overlay.SignAt(prey.Position)})");
            game.IssueOrder(prey.Position); Check(overlay.SignAt(field) == OriginalOrderCursor.For(2, b.PlayerObjectClass(prey)), "and after the strike"); await Cursor(OriginalOrderCursor.For(2, b.PlayerObjectClass(prey))); await Shot("remake-right-strike"); b.StrikeForTest(prey); game.Selection.Clear();
            void Pointed(string window) => Check(overlay.WindowOpen && overlay.Pointer.Shown && overlay.Pointer.Plain, $"The pointer is seen in the window {window}");
            for (int page = 0; page < 5; page++) { overlay.SettingsPage = page; await Frames(2); Pointed($"of the settings {page}"); } await Shot("remake-pointer"); overlay.SettingsPage = null;
            overlay.ToggleJournal(); await Frames(2); Pointed("of the journal"); overlay.ToggleJournal(); await Frames(2);
            RemakeSettings.Turn("shades", false); Check(overlay.Shades.Hidden().Count == 0, "It can be switched off"); RemakeSettings.Turn("shades", true);
        }
        // 66: the land of the hermits.
        async System.Threading.Tasks.Task LandChecks()
        {
            await Fresh(); Run(16); int me = b.Rules.PlayerSlot; var rufin = b.Actors.First(Skirmish.IsHermit); Check(overlay.Lands.Lands().Count == 0, "Nobody is met yet"); b.Diplomacy.Relations[rufin.Record[3], me] = 1; Run(1);
            Check(overlay.Lands.Lands() is [{ Men: false, Builders: true } land] && land.Cells.Size.X > 40 && land.Cells.End is { X: <= 128, Y: <= 128 } && overlay.Lands.Building(land.Cells.GetCenter()).Contains("войну") && overlay.Lands.Building(land.Cells.Position - Vector2I.One) == "", $"The land of the first hermit ({string.Join(", ", overlay.Lands.Lands())})");
            game.ShowFog = false; game.FocusWorld((Vector2)overlay.Lands.Lands()[0].Cells.Position * 32 + new Vector2(300, 200)); await Frames(2); await Shot("remake-land"); game.ShowFog = true;
            int was = MapAssets.Current; MapAssets.Current = 6; await Fresh(); SkirmishActor man = null!; for (int k = 0; k < 400 && man is not { Alive: true }; k++) { man = b.SpawnForTest(0, new(4 + k % 20, 4 + k / 20 * 3), 0); Run(.1); } Run(16); var garik = b.Actors.First(a => Skirmish.IsHermit(a) && a.Source.TemplateIndex == 19); b.Diplomacy.Relations[garik.Record[3], b.Rules.PlayerSlot] = 1; Run(1); var field = overlay.Lands.Lands().Single(); Check(field.Men && field.Cells.Size == new Vector2I(47, 47), $"Гарик ({field})");
            var goal = (from y in Enumerable.Range(field.Cells.Position.Y, 47) from x in Enumerable.Range(field.Cells.Position.X, 47) let c = new Vector2I(x, y) where b.CanStand(man, c) orderby c.DistanceSquaredTo(man.Cell) select c).First();
            Check(!field.Cells.HasPoint(man.Cell) && b.Move([man.Id], goal) > 0, $"The man goes there ({man.Cell} to {goal})"); Run(.3); Check(overlay.Notice.Contains("он не терпит"), $"and the player is warned ({overlay.Notice}, {man.Goal})"); MapAssets.Current = was;
        }
        // The next tribute beside the stores and the one out of turn.
        async System.Threading.Tasks.Task TributeChecks()
        {
            await Fresh(); for (int k = 0; k < 3; k++) b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(3 + k, 6), 0); b.SetResources(new(500, 600, 700, 60)); Run(16); var (goods, gold) = b.TributeNow; Check(b.WagesNow >= 48 && b.NextTax.Gold == gold - b.WagesNow && goods == gold * Skirmish.EvenTaxPercent / 100, $"The forecast has two parts ({goods}, {gold}, {b.WagesNow})");
            overlay.Panel.Pointer = overlay.Panel.GoodsRect.GetCenter(); await Shot("remake-tribute-next"); overlay.Panel.Pointer = overlay.Panel.TributeRect.GetCenter(); await Shot("remake-tribute"); overlay.Panel.Pointer = null;
            var had = b.Resources; int term = b.NextTax.Updates; (goods, gold) = b.TributeNow; overlay.Panel.Press(overlay.Panel.TributeRect.GetCenter(), MouseButton.Left); Check(b.Gold == had.Third + gold && b.Metal == had.First + goods && b.Wood == had.Second + goods && b.NextTax.Updates == term && b.TributeWait == 10, $"The button takes it, the term stays ({had} to {b.Resources})");
            had = b.Resources; Check(!overlay.Panel.TakeTribute() && b.Resources.Third == had.Third && overlay.Notice.Contains("ещё 10 сборов"), $"Only once ({overlay.Notice})"); await Shot("remake-tribute-wait");
            while (b.NextTax.Updates > 2) b.Advance(Math.Min(200, b.NextTax.Updates - 2) / b.Rules.TicksPerSecond); b.Advance(4 / b.Rules.TicksPerSecond); Check(b.TributeWait == 9, $"A usual collection counts ({b.TributeWait})");
            b.TakeTributeWait(1); while (b.NextTax.Updates > 2) b.Advance(Math.Min(200, b.NextTax.Updates - 2) / b.Rules.TicksPerSecond); b.Advance(4 / b.Rules.TicksPerSecond); Check(b.TributeWait == 0 && (b.Outcome != "" || b.CanCollectTribute), $"Then it may be taken again ({b.TributeWait}, {b.Outcome})");
            await Fresh(); Run(1); Check(b.CollectTribute(), "Before a save"); b.Advance(.2); var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "tribute")); Check(again.TributeWait == 10, $"A save keeps the term ({again.TributeWait})"); again.Dispose();
        }
        // 71: goods for goods, six bargains.
        async System.Threading.Tasks.Task TradeChecks()
        {
            await Fresh(); b.SetResources(new(250, 190, 450, 60)); var p = overlay.Panel; Check(!p.TradeOpen && b.MarketOpen, "The trade is there and shut"); p.Press(p.TradeRect.GetCenter(), MouseButton.Left); Check(p.TradeOpen, "The button opens it"); await Shot("remake-trade");
            void Row(int k, bool many = false) => p.Press(p.TradeRow(k).GetCenter(), MouseButton.Left, many); Row(3); Check(b.Resources is { Second: 190, Third: 450 } && overlay.Notice.Contains("Нужно 200 дерева"), $"Too little wood ({overlay.Notice})"); Row(0); Check(b.Resources is { First: 150, Second: 290, Third: 450 }, $"Wood for metal ({b.Resources})");
            Row(1, true); Check(b.Resources is { First: 150, Second: 690, Third: 50 }, $"With Shift as much as the gold allows ({b.Resources})"); Row(2); Check(b.Resources is { First: 50, Third: 150 }, $"Gold for metal ({b.Resources})"); Row(3); Check(b.Resources is { Second: 490, Third: 250 }, $"Gold for two of wood ({b.Resources})"); Row(4); Check(b.Resources is { First: 150, Second: 290 }, $"Metal for two of wood ({b.Resources})"); Row(5); Check(b.Resources is { First: 250, Second: 290, Third: 150 }, $"Metal for gold ({b.Resources})");
            var sum = overlay.Statistics.Sum(-1, false).Of(Northwind.Remake.Statistics.Row.Trade); Check(sum is [0, 100, -300], $"The statistics know of it ({string.Join(", ", sum)})");
            overlay.ShowJournal(4); await Shot("remake-trade-counts"); overlay.ShowJournal(null); await Fresh(); var start = b.Resources; Check(b.Barter(2, 3) == 3 && b.Resources.Third == start.Third + 300 && b.Barter(9, 1) == 0, "Three loads at once"); b.Advance(.2); var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "trade") with { Image = null }); Check(again.Resources is { First: 9700, Third: 20300 }, $"The journal repeats it ({again.Resources})"); again.Dispose(); p.TradeOpen = false;
        }
        // The dragon of the map 10 in both graphics: his frames are larger than the cells of the atlas (tests/AtlasChecks.cs).
        async System.Threading.Tasks.Task DragonShots()
        {
            if (!drawn) return; bool fine = RemakeSettings.Hd; await Fresh(); Check(game.TravelTo(10), "To the dragon"); b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; b.SetCheats(SkirmishCheats.OpenMap); Run(1);
            var dragon = b.SceneryObjects.First(Skirmish.IsDragon); dragon.Record[0x15] = 1; dragon.Record[0x17] &= 0x7f; for (int k = 0; k < 400 && dragon.Record[0x15] < 2; k++) b.Advance(1.001 / b.Rules.TicksPerSecond);
            foreach (bool hd in new[] { false, true }) { RemakeSettings.Set(hd: hd); game.FocusWorld(dragon.Position); await Frames(2); b.SetCheats(SkirmishCheats.OpenMap); await Shot($"remake-dragon-{(hd ? "hd" : "pixels")}"); }
            RemakeSettings.Set(hd: fine);
        }
        // The mines hold twenty times more; on a map begun before, what is left grows.
        async System.Threading.Tasks.Task MineChecks()
        {
            SkirmishActor Dig(bool rich)
            {
                game.Restart(); b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; b.SetResources(new(9000, 9000, 9000, 60)); if (rich) b.TakeRichMines(); var home = b.PlayerCastle.Cell;
                var site = (from r in Enumerable.Range(3, 20) from y in Enumerable.Range(-r, 2 * r + 1) from x in Enumerable.Range(-r, 2 * r + 1) let c = home + new Vector2I(x, y) where Math.Max(Math.Abs(x), Math.Abs(y)) == r && b.ProbeMine(c).Status == ConstructionPlacementStatus.Clear && b.MineDepositAt(c).Count > 0 select c).First();
                uint marks = (uint)b.MineDepositAt(site).Count; var mine = b.BuildMine(site)!; b.SetCheats(SkirmishCheats.FastBuildings); for (int k = 0; k < 60; k++) b.Advance(1.001 / b.Rules.TicksPerSecond); Check(mine.ConstructionRemaining <= 0 && Foreman.Stock(mine) == marks * 2048 * (rich ? 20u : 1), $"The ore of a mine, rich {rich} ({marks}, {Foreman.Stock(mine)})"); return mine;
            }
            await Fresh(); Check(b.RichMines, "The remake asks for it"); var old = Dig(false); uint had = Foreman.Stock(old); b.TakeRichMines(); Check(Foreman.Stock(old) == had * 20, "An older mine grows"); Dig(true);
            var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "mines", image: true)); Check(again.RichMines, "The save keeps it"); again.Dispose();
            // The marks of the ore on the map go twenty times slower: one for 40960.
            var raw = new byte[0x28]; int gone = 0; raw[3] = 0; raw[0x23] = 2; BitConverter.TryWriteBytes(raw.AsSpan(0x24), 2 * 40960u); var man = new byte[0x35]; for (int k = 0; k < 820; k++) { raw[0x17] |= 0x40; OriginalOreRules.Extract(raw, 1, 0, man, (_, _) => true, (_, _) => gone++, 40960); } Check(gone == 2 && BitConverter.ToUInt32(raw, 0x24) == 0, $"Two marks for two loads of the map ({gone})");
        }
        // «Перенести»: half of the price, the same building on another place, also after a load and in the journal.
        async System.Threading.Tasks.Task MovingChecks()
        {
            await Fresh(); var home = b.PlayerCastle.Cell; SkirmishActor Put(int kind)
            {
                var at = (from r in Enumerable.Range(4, 20) from y in Enumerable.Range(-r, 2 * r + 1) from x in Enumerable.Range(-r, 2 * r + 1) let c = home + new Vector2I(x, y) where Math.Max(Math.Abs(x), Math.Abs(y)) == r && b.ProbeIndex(kind, c).Status == ConstructionPlacementStatus.Clear && (kind != 6 || b.MineDepositAt(c).Count > 0) select c).First();
                return kind switch { 3 => b.BuildBarracks(at)!, 4 => b.BuildMill(at)!, 6 => b.BuildMine(at)!, 9 => b.BuildFarm(at)!, 12 => b.BuildSmithy(at)!, _ => b.BuildIndex(kind, at)! };
            }
            b.SetCheats(SkirmishCheats.FastBuildings); var houses = new List<SkirmishActor>(); foreach (int kind in new[] { 3, 4, 9, 12, 13, 15, 6 }) { b.SetResources(new(9000, 9000, 9000, 60)); houses.Add(Put(kind)); Run(.3); }
            b.SetCheats(SkirmishCheats.FastBuildings); for (int k = 0; k < 60; k++) b.Advance(1.001 / b.Rules.TicksPerSecond); Check(houses.TrueForAll(h => h.ConstructionRemaining <= 0 && b.CanMove(h)) && !b.CanMove(b.PlayerCastle), $"All but the castle can go: {string.Join(", ", houses.Select(h => $"{h.Title} {h.ConstructionRemaining:0.0} {h.Standing} {h.Ruined} {b.CanMove(h)}"))}"); b.SetCheats(SkirmishCheats.None);
            Vector2I Free(SkirmishActor h) => (from r in Enumerable.Range(1, 24) from y in Enumerable.Range(-r, 2 * r + 1) from x in Enumerable.Range(-r, 2 * r + 1) let c = h.Cell + new Vector2I(x, y) where Math.Max(Math.Abs(x), Math.Abs(y)) == r && game.Explored(c) && b.MoveFits(h, c) select c).First();
            int flagged = 0; foreach (var h in houses)
            {
                game.SelectOne(h.Id); var card = overlay.Panel.Commands.Card(); var button = card.Find(c => c.Grade == GradeAct.Move); Check(button is { Enabled: true } && card.Select(c => c.Cell).Distinct().Count() == card.Count && (h.Index02 != 3 || card.Exists(c => c.Label.StartsWith("Умения"))) && card.Exists(c => c.Grade == GradeAct.Improve), $"The button of {h.Title}: {string.Join(", ", card.Select(c => $"{c.Cell} {c.Label}"))}");
                if (h.Index02 == 3) b.SetGradeForTest(h, 2); var old = h.Cell; int health = h.Health, grade = h.Grade; var have = b.Resources; var price = b.PriceOf(h); var to = Free(h);
                Check(overlay.Panel.Commands.Press(button!) && game.MovingBuilding == h && game.PlacementClear(to) && !game.PlacementClear(old), $"In the hand: {h.Title}"); var marks = b.Fx.Records(2, 0x1c, 0x1d).Concat(b.Fx.Records(1, 0x1d, 0x1e)).Count(r => BitConverter.ToUInt32(r, 0x12) == Skirmish.EffectParent(h)); Check(b.MoveBuilding(h, to) == h && h.Cell == to && h.Health == health && h.Grade == grade, $"Moved: {h.Title}"); var flags = b.Fx.Records(2, 0x1c, 0x1d).Concat(b.Fx.Records(1, 0x1d, 0x1e)).Where(r => BitConverter.ToUInt32(r, 0x12) == Skirmish.EffectParent(h)).ToList();
                Check(flags.Count == marks && flags.TrueForAll(r => new Vector2(BitConverter.ToUInt32(r, 7), BitConverter.ToUInt32(r, 0xc)).DistanceTo(h.Position) < 100), $"Its flag goes with it: {h.Title} ({marks})"); flagged += marks; game.EndPlacement(); Check(game.MovingBuilding == null, "Out of the hand");
                var now = b.Resources; Check(have.First - now.First == (price.First + 1) / 2 && have.Second - now.Second == (price.Second + 1) / 2 && have.Third - now.Third == (price.Third + 1) / 2 && have.Fourth == now.Fourth, $"Half of the price: {h.Title}");
                int cells = b.Occupancy.Cells.ToArray().Count(c => c == h.Id); Check(cells == h.Parameters[3] * h.Parameters[4], $"Its cells only: {h.Title} ({cells})"); Check(h.Index02 != 6 || Foreman.Stock(h) == (uint)b.MineDepositAt(to).Count * 40960, "The ore of the new place");
            }
            Check(flagged > 0, $"Some of them had a flag ({flagged})");
            Run(.5); var far = houses[2]; b.SetResources(new(0, 0, 0, 60)); Check(b.MoveBuilding(far, Free(far)) == null, "Not without the money"); b.SetResources(new(9000, 9000, 9000, 60)); Check(b.MoveBuilding(far, houses[0].Cell) == null, "Not on another building");
            // The loads of wood go to the sawmill where it stands now.
            var mill = houses[1]; var men = b.Actors.Where(a => a is { Team: 0, Worker: true, Alive: true }).ToList(); if (men.Count == 0) men.Add(b.SpawnForTest(10, home + new Vector2I(0, 6), 0)); var tree = (from y in Enumerable.Range(0, b.Map.Height) from x in Enumerable.Range(0, b.Map.Width) let c = new Vector2I(x, y) where b.Harvestable(c) orderby c.DistanceSquaredTo(mill.Cell) select c).First();
            Check(b.GatherTimber(men.Select(a => a.Id), tree) > 0, "To the wood"); Run(20);
            var open = (from r in Enumerable.Range(1, 24) from y in Enumerable.Range(-r, 2 * r + 1) from x in Enumerable.Range(-r, 2 * r + 1) let c = tree + new Vector2I(x, y) where Math.Max(Math.Abs(x), Math.Abs(y)) == r && b.MoveFits(mill, c) && Enumerable.Range(0, 49).All(k => b.BuildCellFree(mill.Template, c + new Vector2I(k % 7 - 3, k / 7 - 3))) select c).First(); Check(b.MoveBuilding(mill, open) == mill, "The sawmill goes to the open"); uint wood = b.Resources.Second; for (int k = 0; k < 12 && b.Resources.Second <= wood; k++) { Run(10); } Check(b.Resources.Second > wood, $"The wood comes ({wood}, {b.Resources.Second})");
            var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "moving", image: true)); Check(houses.TrueForAll(h => again.Find(h.Id) is { } o && o.Cell == h.Cell && o.Grade == h.Grade), "The save"); again.Dispose();
            if (drawn) { game.SelectOne(houses[0].Id); game.FocusWorld(houses[0].Position); game.BeginMove(houses[0]); await Frames(3); await Shot("remake-moving"); game.EndPlacement(); }
            // The journal alone, on the stores of a new game.
            game.Restart(); b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; home = b.PlayerCastle.Cell; var farm = Put(9); b.SetCheats(SkirmishCheats.FastBuildings); for (int n = 0; n < 60; n++) b.Advance(1.001 / b.Rules.TicksPerSecond); var goal = Free(farm); Check(b.MoveBuilding(farm, goal) == farm, "A farm of a new game"); for (int n = 0; n < 60; n++) b.Advance(1.001 / b.Rules.TicksPerSecond);
            again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "moving", image: false)); Check(again.Find(farm.Id)?.Cell == goal && again.Resources == b.Resources, $"The journal ({again.Find(farm.Id)?.Cell} {goal}, {again.Resources} {b.Resources})"); again.Dispose();
        }
        // The workers of the horde (map 3): the ordinary ones in white, in both graphics.
        async System.Threading.Tasks.Task HordeChecks()
        {
            bool fine = RemakeSettings.Hd; int start = MapAssets.Current; MapAssets.Current = 3; await Fresh(); Run(4); var men = b.Actors.Where(a => a.Alive && a.Source.TemplateFile == "ARMY__01.DAT" && a.Source.TemplateIndex is 15 or 16 or 17).ToList();
            foreach (bool hd in new[] { false, true })
            {
                RemakeSettings.Set(hd: hd); Check(men.Count > 0 && men.TrueForAll(a => game.PictureOf(a) is { } p && p.Frame.TemplateIndex == a.Source.TemplateIndex && ((Northwind.Remake.HdPictures)game.Pictures!).Look(p.Frame, p.At) != null), $"Every worker of the horde has his picture ({men.Count}, hd {hd})");
            }
            RemakeSettings.Set(hd: fine); MapAssets.Current = start;
        }
        // 78: the veterans have names.
        async System.Threading.Tasks.Task VeteranChecks()
        {
            await Fresh(); var home = b.PlayerCastle.Cell; var stats = overlay.Statistics; stats.Restore(null); overlay.Journal.Restore(null); int Told(string text) => overlay.Journal.Entries.Count(e => e.Text.Contains(text)); SkirmishActor Man(int kind, int x, int exp, int team = 0) { var a = b.SpawnForTest(kind, home + new Vector2I(x, 11), team); a.Record[0x16] = (byte)exp; return a; }
            var men = new[] { Man(0, 2, 95), Man(0, 3, 96), Man(1, 4, 110), Man(10, 5, 110), Man(16, 7, 110) }; var foe = Man(0, 14, 120, 1); foe.Detached = true; await Frames(2); Run(1.5);
            Check(men.Select(stats.VeteranOf).SequenceEqual([null, "Добрыня", "Ратибор", null, null]) && stats.VeteranOf(foe) == null, $"From 96 on a fighter has a name ({string.Join(", ", men.Select(a => stats.VeteranOf(a) ?? "-"))})"); Check(Told("заслужил имя: Добрыня") == 1, "The journal tells of it once");
            game.SelectOne(men[1].Id); game.FocusWorld(men[1].Position); await Frames(2); await Shot("remake-veteran"); ControlGroups.SelectUnits(game, [.. men.Select(a => a.Id)]); overlay.Panel.Pointer = overlay.Panel.UnitRects(5)[1].GetCenter(); await Shot("remake-veteran-squad"); overlay.Panel.Pointer = null;
            for (int k = 0; k < 10; k++) stats.Write(new(LedgerKind.Slain, b.Rules.PlayerSlot, 0, 0, 0, foe, (int)men[1].Id)); Check(stats.KillsOf(men[1]) == 10 && Told("Добрыня: на счету уже 10 врагов") == 1, "Ten killed");
            stats.Restore(System.Text.Json.JsonSerializer.Deserialize<Statistics.Kept>(System.Text.Json.JsonSerializer.Serialize(stats.Counts))); Check(stats.VeteranOf(men[1]) == "Добрыня", "The save keeps the name"); stats.Write(new(LedgerKind.Lost, b.Rules.PlayerSlot, 0, 0, 0, men[1])); Check(stats.VeteranOf(men[1]) == null && Told("Погиб Добрыня, ") == 1 && Told("Убил врагов: 10") == 1, "His end is told");
            men[0].Record[0x16] = 96; Run(1.5); Check(stats.VeteranOf(men[0]) == "Горислав", $"A name is given once ({stats.VeteranOf(men[0])})"); var borne = Veterans.Names.ToList(); Check(Veterans.Next(borne) == "Добрыня Младший" && Veterans.Names.Distinct().Count() == Veterans.Names.Length, "There is a name for everybody");
        }
        // 53: the player chooses the research.
        async System.Threading.Tasks.Task LabChecks()
        {
            await Fresh(); var home = b.PlayerCastle.Cell; SkirmishActor Put(int kind, Func<Vector2I, SkirmishActor?> build) { var made = (from y in Enumerable.Range(-20, 41) from x in Enumerable.Range(-20, 41) let c = home + new Vector2I(x, y) where b.ProbeIndex(kind, c).Status == ConstructionPlacementStatus.Clear orderby c.DistanceSquaredTo(home) select c).Select(build).First(a => a != null)!; b.SetResources(new(9000, 9000, 9000, 60)); return made; }
            var lab = b.SpawnForTest(12, home + new Vector2I(12, 0), 0); lab.Record[0x22] = 5; lab.Record[0x23] = 4; b.SetResources(new(9000, 9000, 9000, 60)); Run(1); Check(Skirmish.IsPlayerLab(lab), "The laboratory stands"); var card = overlay.Panel.Commands; game.SelectOne(lab.Id);
            // 31.12: the laboratory learns like a house its skills (SkirmishLabLessons); the rest of these checks is the laboratory of a world of before.
            Check(b.LabLessons && lab.Record[0x15] == 0 && card.Card().Where(c => c.Research != null).Select(c => (c.Key, c.Enabled)).SequenceEqual([("W", true), ("E", false), ("R", false)]), "Lessons: nothing begins by itself, the catapult is open");
            uint gold = b.Gold; Check(card.PressKey("W", false) && Skirmish.LabTopicOf(lab) == 16 && b.Gold == gold - Skirmish.LabLessonGold, "W pays 500 and the catapult is learned");
            Check(card.PressKey("W", false) && lab.LabTopic == 0 && b.Gold == gold, "W again breaks it off and the gold comes back");
            b.LabLessonsForTest(false); Run(1);
            var tree = b.ResearchTree(lab); Check(tree.Single(t => t.Id == 16).Step == Skirmish.ResearchStep.Running && tree.Single(t => t.Id == 22).Step == Skirmish.ResearchStep.Closed, $"By itself it begins with the catapult ({string.Join(", ", tree)})");
            Check(card.Card().Where(c => c.Research != null).Select(c => (c.Key, c.Enabled, c.Why == "")).SequenceEqual([("W", true, false), ("E", false, false), ("R", false, false)]), "Three buttons, the closed ones tell why");
            Run(120, () => b.Researching(lab)!.Value.Remaining < 450); uint paid = b.Researching(lab)!.Value.Remaining; OriginalTechRules.Complete(b.TreeOf(b.Rules.PlayerSlot), 2, 0); Run(1); Check(card.Card().Single(c => c.Research == 22).Enabled, "The farms open the stable"); await Shot("remake-lab");
            Check(card.PressKey("E", false) && b.Researching(lab) is { Text: "Изобретение конюшни", Remaining: 1000 }, $"The player takes it ({b.Researching(lab)})"); overlay.Panel.Pointer = overlay.Panel.CellRect(1).GetCenter(); await Shot("remake-lab-choice"); overlay.Panel.Pointer = null;
            Check(card.PressKey("W", false) && b.Researching(lab)!.Value.Remaining == paid, $"and back: what was paid stays paid ({b.Researching(lab)}, {paid})"); Check(lab.Record[0x23] == Skirmish.FullLabRate && !card.PressKey("W", false), "The running one cannot be chosen again");
            card.PressKey("E", false); Run(500, () => b.ResearchTree(lab).Single(t => t.Id == 22).Step == Skirmish.ResearchStep.Done); Run(1); Check(b.ResearchTree(lab).Single(t => t.Id == 22).Step == Skirmish.ResearchStep.Done && b.Researching(lab)?.Remaining <= paid, $"The stable is learned, the catapult goes on from where it stood ({b.Researching(lab)})");
        }
        // The laboratory as it is built, with the lowest rate and one man: a click must be seen to work.
        async System.Threading.Tasks.Task QuickLabChecks()
        {
            await Fresh(); b.LabLessonsForTest(false); var home = b.PlayerCastle.Cell; byte[] Tree() => b.TreeOf(b.Rules.PlayerSlot); OriginalTechRules.Complete(Tree(), 1, 15);   // the laboratory of a world of before 31.12
            var lab = (from y in Enumerable.Range(-20, 41) from x in Enumerable.Range(-20, 41) let c = home + new Vector2I(x, y) where b.ProbeIndex(12, c).Status == ConstructionPlacementStatus.Clear orderby c.DistanceSquaredTo(home) select c).Select(c => b.BuildIndex(12, c)).First(a => a != null)!;
            Run(400, () => lab.ConstructionRemaining <= 0); b.SetResources(new(9000, 9000, 9000, 60)); game.SelectOne(lab.Id); Run(2); var card = overlay.Panel.Commands; void Click(int cell) => overlay.Panel.Press(overlay.Panel.CellRect(cell).GetCenter(), MouseButton.Left); uint Left() => b.Researching(lab)!.Value.Remaining;
            Check(card.Card().TrueForAll(c => c.Slot?.Mode != 9) && card.Card().Select(c => c.Cell).Distinct().Count() == card.Card().Count, "No screen lies over the buttons of the laboratory, every button has a cell"); Check(lab.Record[0x23] == 1 && b.LabSeconds(lab, 500) > 600, $"By itself it is slow ({b.LabSeconds(lab, 500)} s)"); await Shot("remake-lab-slow");
            Click(2); Check(b.Researching(lab)!.Value.Text == "Изобретение катапульты" && overlay.Notice == "Сначала нужны фермы на 40 жителей", $"A closed one tells why ({overlay.Notice})");
            Click(1); Check(lab.Record[0x23] == Skirmish.FullLabRate && overlay.Notice.StartsWith("Катапульта: осталось 1 мин"), $"The click on the running one speeds it up ({overlay.Notice})"); uint before = Left(), gold = b.Gold; double told = b.LabSeconds(lab, before)!.Value; await Shot("remake-lab-quick");
            Run(15); Check(before - Left() == 100 && gold - b.Gold == 100, $"A hundred for a payment ({before}, {Left()})"); OriginalTechRules.Complete(Tree(), 2, 0); Run(1); Click(2); Check(b.Researching(lab) is { Text: "Изобретение конюшни", Remaining: 1000 } && overlay.Notice.StartsWith("Конюшня: осталось 2 мин"), $"The stable is taken ({overlay.Notice})");
            uint people = b.FreePeople; Click(5); Click(5); Check(lab.Record[0x22] == 3 && b.FreePeople == people - 2, "Two men more"); Click(6); Check(lab.Record[0x22] == 2 && b.FreePeople == people - 1, "One goes back"); double need = b.LabSeconds(lab, 1000)!.Value; long from = b.UpdatesRun; bool Has(int id) => b.ResearchTree(lab).Single(t => t.Id == id).Step == Skirmish.ResearchStep.Done;
            gold = b.Gold; Run(need + 20, () => Has(22)); double took = (b.UpdatesRun - from) / b.Rules.TicksPerSecond; Check(Has(22) && took <= need && took > need - 16, $"It is learned in the time told ({took:0}, {need:0})"); Check(gold - b.Gold <= 1000, $"for its price ({gold - b.Gold})");
            Click(5); Run(1); Check(b.Researching(lab) is { Text: "Изобретение катапульты" } && lab.Record[0x22] == 3, "Then the catapult"); BitConverter.TryWriteBytes(lab.Record.AsSpan(0x24), 250u); b.SetResources(new(9000, 9000, 0, 50)); Run(1); uint stands = Left(); overlay.Panel.Commands.LabTime(lab); for (int k = 0; k < 600; k++) { b.SetResources(b.Resources with { Third = 0 }); b.Advance(1.001 / b.Rules.TicksPerSecond); }
            Check(!Has(16) && Left() == stands, "Without gold it stands and is not given for nothing"); b.SetResources(b.Resources with { Third = 70 }); for (int k = 0; k < 257 && Left() == stands; k++) b.Advance(1.001 / b.Rules.TicksPerSecond); Check(stands - Left() is 60 or 70 && lab.Record[0x23] == Skirmish.FullLabRate, $"A small purse pays what it can ({stands}, {Left()}, {b.Gold})");
            Click(0); Check(lab.Record[0x23] == 1, "The slow work saves gold"); var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "lab", 1, image: true)); var twin = again.Find(lab.Id)!; Check(again.QuickLab && twin.Record[0x22] == 3 && twin.Record[0x23] == 1, "A save keeps the rate and the staff");
        }
        // 54: the marks of the small map.
        async System.Threading.Tasks.Task MarkChecks()
        {
            await Fresh(); Run(1); int Marks(MapMarks.Kind kind) => overlay.Marks.Marks.Count(m => m.Kind == kind); string All() => string.Join(", ", Enum.GetValues<MapMarks.Kind>().Select(k => $"{k} {Marks(k)}")); string dark = All(); int seen = Marks(MapMarks.Kind.Chest) + Marks(MapMarks.Kind.Hermit);
            game.ShowFog = false; Run(1); string open = All(); Check(Marks(MapMarks.Kind.Exit) > 0 && Marks(MapMarks.Kind.Chest) + Marks(MapMarks.Kind.Thing) > 0 && Marks(MapMarks.Kind.Chest) + Marks(MapMarks.Kind.Hermit) >= seen, $"What the player has seen is marked (in the dark: {dark}; open: {open})"); await Shot("remake-marks");
            RemakeSettings.Turn("exits", false); Run(1); Check(Marks(MapMarks.Kind.Exit) == 0 && Marks(MapMarks.Kind.Chest) + Marks(MapMarks.Kind.Thing) > 0, "Every kind can be hidden"); RemakeSettings.Turn("exits", true); overlay.SettingsPage = 2; await Shot("remake-help"); overlay.SettingsPage = null; game.ShowFog = true;
        }
        // 40, 42, 43, 46: the settlement.
        async System.Threading.Tasks.Task SettlementChecks()
        {
            void Letter(Key key) => overlay._UnhandledInput(new InputEventKey { PhysicalKeycode = key, Keycode = key, Pressed = true });
            await Fresh(); var home = b.PlayerCastle.Cell; game.Selection.Clear(); var view = game.Camera.Position; Letter(Key.B); Check(game.Selection.SetEquals([b.PlayerCastle.Id]) && game.Camera.Position == view && overlay.Panel.Commands.Card().Count(c => c.Item != null) >= 5, "B opens the buildings, the view stays");
            Vector2I Free(Func<Vector2I, ConstructionPlacement> probe) => (from y in Enumerable.Range(-15, 31) from x in Enumerable.Range(-15, 31) let c = home + new Vector2I(x, y) where probe(c).Status == ConstructionPlacementStatus.Clear && c.DistanceTo(home) > 6 orderby c.DistanceSquaredTo(home) select c).First();
            var barracks = b.BuildBarracks(Free(b.ProbeBarracks))!; var farm = b.BuildFarm(Free(b.ProbeFarm))!; var tower = b.BuildTower(TowerKind.Scout, Free(c => b.ProbeIndex(13, c)))!; Run(200, () => barracks.ConstructionRemaining <= 0 && farm.ConstructionRemaining <= 0 && tower.ConstructionRemaining <= 0); Check(barracks.ConstructionRemaining <= 0 && tower.ConstructionRemaining <= 0, "The buildings stand");
            // 42
            var (farmAt, towerAt) = (farm.Position, tower.Position); foreach (var gone in new[] { farm, tower }) b.StrikeForTest(gone); Run(12); Check(overlay.Rebuild.Places.Count == 2, $"Two outlines ({string.Join(", ", overlay.Rebuild.Places)})"); b.Demolish(barracks); Run(12); Check(overlay.Rebuild.Places.Count == 2, "None for the building pulled down by the player");
            game.FocusWorld(farmAt); await Shot("remake-lost"); game.SelectOne(b.Hero.Id); foreach (var at in new[] { farmAt, towerAt }) Check(overlay.OrderAt(at, MouseButton.Left), "A click takes the outline"); Run(1);
            Check(overlay.Rebuild.Places.Count == 0 && b.Actors.Any(a => a is { Team: 0, Alive: true, ConstructionRemaining: > 0 } && a.Source.TemplateName == "Ферма" && a.Position == farmAt) && b.Actors.Any(a => a is { Team: 0, Alive: true, TowerKind: TowerKind.Scout } && a.Position == towerAt), $"The same ones are begun at the same places ({overlay.Notice})");
            // 43
            barracks = b.BuildBarracks(Free(b.ProbeBarracks))!; Run(200, () => barracks.ConstructionRemaining <= 0); game.SelectOne(barracks.Id); var archer = overlay.Panel.Commands.Card().First(c => c.Item?.TemplateIndex == 1); for (int k = 0; k < 3; k++) overlay.Panel.Turn(overlay.Panel.CellRect(archer.Cell).GetCenter(), 1);
            int Archers() => b.Actors.Count(a => a is { Team: 0, Alive: true, Structure: false } && a.Source.TemplateIndex == 1); Check(overlay.Producers.Wanted(barracks.Id, 1) == 3, "The wheel sets three"); var archerAt = overlay.Panel.CellRect(archer.Cell).GetCenter();
            overlay.Panel.Press(archerAt, MouseButton.Left, shift: true); Check(overlay.Producers.Wanted(barracks.Id, 1) == 999 && b.Orders(barracks).Count == 0, "Shift and a click: keep 999, no order of five (01.01.2027)");
            for (int k = 0; k < 5; k++) overlay.Panel.Turn(archerAt, 1); Check(overlay.Producers.Wanted(barracks.Id, 1) == 999, "The wheel stops at 999");
            overlay.Panel.Press(archerAt, MouseButton.Left, shift: true); Check(overlay.Producers.Wanted(barracks.Id, 1) == 0, "Once more: none kept");
            for (int k = 0; k < 3; k++) overlay.Panel.Turn(archerAt, 1); overlay.Panel.Pointer = overlay.Panel.CellRect(archer.Cell).GetCenter(); await Shot("remake-keep"); overlay.Panel.Pointer = null; int first = Archers(); Run(300, () => Archers() >= 3); Run(40); Check(Archers() == Math.Max(3, first), $"The barracks makes three and no more ({first}, {Archers()})");
            b.StrikeForTest(b.Actors.First(a => a is { Team: 0, Alive: true, Structure: false } && a.Source.TemplateIndex == 1)); Run(150, () => Archers() >= 3); Check(Archers() == 3, "and a new one for the fallen");
            // 46
            var tree = Enumerable.Range(0, b.Map.Width * b.Map.Height).Select(k => new Vector2I(k % b.Map.Width, k / b.Map.Width)).Where(b.Harvestable).OrderBy(c => c.DistanceSquaredTo(home + new Vector2I(0, 14))).First(); var men = Enumerable.Range(0, 4).Select(k => b.SpawnForTest(10, home + new Vector2I(3 + k, 6), 0)).ToArray(); foreach (var foe in b.Actors.Where(a => a is { Team: not 0, Structure: false, Scenery: false })) foe.Health = 0; b.GatherTimber(men.Select(a => a.Id), tree); Run(10);
            Letter(Key.F6); Check(overlay.Alarm.On, "The alarm"); Run(120, () => men.All(a => a.Goal == null && (a.Cell - home).Length() < 10)); Check(men.All(a => a.Alive && (a.Cell - home).Length() < 10 && a.Goal == null), $"The workers stand at the castle ({string.Join(", ", men.Select(a => $"{a.Cell} {a.Health} {a.JobText}"))}, {home})"); await Shot("remake-alarm");
            Letter(Key.F6); Run(4); Check(!overlay.Alarm.On && men.All(a => a.LastJob is { Kind: WorkerJobKind.Timber }), $"and go back to the forest ({string.Join(", ", men.Select(a => a.JobText))})");
        }
        // 41: the discontent.
        async System.Threading.Tasks.Task UnrestChecks()
        {
            await Fresh(); Run(1); Check(overlay.Panel.Unrest() == null, $"All is well at first ({overlay.Panel.Unrest()})"); b.SetPlayerDiscontentForTest(6000); Run(1); var shown = overlay.Panel.Unrest();
            Check(shown is { Bad: true } && shown.Value.Title.Contains("60 %") && overlay.Journal.Entries.Any(e => e.Text == "Люди недовольны"), $"The badge tells of it ({shown})"); overlay.Panel.Pointer = overlay.Panel.UnrestRect.GetCenter(); await Shot("remake-unrest"); overlay.Panel.Pointer = null;
            for (int k = 0; k < 30; k++) b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(-10 + k % 10, 9 + k / 10), 0); b.SetPlayerDiscontentForTest(0); b.SetResources(b.Resources with { Third = 0 }); Run(16); Check(overlay.Panel.Unrest() is { Bad: true } poor && poor.Title.StartsWith("Не хватает на жалованье"), $"The wages are counted ahead ({overlay.Panel.Unrest()}, {b.NextTax})");
            // Wages not paid: a fifth of the threshold; the jump of the original is checked in TaxChecks.
            for (int k = 0; k < 600 && b.NextTax.Updates > 60; k++) Run(1); for (int k = 0; k < 40; k++) b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(-10 + k % 20, 9 + k / 20), 0);
            b.SetPlayerDiscontentForTest(1000); int now = 1000; for (int k = 0; k < 8 && now < 2000 && now > 0; k++) { b.SetResources(new(0, 0, 0, 0)); Run(1); now = b.PlayerDiscontent.Discontent; }
            Check(b.WageMood && now is >= 3000 and < 3400, $"Wages not paid (1000 -> {now}, {b.NextTax}, {b.WagesNow})");
        }
    }
}
