using System.Buffers.Binary;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The right button (LE:1 4C46): every row of tests/fixtures/player-clicks.json (Unicorn) as a click in the scene (<see cref="SkirmishMain.IssueOrder"/>), then a soldier and a squad at an enemy building and a worker at a foreign mine.</summary>
    private async Task PlayerClickChecks()
    {
        using var doc = JsonDocument.Parse(System.IO.File.ReadAllText(ProjectSettings.GlobalizePath("res://tests/fixtures/player-clicks.json")));
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var b = scene.Battle; b.AiEnabled = false; byte me = (byte)b.Rules.PlayerSlot, foeSlot = (byte)b.Rules.EnemySlot;
        if (scene.ShowFog) scene._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.F4, Pressed = true });
        uint U32(byte[] r, int at) => BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(at));
        var peace = (byte[,])b.Diplomacy.Relations.Clone(); var mail = (DiplomacyMessage[,])b.Diplomacy.Queue.Clone(); uint warned = 0;
        void War(bool on) { Array.Copy(peace, b.Diplomacy.Relations, peace.Length); Array.Copy(mail, b.Diplomacy.Queue, mail.Length); if (on) { b.Diplomacy.Hostile[me] |= 1u << foeSlot; b.Diplomacy.Hostile[foeSlot] |= 1u << me; } else { b.Diplomacy.Hostile[me] &= ~(1u << foeSlot); b.Diplomacy.Hostile[foeSlot] &= ~(1u << me); } }
        // clear squares of 5 × 5 cells for the objects
        var clear = (from y in Enumerable.Range(3, b.Map.Height - 6) from x in Enumerable.Range(3, b.Map.Width - 6) let c = new Vector2I(x, y)
                     where Enumerable.Range(0, 25).All(k => b.CanStand(b.Hero, c + new Vector2I(k % 5 - 2, k / 5 - 2)) && !b.InForestCell(c + new Vector2I(k % 5 - 2, k / 5 - 2)))
                     orderby (c - b.PlayerCastle.Cell).LengthSquared() select c).ToList();
        var used = new List<Vector2I>(); Vector2I Place() { var c = clear.First(p => used.All(u => Math.Max(Math.Abs(u.X - p.X), Math.Abs(u.Y - p.Y)) > 5)); used.Add(c); return c; }
        SkirmishActor Put(int template, int team) => b.SpawnForTest(template, Place(), team);
        b.Rules.TestMode = true; b.Advance(1 / b.Rules.TicksPerSecond); b.Rules.TestMode = false;   // the stores for the buildings
        var units = new Dictionary<string, SkirmishActor>
        {
            ["воин"] = Put(21, 0), ["рабочий (дровосек/пустой)"] = Put(10, 0), ["носильщик"] = Put(11, 0), ["осадная машина"] = Put(16, 0), ["отряд с захватом (слот 3=6)"] = Put(0, 0), ["здание (нет приказов карты)"] = b.PlayerCastle,
        };
        units["рабочий (дровосек/пустой)"].Record[0x0f] = 0x3f; units["носильщик"].Record[0x0f] = 0x13; units["осадная машина"].Record[0x31] = 0; units["носильщик"].Record[0x31] = 3;
        SkirmishActor Build(Func<Vector2I, ConstructionPlacement> probe, Func<Vector2I, SkirmishActor?> build)
        {
            var site = (from y in Enumerable.Range(1, b.Map.Height - 2) from x in Enumerable.Range(1, b.Map.Width - 2) let c = new Vector2I(x, y) where used.All(u => (u - c).LengthSquared() > 50) && (c - b.Hero.Cell).LengthSquared() > 200 && probe(c).Status == ConstructionPlacementStatus.Clear && (build != b.BuildMine || b.MineDepositAt(c).Remaining > 1000) orderby (c - b.PlayerCastle.Cell).LengthSquared() select c).First();
            used.Add(site); return build(site) ?? throw new InvalidOperationException("No building");
        }
        var own = Put(21, 0); var foe = Put(21, 1); var mill = Build(b.ProbeMill, b.BuildMill); var mine = Build(b.ProbeMine, b.BuildMine);   // one of each, handed over and back
        foreach (var o in new[] { own, foe, mill, mine }) { o.Record[0x20] = 0xff; o.Record[0x19] = Math.Max(o.Record[0x19], (byte)40); }
        var tree = (from y in Enumerable.Range(2, b.Map.Height - 4) from x in Enumerable.Range(2, b.Map.Width - 4) let c = new Vector2I(x, y) where b.Harvestable(c) && scene.Pick((Vector2)(c * 32) + Vector2.One * 16) == null select c).First();
        var empty = (Vector2)(Place() * 32) + Vector2.One * 16;
        var targets = new Dictionary<string, (SkirmishActor? Object, bool War, byte Class)>
        {
            ["пустая земля"] = (null, true, 0), ["лес (D101=1)"] = (null, true, 0), ["вражеский юнит"] = (foe, true, 3), ["мирный чужой юнит"] = (foe, false, 2), ["свой юнит"] = (own, true, 1), ["своя лесопилка"] = (mill, true, 0x11),
            ["вражеская лесопилка"] = (mill, true, 0x13), ["мирная лесопилка"] = (mill, false, 0x12), ["своя шахта"] = (mine, true, 0x11), ["шахта (мирная)"] = (mine, false, 0x12), ["шахта (вражеская)"] = (mine, true, 0x13),
        };
        int rows = 0;
        foreach (var row in doc.RootElement.GetProperty("right_click_4c46").EnumerateArray())
        {
            string who = row.GetProperty("selected").GetString()!, what = row.GetProperty("target").GetString()!, branch = row.GetProperty("branch").GetString()!; byte order = Convert.ToByte(row.GetProperty("order").GetString(), 16);
            var unit = units[who]; var (target, war, cls) = targets[what]; War(war);
            if (target is { Structure: true } && (target.Record[3] == me) != (cls == 0x11)) { Check(b.HandOver(target, cls == 0x11 ? me : foeSlot), "D1BA hands the building over"); target.Record[0x20] = 0xff; }
            var at = target?.Position ?? (what.StartsWith("лес") ? (Vector2)(tree * 32) + Vector2.One * 16 : empty);
            Check(target == null ? scene.Pick(at) == null : scene.Pick(at) == target && b.PlayerObjectClass(target) == cls, $"{what}: under the pointer with the class {cls:X2} ({(target == null ? 0 : b.PlayerObjectClass(target)):X2}, {scene.Pick(at)?.Source.TemplateName})");
            unit.Record[0x14] = unit.Record[0x15] = 0; BinaryPrimitives.WriteUInt32LittleEndian(unit.Record.AsSpan(0x1c), 0); unit.Target = 0;
            foreach (var p in scene.GetChildren().OfType<AudioStreamPlayer>()) if (p.Bus == "Master") p.Stop();   // 1414D: the clicks before must not hold this one back
            var heard = new List<int>(); scene.InterfaceSoundStarted = heard.Add; scene.SelectOne(unit.Id); scene.IssueOrder(at); scene.InterfaceSoundStarted = null;
            bool sounds = branch != "4B02" && !(branch == "52A6" && (cls & 3) == 2);
            Check(heard.SequenceEqual(sounds ? [4] : Array.Empty<int>()), $"{who} → {what}: {branch} asks A4A9 for {(sounds ? "4" : "nothing")} ({string.Join(' ', heard)})");
            bool peaceful = (cls & 3) == 2;
            if (branch == "4E40" && peaceful && warned != target!.Id) { warned = target.Id; Check((unit.Record[0x14] & 0x78) == 0 && !b.Diplomacy.AtWar(me, foeSlot), $"{who} → {what}: 4F04 asks for the war first ({unit.Record[0x14]:X2})"); scene.IssueOrder(at); }
            byte wants = branch == "4B02" || branch == "52A6" && peaceful ? (byte)0 : branch == "4E40" && target!.Team == 0 ? (byte)0x48 : order;   // ADAPTER: the player's own are not struck, the click is a walk
            uint goal = wants is 0 or 0x48 or 0x58 && branch != "52A6" ? 0 : target!.Id; if (wants == 0) goal = 0;
            Check((unit.Record[0x14] & 0x78) == wants && (wants is 0x48 || branch == "50F4" || U32(unit.Record, 0x1c) == goal),
                $"{who} → {what}: {branch} gives {wants:X2} with +1C = {goal:X} (+14 = {unit.Record[0x14]:X2}, +1C = {U32(unit.Record, 0x1c):X})");
            rows++;
        }
        Check(rows == 66, $"The whole matrix ({rows})");

        // The panel: «Атаковать» (4E40) strikes an army of any owner, «Обслуживать шахту» (53D3) takes any mine.
        War(true); int third = Enumerable.Range(0, b.ParticipantCount).First(k => b.TeamOfSlot(k) > 1); var stranger = Put(21, 1); Check(b.HandOver(stranger, (byte)third) && stranger.Team > 1, $"An object of the participant {third}, neither the player nor the enemy of the scenario"); stranger.Record[0x20] = 0xff; b.Diplomacy.Hostile[me] |= 1u << third;
        void Panel(SkirmishActor unit, int slot, SkirmishActor target)
        {
            unit.Record[0x14] = unit.Record[0x15] = 0; scene.SelectOne(unit.Id); scene.OrderSlot(unit, scene.Hud.Commands()[slot]!);
            var at = scene.GetViewport().GetCanvasTransform() * target.Position;
            scene._UnhandledInput(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = at });
        }
        scene.FocusWorld(stranger.Position); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); Panel(units["воин"], 2, stranger);
        Check(scene.PendingOrder == 0 && (units["воин"].Record[0x14] & 0x78) == 0x50 && U32(units["воин"].Record, 0x1c) == stranger.Id, $"«Атаковать» takes an object of the participant {third} ({units["воин"].Record[0x14]:X2}, mode {scene.PendingOrder})");
        var worker = units["рабочий (дровосек/пустой)"]; var foreign = mine; Check(mine.Record[3] == foeSlot, "The mine is the enemy's"); scene.FocusWorld(foreign.Position); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); Panel(worker, 4, foreign);
        Check(scene.PendingOrder == 0 && (worker.Record[0x14] & 0x78) == 0x60 && U32(worker.Record, 0x1c) == foreign.Id, $"«Обслуживать шахту» takes the mine of the enemy ({worker.Record[0x14]:X2}, mode {scene.PendingOrder})");
        Check(worker.LastJob == null, "The flow adapter does not send him there again");

        MinimapOrderChecks(scene, units["воин"], worker, units["здание (нет приказов карты)"], stranger, tree);
        War(true);

        // What the clicks lead to. One soldier and a squad take the lumbermill of the enemy (CB77, CC00); the worker comes to the foreign mine, gets nothing and stays idle.
        var single = units["отряд с захватом (слот 3=6)"]; var keep = new HashSet<SkirmishActor> { single, worker, b.Hero };
        foreach (var o in b.Actors.Where(a => !a.Structure && a.Alive && !keep.Contains(a)).ToArray()) { b.Occupancy.ClearReference(o.Id); o.Removed = true; }   // nobody else fights here
        Check(b.HandOver(mill, me) && b.HandOver(mine, me), "The buildings are finished by the player");
        foreach (var u in units.Values.Where(u => !u.Structure)) { u.Record[0x14] = u.Record[0x15] = 0; BinaryPrimitives.WriteUInt32LittleEndian(u.Record.AsSpan(0x1c), 0); u.Target = 0; }   // the orders of the matrix are forgotten
        double dt = 1 / b.Rules.TicksPerSecond; void Run(Func<bool> done, int updates) { for (int t = 0; t < updates && !done(); t++) b.Advance(dt); }
        while (mill.ConstructionRemaining > 0 || mine.ConstructionRemaining > 0) b.Advance(dt);
        Check(b.HandOver(mill, foeSlot), "The lumbermill is the enemy's again"); War(true); mill.Record[0x20] = 0xff;
        scene.SelectOne(single.Id); scene.IssueOrder(mill.Position); Run(() => mill.Record[3] == me, 3000);
        Check(mill.Record[3] == me, $"One soldier takes the lumbermill (owner {mill.Record[3]}, he is {(mill.Position - single.Position).Length() / 32:0.0} cells away, +14 = {single.Record[0x14]:X2})");
        Run(() => mill.Record[0x22] == 0, 200); Check(b.HandOver(mill, foeSlot), "and it goes back"); mill.Record[0x20] = 0xff;
        var stand = Place(); var men = new[] { stand, stand + new Vector2I(1, 0), stand + new Vector2I(0, 1) }.Select(c => b.SpawnForTest(0, c, 0)).ToArray(); var box = men.Select(m => m.Id).ToArray(); byte squad = b.FormSquad(box).Squad; scene.SelectSquad(squad);
        Check(scene.SelectedSquad == squad && squad != 0, $"A squad of three ({squad})"); scene.IssueOrder(mill.Position); byte state = b.PlayerSquad(squad)[2]; Run(() => mill.Record[3] == me, 1200);
        Check(state == 5 && mill.Record[3] == me, $"1FB9C, 1FE78: the squad goes to the lumbermill in the state 5 and takes it (state {state}, owner {mill.Record[3]})");
        b.HandOver(mine, foeSlot); mine.Record[0x20] = 0xff; War(true); worker.Record[0x31] = 0; uint ore = U32(mine.Record, 0x24); scene.SelectOne(worker.Id); scene.IssueOrder(mine.Position);
        float near = float.MaxValue; bool load = false, forgot = false;
        for (int t = 0; t < 1500; t++) { b.Advance(dt); near = Math.Min(near, (worker.Position - mine.Position).Length() / 32); load |= worker.Record[0x31] != 0; forgot |= (worker.Record[0x14] & 7) == 4 && U32(worker.Record, 0x1c) == mine.Id && U32(worker.Record, 0x32) == 0; }
        Check(near < 3 && !load && forgot && U32(mine.Record, 0x24) == ore && worker.Record[0x14] == 0 && U32(worker.Record, 0x1c) == 0,
            $"A foreign mine: 593..5B2 lets the worker come ({near:0.0} cells), 86E0 forgets it (+32 = 0: {forgot}), B497 gives him nothing (ore {ore} -> {U32(mine.Record, 0x24)}) and he stays idle (+14 = {worker.Record[0x14]:X2})");
        // The mine of a squad of workers (+0F) is taken by the enemy: D1BA leaves the old record with the health 0, 1F096 takes it off and 1F653 disbands the squad; nobody is sent to the enemy's mine any more.
        Check(b.HandOver(mine, me), "The mine of the player"); var dig = Place(); var miners = new[] { dig, dig + new Vector2I(1, 0), dig + new Vector2I(0, 1) }.Select(c => b.SpawnForTest(10, c, 0)).ToArray();
        byte brigade = b.FormSquad(miners.Select(m => m.Id)).Squad; bool sent = b.SquadMine(brigade, mine.Id); uint had = U32(b.PlayerSquad(brigade).ToArray(), 0x0f); Run(() => miners.Any(m => U32(m.Record, 0x1c) == mine.Id), 400);
        Check(sent && had == mine.Id && miners.Any(m => U32(m.Record, 0x1c) == mine.Id), $"The squad of workers has the mine as its object ({had:X}) and sends them there");
        b.HandOver(mine, foeSlot); Run(() => false, 40); Check(b.SquadMembers(brigade).Count == 0 && miners.All(m => U32(m.Record, 0x1c) == 0), $"The enemy has taken it: the squad is disbanded ({b.SquadMembers(brigade).Count} left), the workers have no goal");
        bool again = false; for (int t = 0; t < 600; t++) { b.Advance(dt); again |= miners.Any(m => U32(m.Record, 0x1c) == mine.Id); } Check(!again, "and nobody goes to the lost mine");
        b.Rules.OldOwners = true; Check(!b.WorkMine([worker.Id], mine.Id) && worker.Record[0x14] == 0, "A journal before the version 11 refuses the foreign mine"); b.Rules.OldOwners = false;
        RemoveChild(scene); scene.Free();
    }

    /// <summary>The small map (LE:1 4580, 4672..46F1, 46F7): the right button is the walk 48h to the cell whatever stands there, for whoever has «Идти» in the slot 1, and it ends the armed tool; the left button gives the armed «Идти», else it moves the view.</summary>
    private void MinimapOrderChecks(SkirmishMain scene, SkirmishActor soldier, SkirmishActor worker, SkirmishActor building, SkirmishActor foe, Vector2I tree)
    {
        var b = scene.Battle; var size = new Vector2(b.Map.Width, b.Map.Height);
        void Click(MouseButton button, Vector2I cell) => scene._UnhandledInput(new InputEventMouseButton
        { ButtonIndex = button, Pressed = true, Position = scene.ClassicToScreen(OriginalHud.Minimap.Position + (new Vector2(cell.X, cell.Y) + Vector2.One / 2) / size * OriginalHud.Minimap.Size) });
        void Clean(SkirmishActor unit) { unit.Record[0x14] = unit.Record[0x15] = 0; BinaryPrimitives.WriteUInt32LittleEndian(unit.Record.AsSpan(0x1c), 0); unit.Target = 0; unit.Goal = null; }
        bool Walks(SkirmishActor unit, Vector2I cell) => (unit.Record[0x14] & 0x78) == 0x48 && unit.Goal is { } goal && Math.Max(Math.Abs(goal.X - cell.X), Math.Abs(goal.Y - cell.Y)) <= 5;
        string Is(SkirmishActor unit) => $"(+14 = {unit.Record[0x14]:X2}, goal {unit.Goal}, mode {scene.PendingOrder})";

        foreach (var (unit, cell, what) in new[] { (soldier, foe.Cell, "a soldier over an enemy"), (worker, tree, "a worker over the forest"), (soldier, b.PlayerCastle.Cell, "a soldier over the castle") })
        {
            Clean(unit); scene.SelectOne(unit.Id); var view = scene.Camera.Position; Click(MouseButton.Right, cell);
            Check(Walks(unit, cell) && scene.Camera.Position == view && scene.Selection.SetEquals([unit.Id]), $"46EA: {what} only walks there, the view stays {Is(unit)} to {cell}");
        }
        int mark = b.Journal.Count; scene.SelectOne(building.Id); Click(MouseButton.Right, tree);
        scene.Selection.Clear(); Click(MouseButton.Right, tree); Check(b.Journal.Count == mark, "46D8: a building has no «Идти», nothing selected: no order");

        var there = foe.Cell;
        Clean(soldier); scene.SelectOne(soldier.Id); scene.OrderSlot(soldier, scene.Hud.Commands()[2]!); Check(scene.PendingOrder == 3, "«Атаковать» is armed");
        var before = scene.Camera.Position; Click(MouseButton.Left, tree); Check(scene.PendingOrder == 3 && (soldier.Record[0x14] & 0x78) == 0 && scene.Camera.Position != before, $"46A1: the left button moves the view under «Атаковать» {Is(soldier)}");
        Click(MouseButton.Right, there); Check(scene.PendingOrder == 0 && Walks(soldier, there), $"4FB2 → 4938, then 46EA: the right button ends «Атаковать» and sends him {Is(soldier)}");
        Clean(soldier); scene.OrderSlot(soldier, scene.Hud.Commands()[1]!); Check(scene.PendingOrder == 2, "«Идти» is armed");
        before = scene.Camera.Position; Click(MouseButton.Left, there); Check(scene.PendingOrder == 0 && Walks(soldier, there) && scene.Camera.Position == before, $"46F7: the left button gives the armed «Идти» {Is(soldier)}");
        Clean(soldier); b.Paused = true; Click(MouseButton.Right, there); Check((soldier.Record[0x14] & 0x78) == 0, "No order in the pause"); b.Paused = false;

        byte squad = b.FormSquad([soldier.Id, worker.Id]).Squad; scene.SelectSquad(squad); mark = b.Journal.Count; Click(MouseButton.Right, there);
        Check(squad != 0 && scene.SelectedSquad == squad && b.Journal.Skip(mark).Select(e => e.Op).SequenceEqual(["SquadMove"]) && b.PlayerSquad(squad)[2] == 1, $"4761..4782: the squad gets 1F464 (state {b.PlayerSquad(squad)[2]})");
        b.LeaveSquad([soldier.Id, worker.Id]); Clean(soldier); Clean(worker); scene.Selection.Clear();
    }
}
