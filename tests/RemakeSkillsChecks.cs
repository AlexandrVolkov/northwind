using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>The skills of the troops of the remake (docs/remake.md, «Умения войск»): the lesson, the ranks, what each of the ten does, the save, the way to another map, the AI and the panel.</summary>
    private async System.Threading.Tasks.Task RemakeSkillsChecks()
    {
        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        await Frames(2); var director = RemakeDirector.Install(GetTree()); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game);
        await Frames(3); var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); game.SetProcess(false); Skirmish b = null!; int me = 0, he = 0; Vector2I at = default;
        var pins = new List<SkirmishActor>();
        void Step(int n = 1) { for (int k = 0; k < n; k++) { b.Advance(1 / b.Rules.TicksPerSecond); foreach (var a in pins) if (a.Alive) { a.Target = 0; a.Goal = null; a.Route.Clear(); a.Record[0x2d] = 0; a.Record[0x14] &= 0xb8; a.Record.AsSpan(0x1c, 4).Clear(); } } }
        void Run(double seconds) => Step((int)(seconds * 18.2));
        void Fresh(bool on = true, int level = 0, params SkillKind[] known)
        {
            SkirmishMain.ExtraRules = x => { RemakeDirector.Rules(x); x.Skills = on; x.PlayerStartBoost = 20; x.Fauna = false; x.AiLevel = level; }; pins.Clear(); game.Restart(); b = game.Battle; b.GrantPeople(60); me = b.Rules.PlayerSlot; he = b.Rules.EnemySlot;
            b.Diplomacy.Hostile[me] |= 1u << he; b.Diplomacy.Hostile[he] |= 1u << me; b.Diplomacy.Relations[me, he] = b.Diplomacy.Relations[he, me] = 1; at = Field(); foreach (var k in known) { b.TeachForTest(me, k); b.TeachForTest(he, k); }
        }
        Vector2I Field(int wide = 20, int high = 9)
        {
            var home = b.PlayerCastle.Cell;
            for (int r = 6; r < 70; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++)
            {
                if (Math.Max(Math.Abs(x), Math.Abs(y)) != r) continue; var c = home + new Vector2I(x, y);
                if (Enumerable.Range(-1, wide).All(k => Enumerable.Range(-high / 2, high).All(v => b.CanStand(b.Hero, c + new Vector2I(k, v)) && !b.InForestCell(c + new Vector2I(k, v))))) return c;
            }
            throw new InvalidOperationException("no field");
        }
        SkirmishActor Man(int unit, int x, int y = 0, int team = 0, int exp = 0) { var a = b.SpawnForTest(unit, at + new Vector2I(x, y), team); a.Record[0x16] = (byte)exp; return a; }
        SkirmishActor Strong(int unit, int x, int y = 0, int team = 0, int exp = 0) { var a = Man(unit, x, y, team, exp); Tough(a, 120); return a; }
        // A victim of many points.
        void Tough(SkirmishActor a, int health) { a.Template = System.Text.Json.JsonSerializer.Deserialize<TemplateEntry>(System.Text.Json.JsonSerializer.Serialize(a.Template))!; a.Template.InitialCondition = (byte)health; a.Parameters = (byte[])a.Parameters.Clone(); a.Parameters[0x45] = (byte)health; a.Health = health; }
        SkirmishActor Dummy(int x, int y = 0, int health = 120, int team = 1) { var a = Man(0, x, y, team); Tough(a, health); return Pin(a); }
        // A man who stays where he is and does nothing.
        SkirmishActor Pin(SkirmishActor a) { pins.Add(a); return a; }
        int First(SkirmishActor victim, double seconds) { int h = victim.Health; for (int k = 0; k < seconds * 18.2; k++) { Step(); if (victim.Health < h) return h - victim.Health; } return 0; }

        SkirmishActor Barracks()
        {
            for (int r = 4; r < 24; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++) { var c = b.PlayerCastle.Cell + new Vector2I(x, y); if (b.ProbeIndex(3, c).Status == ConstructionPlacementStatus.Clear && b.BuildBarracks(c) is { } house) { for (int k = 0; k < 600 && house.ConstructionRemaining > 0; k++) Run(1); Run(1); return house; } }
            throw new InvalidOperationException("no site");
        }
        // The rule and the lesson.
        Fresh(false, 0, SkillKind.Shields); var man = Man(0, 2); man.Health = 5; Run(2); Check(!b.SkillReady(man, SkillKind.Shields) && man.SkillLeft == 0 && b.UseSkill([man.Id], SkillKind.Shields) == 0, "Without the rule nobody has a skill"); Check(!new SkirmishRules().Skills, "The port has no skills");
        Fresh(); var barracks = Barracks(); var purse = b.Resources;
        Check(b.Learn(barracks, SkillKind.Shields) && purse.Third - b.Resources.Third == 150 && purse.First == b.Resources.First && !b.HasLearned(me, SkillKind.Shields) && !b.Learn(barracks, SkillKind.Volley), "The lesson is paid in gold, one at a time"); Check(b.CancelLesson(barracks) && b.Resources.Third == purse.Third && !b.CancelLesson(barracks) && b.Learn(barracks, SkillKind.Shields), "The gold comes back"); Run(29); Check(!b.HasLearned(me, SkillKind.Shields), "Not before half a minute"); Run(2); Check(b.HasLearned(me, SkillKind.Shields) && !b.HasLearned(he, SkillKind.Shields), "It is known");
        Check(!b.Learn(barracks, SkillKind.Shields) && !b.Learn(barracks, SkillKind.FieldRepair) && !b.Learn(barracks, SkillKind.Rage) && b.Learn(b.PlayerCastle, SkillKind.FieldRepair), "Once, in the right house, for men one can have"); Run(31);
        var data = SkirmishSave.Capture(b, "skills"); var again = SkirmishMain.RestoreSkirmish(data); Check(again.HasLearned(me, SkillKind.Shields) && again.HasLearned(me, SkillKind.FieldRepair) && !again.HasLearned(me, SkillKind.Volley), "The save repeats the lessons"); again.Dispose();
        man = Man(0, 2); Check(Skirmish.SkillRank(man) == 1, "Rank 1"); man.Record[0x16] = 40; Check(Skirmish.SkillRank(man) == 2, "Rank 2"); man.Record[0x16] = 80; Check(Skirmish.SkillRank(man) == 3, "Rank 3");

        // 83, the shields.
        Fresh(true, 0, SkillKind.Shields); man = Man(0, 2); Check(b.UseSkill([man.Id], SkillKind.Shields) == 1 && b.UseSkill([man.Id], SkillKind.Shields) == 0, "The shields close by order, once"); Run(7.5); Check(man.SkillLeft > 0, "They hold"); Run(1); Check(man.SkillLeft == 0 && man.SkillWait is > 18 and <= 20, $"8 s, then 20 s ({man.SkillWait:0.0})"); Run(20); Check(b.SkillReady(man, SkillKind.Shields), "Ready again");
        var foe = Man(0, 3, 0, 1); Tough(foe, 120); Tough(man, 100); man.Health = 60; b.SetSkillAuto([man.Id], SkillKind.Shields, true); b.Attack([man.Id], foe.Id); Run(1); Check(man.SkillLeft == 0, "Not above a half"); man.Health = 50; Run(1); Check(man.SkillLeft > 0, "By themselves at a half");
        (int Dealt, int Taken) Duel(bool shields)
        {
            int dealt = 0, taken = 0; for (byte seed = 0; seed < 6; seed++)
            {
                Fresh(true, 0, SkillKind.Shields); b.SeedForTest((byte)(seed * 41), seed); var x = Man(0, 3); var y = Man(0, 4, 0, 1); Tough(x, 120); Tough(y, 120); x.SkillByOrder = y.SkillByOrder = true; b.Attack([x.Id], y.Id); y.Target = x.Id;
                for (int k = 0; k < 12 * 18; k++) { if (shields) x.SkillLeft = 5; Step(); } dealt += 120 - y.Health; taken += 120 - x.Health;
            }
            return (dealt, taken);
        }
        var plain = Duel(false); var closed = Duel(true); GD.Print($"Shields: dealt and taken {plain} without, {closed} with"); Check(closed.Dealt < plain.Dealt * .88 && closed.Dealt > plain.Dealt * .6 && closed.Taken < plain.Taken * .72 && closed.Taken > plain.Taken * .25, "A quarter less harm done, a half less taken");

        Fresh(true, 0, SkillKind.Shields); var loyal = Man(0, 3, 0, 1); var bribed = Man(0, 6, 0, 1); bribed.Turncoat = true; loyal.Health = bribed.Health = 4; loyal.Target = bribed.Target = b.Hero.Id; Run(1); Check(loyal.SkillLeft > 0 && bribed.SkillLeft == 0, "A bribed man lies low");
        // 84, the volley.
        foreach (var (exp, count, pause) in new[] { (0, 3, 20), (40, 4, 17), (80, 5, 15) })
        {
            Fresh(true, 0, SkillKind.Volley); var bow = Man(1, 2, 0, 0, exp); var mark = Dummy(6); b.Attack([bow.Id], mark.Id); var seen = new HashSet<byte[]>(); for (int k = 0; k < 8 * 18 && bow.SkillWait <= 0; k++) Step(); double wait = bow.SkillWait; int left = bow.VolleyLeft;
            for (int k = 0; k < 24; k++) { Step(); foreach (var s in b.Stones) if (s[0] == 2) seen.Add(s); } Check(left == count - 1 && bow.VolleyLeft == 0 && Math.Abs(wait - pause) < .2 && seen.Count >= count - 1, $"A volley of {count} ({left}, {wait:0.0}, {seen.Count} more seen)");
        }
        // 85, the ambush.
        Fresh(true, 0, SkillKind.Ambush); Vector2I wood = default; bool Wooded(Vector2I c) => b.InForestCell(c) && b.CanStand(b.Hero, c);
        for (int r = 4; r < 90 && wood == default; r++) for (int y = -r; y <= r && wood == default; y++) for (int x = -r; x <= r; x++) { var c = b.PlayerCastle.Cell + new Vector2I(x, y); if (Math.Max(Math.Abs(x), Math.Abs(y)) == r && Wooded(c) && Enumerable.Range(1, 4).All(k => b.CanStand(b.Hero, c + new Vector2I(k, 0)))) { wood = c; break; } }
        Check(wood != default, "A forest beside a field"); int one = 0, two = 0;
        for (byte seed = 0; seed < 8; seed++)
        {
            Fresh(true, 0, SkillKind.Ambush); at = wood; b.SeedForTest((byte)(seed * 30), seed); var bow = Man(1, 0, 0, 0, 80); var mark = Dummy(4); b.Attack([bow.Id], mark.Id); int a1 = First(mark, 6), a2 = First(mark, 6); if (bow.Cell == wood) { one = Math.Max(one, a1); two = Math.Max(two, a2); }
        }
        GD.Print($"Ambush: first {one}, second {two}"); Check(two > 0 && one >= two * 2.5, "Three times, only the first");

        // 86, the heavy blow.
        foreach (var (exp, times, pause) in new[] { (0, 1.5, 10), (40, 2, 8), (80, 3, 5) })
        {
            Fresh(true, 0, SkillKind.HeavyBlow); var knight = Strong(18, 2, 0, 0, exp); var mark = Dummy(3); mark.Parameters[0x44] = 4; b.Attack([knight.Id], mark.Id); int lost = First(mark, 8); double wait = knight.SkillWait;
            Check(lost >= 5 * times && lost <= 7 * times + .5 && Math.Abs(wait - pause) < .2, $"×{times} through the armour, {pause} s ({lost}, {wait:0.0})"); int next = First(mark, 3); Check(next < lost, $"The next one is plain ({next})");
        }
        Fresh(true, 0, SkillKind.HeavyBlow); var kn = Strong(18, 2); var post = Dummy(3); b.SetSkillAuto([kn.Id], SkillKind.HeavyBlow, false); b.Attack([kn.Id], post.Id); First(post, 6); Check(kn.SkillWait == 0, "Not by himself when told so"); Check(b.UseSkill([kn.Id], SkillKind.HeavyBlow) == 1 && kn.SkillAsked, "Ordered"); First(post, 6); Check(kn is { SkillAsked: false, SkillWait: > 0 }, "and used");

        // 87, the charge.
        int Ride(int from, int exp) { Fresh(true, 0, SkillKind.Charge); var rider = Strong(21, 0, 0, 0, exp); var mark = Dummy(from + 1); Run(3); b.Attack([rider.Id], mark.Id); int lost = First(mark, 14); return lost; }
        int walk = Ride(3, 0), run = Ride(9, 0), old = Ride(5, 80); GD.Print($"Charge: {walk} after two cells, {run} after eight, veteran {old} after four"); Check(run >= walk * 2 && old >= walk * 2 && walk > 0, "Three times after a run");

        // 88, the burning ground.
        Fresh(true, 0, SkillKind.BurningGround); var torch = Man(17, 2); var fireAt = at + new Vector2I(10, 0); var inside = Pin(Man(0, 10, 0, 1)); var mine = Pin(Man(0, 10, 1)); Check(b.UseSkill([torch.Id], SkillKind.BurningGround, fireAt) == 1 && torch.SkillPoint == fireAt, "He goes to throw");
        for (int k = 0; k < 12 * 18 && !b.Burns(fireAt); k++) Step(); Check(b.Burns(fireAt) && b.Burns(fireAt + Vector2I.One) && !b.Burns(fireAt + new Vector2I(2, 0)) && torch.SkillWait is > 15 and <= 20, $"Nine cells burn ({torch.SkillWait:0.0})");
        var outer = Man(0, 13, 0, 1); var friend = Man(0, 13, 2); Check(b.StepAdmission(outer, fireAt + Vector2I.Right) == 0xff && b.StepAdmission(friend, fireAt + Vector2I.One) != 0xff && b.StepAdmission(inside, fireAt + Vector2I.Right) != 0xff, "No enemy steps into the fire, but whoever stands in it may leave"); outer.Health = friend.Health = 0;
        int h1 = inside.Health, h2 = mine.Health; if (drawn) { game.FocusWorld((Vector2)fireAt * 32); await RemakeShot("remake-skill-fire"); }
        var enemy = Man(0, 14, 0, 1); b.Stop([mine.Id]); var path = new HashSet<Vector2I>(); enemy.Target = 0; Run(4); Check(h1 - inside.Health >= 3 && h2 - mine.Health >= 3, $"It burns friend and foe ({h1 - inside.Health}, {h2 - mine.Health})");
        data = SkirmishSave.Capture(b, "", image: true); again = SkirmishMain.RestoreSkirmish(data); Check(again.Burns(fireAt), "The image of the world keeps the fire"); for (int k = 0; k < 90; k++) again.Advance(1 / again.Rules.TicksPerSecond); Check(!again.Burns(fireAt), "and it goes out there"); again.Dispose();
        Run(4); Check(!b.Burns(fireAt), "Six seconds, no more"); Check(b.UseSkill([torch.Id], SkillKind.BurningGround, fireAt) == 0 || torch.SkillWait == 0, "Twenty seconds of rest");

        // 89, the grapeshot.
        (int Men, int House) Stone(bool known, int exp)
        {
            int men = 0, house = 0; for (byte seed = 0; seed < 4; seed++)
            {
                Fresh(true, 0, known ? [SkillKind.Grapeshot] : []); b.SeedForTest((byte)(seed * 50), seed); var gun = Strong(16, 1, 0, 0, exp); var crowd = Enumerable.Range(0, 25).Select(k => Dummy(6 + k % 5, k / 5 - 2, 60)).ToArray(); b.Attack([gun.Id], crowd[12].Id); int was = crowd.Sum(c => c.Health); Run(5); men += was - crowd.Sum(c => c.Health);
                Fresh(true, 0, known ? [SkillKind.Grapeshot] : []); b.SeedForTest((byte)(seed * 50), seed); gun = Strong(16, 1, 0, 0, exp); var tower = Man(3, 9, 0, 1); Run(1); tower.Parameters = (byte[])tower.Parameters.Clone(); tower.Parameters[0x44] = 0; if (known) b.UseSkill([gun.Id], SkillKind.Grapeshot); b.Attack([gun.Id], tower.Id); bool Flies() => b.Stones.Any(s => s[0] == OriginalCatapultRules.Stone); for (int k = 0; k < 120 && !Flies(); k++) Step(); int full = tower.Health; for (int k = 0; k < 120 && Flies(); k++) Step(); house += full - tower.Health;
            }
            return (men, house);
        }
        var stone = Stone(false, 0); var small = Stone(true, 0); var large = Stone(true, 80); GD.Print($"Grapeshot, men and house: plain {stone}, rank 1 {small}, rank 3 {large}"); Check(small.Men > stone.Men * 2 && large.Men > small.Men * 1.4 && Math.Max(small.House, large.House) < stone.House / 2, "Strong against a crowd, weak against walls");

        // 90, the piercing bolt.
        int Row(bool known, int exp) { Fresh(true, 0, known ? [SkillKind.PiercingBolt] : []); var gun = Man(26, 1, 0, 0, exp); var row = Enumerable.Range(0, 5).Select(k => Dummy(6 + 2 * k, 0, 100)).ToArray(); b.Attack([gun.Id], row[0].Id); First(row[0], 12); Step(2); GD.Print($"PROBE bolt {known} {exp}: {string.Join(" ", row.Select(d => d.Health))} wait {gun.SkillWait:0.0} cells {string.Join(" ", row.Select(d => d.Cell - at))} gun {gun.Cell - at}"); return row.Count(d => d.Health < 100); }
        int bare = Row(false, 0), r1 = Row(true, 0), r2 = Row(true, 40), r3 = Row(true, 80); Check((bare, r1, r2, r3) == (1, 2, 3, 4), $"One, two, three, four in a row ({bare}, {r1}, {r2}, {r3})");

        // 91, the repair in the field.
        Fresh(true, 0, SkillKind.FieldRepair); var hand = Man(10, 1); var engine = Strong(16, 8); engine.Health = engine.MaxHealth - 4; purse = b.Resources; int broken = engine.Health; Check(b.UseSkill([hand.Id], SkillKind.FieldRepair, default, engine.Id) == 1 && hand.Mending == engine.Id, "The worker goes to the machine");
        Run(4); Check(!Foreman.Idle(hand), "He has a job"); Run(21); Check(engine.Health == engine.MaxHealth && hand.Mending == 0, $"Mended ({broken} → {engine.Health} of {engine.MaxHealth})"); engine.Health -= 3; b.UseSkill([hand.Id], SkillKind.FieldRepair, default, engine.Id); b.Move([hand.Id], at); Check(hand.Mending == 0, "Another order ends it"); Check(b.UseSkill([hand.Id], SkillKind.FieldRepair, default, b.Hero.Id) == 0, "Only machines");

        // 92, the rage.
        Fresh(true, 0, SkillKind.Rage); int Blows(bool rage) { Fresh(true, 0, rage ? [SkillKind.Rage] : []); var moor = b.SpawnForTest(5, at + new Vector2I(3, 0), 1, "ARMY__01.DAT"); moor.Record[0x16] = 80; Tough(moor, 100); moor.Health = 50; var mark = Dummy(4, 0, 120, 0); moor.Target = mark.Id; Step(4); int was = mark.Health, n = 0; for (int k = 0; k < 85; k++) { Step(); if (mark.Health < was) n++; was = mark.Health; mark.Health = was = 120; } if (rage) Check(moor is { SkillSpent: true }, "The rage has come"); return n; }
        int calm = Blows(false), mad = Blows(true); GD.Print($"Rage: {calm} blows in 4.7 s, {mad} in the rage"); Check(mad >= calm * 1.5 && calm > 0, "More blows"); Check(b.RageSeconds == 8, "Eight seconds");

        // The AI: it learns with gold to spare, one skill on the first map and more later, and its men use them.
        int Learned(int level)
        {
            Fresh(true, level); for (int k = 0; k < 6; k++) { Man(0, 3 + k % 3, k / 3, 1); Man(1, 7 + k % 3, k / 3, 1); } if (!b.Actors.Any(a => a.Record[3] == he && a.Alive && Skirmish.Teaches(a, SkillKind.Shields))) { var c = b.Actors.First(a => a.Record[3] == he && a.Hero || a.Record[3] == he).Cell; b.SpawnForTest(3, at + new Vector2I(14, 0), 1); }
            for (int k = 0; k < 170; k++) { b.GiveAiForTest(he, 5000); Run(1); } return Enumerable.Range(0, Skirmish.SkillKinds).Count(k => b.HasLearned(he, (SkillKind)k));
        }
        int weak = Learned(1), strong = Learned(9), none = Learned(0); GD.Print($"AI: learned {weak} on level 1, {strong} on level 9, {none} without the strong AI"); Check(weak == 1 && strong > weak && none == 0, "The AI learns by its level");

        // The panel: the row, the keys, the right button, the click after the fire and the repair, the lessons.
        var panel = overlay.Panel; var commands = panel.Commands; Fresh(true, 0, SkillKind.Shields, SkillKind.Volley, SkillKind.Ambush, SkillKind.BurningGround, SkillKind.FieldRepair, SkillKind.HeavyBlow); var squad = new[] { Man(0, 2), Man(1, 3), Man(18, 4, 0, 0, 50), Man(21, 5), Man(17, 6) }; Run(1); foreach (var a in squad) a.Target = 0;
        ControlGroups.SelectUnits(game, [.. squad.Select(a => a.Id)]); var row = commands.Skills(); Check(row.Select(s => s.Kind).SequenceEqual([SkillKind.Shields, SkillKind.Volley, SkillKind.Ambush, SkillKind.HeavyBlow, SkillKind.Charge, SkillKind.BurningGround]), "A button for every skill of the squad");
        var keys = row.Where(s => s.Key != "").Select(s => s.Key).Concat(commands.Card().Select(c => c.Key)).Where(k => k != "").ToList(); Check(keys.Distinct().Count() == keys.Count && string.Join("", row.Select(s => s.Key)) == "QDXZ", $"Letters of their own ({string.Join(" ", row.Select(s => s.Key))})");
        Check(!row[4].Known && row.Where(s => s.Kind != SkillKind.Charge).All(s => s.Known) && row[0].Auto, "The charge is not learned"); Check(commands.PressKey("Q", false) && squad[0].SkillLeft > 0, "Q closes the shields"); panel.Press(panel.SkillRect(1).GetCenter(), MouseButton.Right); Check(squad[1].SkillByOrder && !commands.Skills()[1].Auto, "The right button takes the volley back"); panel.Press(panel.SkillRect(1).GetCenter(), MouseButton.Left); Check(squad[1].SkillAsked, "The left one orders it");
        squad[2].SkillWait = 5; squad[4].SkillWait = 0; Check(panel.Covers(panel.ToScreen(panel.SkillRect(5).GetCenter())), "The row belongs to the panel"); game.FocusWorld((Vector2)(at + new Vector2I(4, 0)) * 32); foreach (int k in new[] { 1, 3 }) { panel.Pointer = panel.SkillRect(k).GetCenter(); await RemakeShot($"remake-skills-row{k}"); } panel.Pointer = null;
        Check(commands.PressKey("Z", false) && commands.Aiming == SkillKind.BurningGround && overlay.OrderAt(squad[4].Position, MouseButton.Right) && commands.Aiming == null && squad[4].SkillPoint == null, "The right button drops the tool");
        commands.PressKey("Z", false); var goal = at + new Vector2I(9, 0); Check(overlay.OrderAt((Vector2)goal * 32 + Vector2.One * 16, MouseButton.Left) && squad[4].SkillPoint == goal && commands.Aiming == null, "The click gives the place"); Run(6); Check(b.Burns(goal), "It burns there");
        hand = Man(10, 1); engine = Man(16, 2, 3); engine.Health -= 2; game.SelectOne(hand.Id); Check(commands.Skills() is [{ Kind: SkillKind.FieldRepair, Key: not "" } mend] && commands.PressSkill(mend) && overlay.OrderAt(hand.Position + new Vector2(0, -200), MouseButton.Left) && hand.Mending == 0 && commands.Aiming != null, "Not a machine: the tool stays");
        Check(overlay.OrderAt(engine.Position, MouseButton.Left) && hand.Mending == engine.Id, "The machine is mended");
        barracks = Barracks(); game.SelectOne(barracks.Id); var way = commands.Card().Find(c => c.Page == 2); Check(way is { Enabled: true, Cell: not 8 } && commands.Press(way), "The way to the lessons"); var page = commands.Card(); Check(page.Count(c => c.Lesson != null) == 5 && page.Select(c => c.Cell).Distinct().Count() == page.Count, $"The lessons of the barracks ({string.Join(", ", page.Select(c => c.Label))})");
        Check(page.Find(c => c.Lesson == SkillKind.Shields) is { Enabled: false, Why: "Изучено" }, "A learned one is dark"); panel.Pointer = panel.CellRect(1).GetCenter(); await RemakeShot("remake-skills-lessons"); panel.Pointer = null; commands.PressKey("Z", false); Check(commands.Card().TrueForAll(c => c.Lesson == null), "Back");
        Fresh(); barracks = Barracks(); game.SelectOne(barracks.Id); commands.Press(commands.Card().Find(c => c.Page == 2)!); Check(commands.PressKey("Q", false) && Skirmish.LessonOf(barracks) == SkillKind.Shields, "Q learns"); Run(12); panel.Pointer = panel.CellRect(0).GetCenter(); await RemakeShot("remake-skills-learning"); panel.Pointer = null; Check(commands.PressKey("Q", false) && Skirmish.LessonOf(barracks) == null, "and breaks it off");
        Check(new RemakeCommands(game, overlay.Producers).Card().Count > 0, "A card without a page");

        // The skill of the leader (75).
        void Lead(int exp) { Fresh(); b.TakeGiftsInOrder(); b.Hero.Record[0x16] = (byte)exp; b.Hero.Health = b.Hero.MaxHealth; }
        Vector2I Near(int k) { var c = b.Hero.Cell; return (from r in Enumerable.Range(1, 7) from y in Enumerable.Range(-r, 2 * r + 1) from x in Enumerable.Range(-r, 2 * r + 1) where Math.Max(Math.Abs(x), Math.Abs(y)) == r let to = c + new Vector2I(x, y) where b.CanStand(b.Hero, to) && !b.Actors.Any(a => a.Alive && a.Cell == to) select to).ElementAt(k); }
        SkirmishActor Mate(int unit) { var a = b.SpawnForTest(unit, Near(0), 0); return a; }
        int[] Ranks() => [.. Skirmish.Gifts.Select(b.GiftRank)]; Check(!new SkirmishRules().HeroSkills, "The port knows nothing of it");
        foreach (var (exp, ranks) in new (int, int[])[] { (19, [0, 0, 0]), (20, [1, 0, 0]), (40, [2, 1, 0]), (80, [3, 2, 1]), (100, [3, 3, 2]), (120, [3, 3, 3]) }) { Lead(exp); Check(Ranks().SequenceEqual(ranks), $"At {exp} of experience ({string.Join(", ", Ranks())})"); }
        Lead(20); b.TakeGift((byte)(SkillKind.March + 1)); Check(Ranks() is [1, 1, 0], "What was chosen before stays"); Lead(50); b.Hero.Record[0x16] = 50; game.SelectOne(b.Hero.Id); var row3 = commands.Skills(); Check(row3.Count(c => Skirmish.IsGift(c.Kind)) == 3 && row3.Count(c => c.Known) == 2 && row3.Select(c => c.Key).Distinct().Count() == row3.Count, $"Three buttons, the third dark ({string.Join(", ", row3.Select(c => c.Key))})");
        game.FocusWorld(b.Hero.Position); await Frames(2); panel.Pointer = panel.SkillRect(2).GetCenter(); await RemakeShot("remake-gift-choice"); panel.Pointer = null; var leader = b.Hero;
        Check(b.UseSkill([leader.Id], SkillKind.Inspire) == 1 && b.UseSkill([leader.Id], SkillKind.March) == 1 && b.UseSkill([leader.Id], SkillKind.March) == 0 && b.GiftLeft(SkillKind.Inspire) == 16 && b.GiftLeft(SkillKind.March) == 20, "Two at once, each with its own time"); Run(18); Check(b.GiftLeft(SkillKind.Inspire) == 0 && b.GiftWait(SkillKind.Inspire) > 60 && b.GiftLeft(SkillKind.March) > 0, "The first has ended");
        data = SkirmishSave.Capture(b, "gift", image: true); again = SkirmishMain.RestoreSkirmish(data); Check(again.GiftsInOrder && again.GiftWait(SkillKind.Inspire) == b.GiftWait(SkillKind.Inspire), "The save keeps the times"); again.Dispose(); Lead(80); leader = b.Hero; game.SelectOne(leader.Id);
        var weak1 = Mate(18); Check(b.UseSkill([leader.Id], SkillKind.Raise) == 0 && b.GiftWait(SkillKind.Raise) == 0, "Nobody is hurt: it is not spent"); weak1.Health = 1; int due = 1 + Math.Max(1, weak1.MaxHealth * 25 / 100); Check(commands.PressSkill(commands.Skills().Find(c => c.Kind == SkillKind.Raise)!) && weak1.Health == due && b.GiftWait(SkillKind.Raise) is > 100 and <= 120, $"A quarter of the health ({weak1.Health}, {b.GiftWait(SkillKind.Raise):0})"); Check(b.UseSkill([leader.Id], SkillKind.Raise) == 0, "The pause"); Run(60); Check(b.GiftWait(SkillKind.Raise) is > 50 and < 70, $"It runs out ({b.GiftWait(SkillKind.Raise):0})");
        Fresh(); b.TakeGift((byte)(SkillKind.Raise + 1)); data = SkirmishSave.Capture(b, "gift"); again = SkirmishMain.RestoreSkirmish(data); Check(again.Gift == SkillKind.Raise, "The save keeps the choice"); again.Dispose();
        int Far1(bool swift) { Lead(100); var man = Mate(0); var from = man.Position; if (swift) Check(b.UseSkill([b.Hero.Id], SkillKind.March) == 1 && b.GiftLeft(SkillKind.March) == 40, "40 s on the third rank"); var goal = at; b.Move([man.Id], goal); float gone = 0; var last = man.Position; for (int k = 0; k < 60; k++) { Step(); gone += last.DistanceTo(man.Position); last = man.Position; } return (int)gone; }
        int slow = Far1(false), quick = Far1(true); GD.Print($"March: {slow} and {quick}"); Check(slow > 60 && quick >= slow * 1.3 && quick <= slow * 1.7, $"Half as fast again ({slow}, {quick})");
        int Struck(bool brave) { Lead(80); var c = Enumerable.Range(0, 60).Select(Near).First(x => b.CanStand(b.Hero, x + Vector2I.Right) && !b.Actors.Any(a => a.Alive && a.Cell == x + Vector2I.Right)); var man = b.SpawnForTest(0, c, 0); Tough(man, 120); var mark = b.SpawnForTest(0, c + Vector2I.Right, 1); Tough(mark, 120); Pin(mark); pins.AddRange(b.Actors.Where(a => a.Team == 0 && !a.Structure && a != man)); man.Target = mark.Id; Step(20); if (brave) Check(b.UseSkill([b.Hero.Id], SkillKind.Inspire) == 1, "He calls"); int n = 0, was = mark.Health; for (int k = 0; k < 300; k++) { Step(); if (mark.Health < was) n++; mark.Health = was = 120; man.Target = mark.Id; } return n; }
        int usual = Struck(false), keen = Struck(true); GD.Print($"Inspire: {usual} and {keen}"); Check(usual > 2 && keen >= usual * 1.25 && keen <= usual * 1.8, $"More blows ({usual}, {keen})");
        Lead(20); b.TakeGift((byte)(SkillKind.March + 1)); int first = MapAssets.Current; Check(game.TravelTo(2) && game.Battle.Gift == SkillKind.March, "The skill goes with him"); Check(game.TravelTo(first) && game.Battle.Gift == SkillKind.March, "and back"); MapAssets.Current = first;

        // To the next map and back.
        Fresh(); b.TeachForTest(me, SkillKind.Volley); int start = MapAssets.Current; Check(game.TravelTo(2) && game.Battle.HasLearned(game.Battle.Rules.PlayerSlot, SkillKind.Volley), "The skills go to the next map"); game.Battle.TeachForTest(game.Battle.Rules.PlayerSlot, SkillKind.Charge);
        Check(game.TravelTo(start) && game.Battle.HasLearned(me, SkillKind.Charge) && game.Battle.HasLearned(me, SkillKind.Volley), "and come back with more"); MapAssets.Current = start;
        director.QueueFree(); game.QueueFree(); await Frames(1); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
}
