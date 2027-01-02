using Godot;
using Northwind;
using Northwind.Remake;
public partial class TestRunner
{
    /// <summary>The remake (docs/remake.md) over the mission of the port: the groups, the double click, the idle workers, the bars; the port alone has none of it.</summary>
    private async System.Threading.Tasks.Task RemakeChecks()
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        async System.Threading.Tasks.Task Press(InputEvent e) { Input.ParseInputEvent(e); await Frames(2); }
        InputEventKey KeyOf(Key code, bool ctrl = false) => new() { PhysicalKeycode = code, Keycode = code, CtrlPressed = ctrl, Pressed = true };
        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        var packed = GD.Load<PackedScene>("res://scenes/skirmish.tscn");
        var alone = packed.Instantiate<SkirmishMain>(); AddChild(alone); await Frames(2);
        Check(!alone.GetChildren().OfType<RemakeOverlay>().Any(), "The port alone has no overlay of the remake");
        Check(!alone.Hud.PanelHidden && alone.MapArea == null && alone.LetterScrolling, "The port alone keeps its panel, its map window and its keys");
        Check(alone.Battle.Rules is { HeroReturns: false, AutoRepair: false, TowerKinds: false, Smithy: false, Grades: false, Skills: false, Bribes: false }, "The port alone has none of the new rules");
        alone.QueueFree(); await Frames(2);

        var director = RemakeDirector.Install(GetTree());
        Check(RemakeDirector.Install(GetTree()) == director, "The director of the remake is made once");
        var game = packed.Instantiate<SkirmishMain>(); AddChild(game); await Frames(3);
        var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); var b = game.Battle;
        Check(overlay.MapActive, "The map of the new mission takes the orders of the remake");

        var free = new Queue<Vector2I>(); var near = b.PlayerCastle.Cell;
        for (int y = 5; y < 12; y += 2) for (int x = -6; x < 8; x += 2) if (b.CanStand(b.Hero, near + new Vector2I(x, y))) free.Enqueue(near + new Vector2I(x, y));
        var militia = Enumerable.Range(0, 3).Select(_ => b.SpawnForTest(0, free.Dequeue(), 0)).ToArray();
        var archers = Enumerable.Range(0, 2).Select(_ => b.SpawnForTest(1, free.Dequeue(), 0)).ToArray();
        var workers = Enumerable.Range(0, 2).Select(_ => b.SpawnForTest(10, free.Dequeue(), 0)).ToArray();
        game.FocusWorld(b.PlayerCastle.Position); await Frames(3);
        uint[] five = [.. militia.Concat(archers).Select(a => a.Id)];

        // The groups, by the real keys.
        ControlGroups.SelectUnits(game, five); await Press(KeyOf(Key.Key1, true));
        game.SelectOne(archers[0].Id); await Press(KeyOf(Key.Key2, true));
        await Press(KeyOf(Key.Key1)); Check(game.Selection.SetEquals(five) && game.SelectedSquad != 0, $"The key 1 selects the group as a squad ({game.Selection.Count})");
        byte squad = game.SelectedSquad; int squads = b.PlayerSquads().Count;
        await Press(KeyOf(Key.Key2)); Check(game.Selection.SetEquals([archers[0].Id]), "The key 2 selects the single archer");
        await Press(KeyOf(Key.Key1)); Check(game.SelectedSquad == squad && b.PlayerSquads().Count == squads, "A group that has not changed takes its old squad again");
        await Press(KeyOf(Key.Key3)); Check(game.Selection.SetEquals(five), "The key of an empty group keeps the selection");
        game.FocusWorld(new Vector2(3000, 3000)); await Frames(2); await Press(KeyOf(Key.Key2)); await Press(KeyOf(Key.Key2));
        Check(game.VisibleWorld().HasPoint(archers[0].Position), "The second press shows the group");

        // The double click.
        game.FocusWorld(militia[0].Position); await Frames(2);
        var screen = game.GetViewport().GetCanvasTransform() * militia[0].Position; var window = GetViewport().GetScreenTransform() * screen;
        await Press(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, DoubleClick = true, Position = window, GlobalPosition = window });
        await Press(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = window, GlobalPosition = window });
        if (DisplayServer.GetName() != "headless") Check(game.Selection.IsSupersetOf(militia.Select(a => a.Id)) && !game.Selection.Overlaps(archers.Select(a => a.Id)), $"The double click selects the militia in the view ({game.Selection.Count})");
        overlay.SelectSameKind(militia[0]);
        Check(game.Selection.IsSupersetOf(militia.Select(a => a.Id)) && !game.Selection.Overlaps(archers.Select(a => a.Id)), "The units of the same kind are selected, the others not");

        // The idle workers.
        await Frames(10); var idle = overlay.IdleWorkers();
        Check(workers.All(idle.Contains), $"The workers without a job are found ({idle.Count})");
        await Press(KeyOf(Key.Period)); uint first = game.Selection.Single(); await Press(KeyOf(Key.Period));
        Check(idle.Any(a => a.Id == first) && game.Selection.Single() != first, "The key «.» goes through the idle workers");
        b.Move([workers[0].Id], workers[0].Cell + new Vector2I(6, 6)); b.Advance(5 / b.Rules.TicksPerSecond);
        Check(!overlay.IdleWorkers().Contains(workers[0]), "A worker on his way is not idle");

        // The bars.
        game.Selection.Clear(); var foe = b.Actors.First(a => a.Team != 0 && a.Alive && !game.Explored(a.Cell));
        Check(!overlay.ShowsHealth(militia[1], false) && overlay.ShowsHealth(militia[1], true), "The healthy one has a bar only with Alt");
        Check(!overlay.ShowsHealth(foe, true), "The bar gives away nobody in the dark");

        await PanelChecks(game, overlay, militia, archers);
        await OrderChecks(game, overlay); await ChainChecks(game, overlay); await ProducerChecks(game, overlay); await ViewChecks(game, overlay); await HoldChecks(game, overlay); await SettingsChecks(game, overlay); await MotionChecks(game, overlay); await JournalChecks(game, overlay); await ReachChecks(game, overlay); await HdChecks(game, overlay);
        if (DisplayServer.GetName() != "headless")
        {
            await Press(KeyOf(Key.Key1)); game.FocusWorld(b.PlayerCastle.Position); await RemakeShot("remake");
        }
        var left = b; game.TogglePause(); Check(!overlay.MapActive && !overlay.UseGroup(1), "On the pause the remake gives no orders"); game.TogglePause();
        game.Restart(); await Frames(2);
        Check(game.Battle != left && overlay.Groups.Members(game.Battle, 1).Count == 0, "Another world starts without groups");
        director.QueueFree(); game.QueueFree(); await Frames(2); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
    /// <summary>The mode <c>remake-rules</c>: the events, the autosaves and the new rules, beside the mode <c>remake</c>.</summary>
    private async System.Threading.Tasks.Task RemakeRuleChecks()
    {
        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);   // the root takes no children while it is being set up
        var director = RemakeDirector.Install(GetTree()); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); await AlertChecks(game, overlay); await RuleChecks(game, overlay);
        director.QueueFree(); game.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
    /// <summary>The mode <c>remake-look</c>: every map in high resolution, for the eye (LOOK_MAP=2,10; LOOK_AT=x,y in cells; build/remake-map-N.png).</summary>
    private async System.Threading.Tasks.Task RemakeLook()
    {
        string Env(string name) => System.Environment.GetEnvironmentVariable(name) ?? ""; if (DisplayServer.GetName() != "headless") RenderingServer.RenderLoopEnabled = false; int before = MapAssets.Current;
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); var director = RemakeDirector.Install(GetTree());
        foreach (int map in (Env("LOOK_MAP") is { Length: > 0 } maps ? maps : "2,3,4,5,6,7,8,9,10").Split(',').Select(int.Parse))
        {
            MapAssets.Current = map; var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game); for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            game.Battle.SetCheats(SkirmishCheats.OpenMap); game.ShowFog = false; if (Env("LOOK_AT") is { Length: > 0 } at) { var c = at.Split(',').Select(int.Parse).ToArray(); game.FocusWorld(new(c[0] * 32, c[1] * 32)); } else game.FocusWorld((game.Battle.Actors.FirstOrDefault(a => a.Team != 0 && a.Structure && a.Index02 == 2) ?? game.Battle.Actors.First(a => a.Team != 0 && a.Alive)).Position);
            await RemakeShot($"remake-map-{map}"); game.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        MapAssets.Current = before; director.QueueFree();
    }
    /// <summary>A picture of the window. Nothing is drawn between the pictures (<c>RenderLoopEnabled</c>): the software renderer of the cloud is slow.</summary>
    private async System.Threading.Tasks.Task RemakeShot(string name)
    {
        if (DisplayServer.GetName() == "headless") return;
        RenderingServer.RenderLoopEnabled = true;
        for (int k = 0; k < 4; k++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); GetViewport().GetTexture().GetImage().SavePng($"res://build/{name}.png");
        RenderingServer.RenderLoopEnabled = false;
    }
    /// <summary>The panel of the remake: the card with its letters, the queue, the small map, the portraits, the fast keys.</summary>
    private async System.Threading.Tasks.Task PanelChecks(SkirmishMain game, RemakeOverlay overlay, SkirmishActor[] militia, SkirmishActor[] archers)
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        async System.Threading.Tasks.Task Key_(Key code, bool shift = false) { Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = code, Keycode = code, ShiftPressed = shift, Pressed = true }); await Frames(2); }
        var b = game.Battle; var panel = overlay.Panel; var castle = b.PlayerCastle;
        Check(game.Hud.PanelHidden && game.MapScreenRect.Size.X == game.GetViewportRect().Size.X, "The panel of the port gives way, the map is as wide as the window");

        await Key_(Key.F1); Check(game.Selection.SetEquals([b.Hero.Id]), "F1 selects the leader");
        game.FocusWorld(new Vector2(3000, 3000)); await Key_(Key.F1); await Key_(Key.F1); Check(game.VisibleWorld().HasPoint(b.Hero.Position), "F1 twice shows the leader");
        await Key_(Key.F2); Check(militia.Concat(archers).All(a => game.Selection.Contains(a.Id)), "F2 selects the army");
        await Key_(Key.Backspace); Check(game.Selection.SetEquals([castle.Id]), "Backspace selects the castle");

        // A group takes one more.
        game.SelectOne(militia[0].Id); overlay.Groups.Assign(game, 5); game.SelectOne(militia[1].Id); await Key_(Key.Key5, true);
        Check(overlay.Groups.Members(b, 5).Select(a => a.Id).ToHashSet().SetEquals([militia[0].Id, militia[1].Id]), "Shift and the number add to the group");

        // The orders of the units.
        ControlGroups.SelectUnits(game, [.. militia.Select(a => a.Id)]); await Frames(2); var card = panel.Commands.Card();
        Check(card.Any(c => c.Key == "M") && card.Any(c => c.Key == "A") && card.Any(c => c.Key == "S") && card.Select(c => c.Cell).Distinct().Count() == card.Count, "The card of the militia has M, S and A, one order in a cell");
        await Key_(Key.M); Check(game.PendingOrder == 2, "M arms «Идти»"); await Key_(Key.S); Check(game.PendingOrder == 0, "S stops");
        panel.Press(panel.CellRect(4).GetCenter(), MouseButton.Left); Check(game.PendingOrder == 3, "The button in the fifth cell arms «Атаковать»"); game.CancelOrder();
        await Key_(Key.R); Check(game.Battle == b, "R does not start the mission again");
        var rects = panel.UnitRects(3); panel.Press(rects[0].GetCenter(), MouseButton.Left, shift: true); Check(game.Selection.Count == 2, "Shift takes a portrait out of the group");
        panel.Press(panel.UnitRects(2)[1].GetCenter(), MouseButton.Left); Check(game.Selection.Count == 1, "A portrait selects one");
        Check(panel.UnitRects(60).All(r => panel.InfoRect.Encloses(r)), "Sixty portraits still fit");

        // The small map.
        panel.Press(panel.MiniRect.Position + panel.MiniRect.Size * .5f, MouseButton.Left); await Frames(2);
        Check(game.VisibleWorld().HasPoint(new Vector2(b.Map.Width, b.Map.Height) * 16), "A click on the small map moves the view");

        // The castle.
        await Key_(Key.Backspace); card = panel.Commands.Card(); var worker = card.Single(c => c.Item?.TemplateIndex == 10);
        Check(card.Count(c => c.Item != null && !c.Smithy) == game.BuildItems().Length && card.Select(c => c.Cell).Distinct().Count() == card.Count, "The card of the castle shows its whole list at once");
        Check(card.Where(c => c.Label == "Разрушить").All(c => c.Key == ""), "«Разрушить» has no key");
        await RemakeShot("remake-castle");
        int before = b.Actors.Count(a => a.Worker && a.Team == 0); await Key_(Enum.Parse<Key>(worker.Key)); Check(castle.Record[0x22] == 10, "The letter puts the worker into the queue");
        for (int k = 0; k < 40 && castle.Record[0x15] == 0; k++) b.Advance(5 / b.Rules.TicksPerSecond);
        Check(castle.Record[0x15] != 0, "The order starts without «Построить»");
        await RemakeShot("remake-queue");
        var mill = card.First(c => c.Item is { } item && item.TemplateIndex != 10 && c.Enabled); await Key_(Enum.Parse<Key>(mill.Key)); Check(game.PlacingBuilding, "The letter of a building starts its placing"); await Key_(Key.Escape);
        Check(!game.PlacingBuilding, "Esc ends the placing");
        var poor = card.FirstOrDefault(c => !c.Enabled); if (poor != null) Check(!panel.Commands.Press(poor) && !game.PlacingBuilding, "A building that cannot be paid for is not placed");

        Check(Enumerable.Range(0, 5).All(k => panel.InfoRect.Encloses(panel.QueueRect(k))), "The queue fits into its box");
        // What the panel covers.
        Check(panel.Covers(panel.ToScreen(panel.CellRect(7).GetCenter())) && !panel.Covers(game.GetViewportRect().Size / 2), "The panel takes the mouse only where it stands");
        panel.Press(new Vector2(30, 20), MouseButton.Left); Check(game.Hud.MenuOpen && !panel._HasPoint(panel.ToScreen(panel.CellRect(7).GetCenter())), "«Меню» opens the menu of the port, the panel lets the mouse through"); await RemakeShot("remake-menu"); game.Hud.MenuOpen = false;
        overlay.OpenDiplomacy(); await ToSignal(GetTree().CreateTimer(.8), SceneTreeTimer.SignalName.Timeout); Check(!game.Messages!.Open && overlay.Notice != "", "Without an acquaintance «Дипломатия» says so");
        byte me = (byte)b.Rules.PlayerSlot, foe = (byte)b.Rules.EnemySlot; b.Diplomacy.Relations[me, foe] = b.Diplomacy.Relations[foe, me] = 1;
        overlay.OpenDiplomacy(); await ToSignal(GetTree().CreateTimer(.8), SceneTreeTimer.SignalName.Timeout); Check(game.Messages!.Open, "«Дипломатия» opens the window"); await RemakeShot("remake-diplomacy");
        game.HeldKey = 1; await ToSignal(GetTree().CreateTimer(.4), SceneTreeTimer.SignalName.Timeout); game.HeldKey = 0; Check(!game.Messages.Open && overlay.MapActive, "Esc closes the window, the panel is back");
        if (DisplayServer.GetName() != "headless")
        {
            foreach (var a in militia) a.Health = Math.Max(1, a.MaxHealth * (int)(a.Id % 3 + 1) / 3);
            game.FocusWorld(militia[0].Position); await Key_(Key.Key1); panel.Pointer = panel.CellRect(4).GetCenter(); await RemakeShot("remake-army");
            await Key_(Key.Backspace); panel.Pointer = panel.CellRect(0).GetCenter(); await RemakeShot("remake-hint"); panel.Pointer = null;
        }
    }
    /// <summary>«Идти с боем» and the rally points.</summary>
    private async System.Threading.Tasks.Task OrderChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        game.Restart(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; b.Diplomacy.Hostile[b.Rules.PlayerSlot] |= 1u << b.Rules.EnemySlot; b.Diplomacy.Hostile[b.Rules.EnemySlot] |= 1u << b.Rules.PlayerSlot;
        void Run(int updates, Func<bool> done) { for (int k = 0; k < updates && !done(); k += 2) { b.Advance(2 / b.Rules.TicksPerSecond); overlay.TickOrders(); } }
        Vector2 Middle(Vector2I c) => (Vector2)c * 32 + Vector2.One * 16;
        var home = b.PlayerCastle.Cell; var start = Vector2I.Zero; var step = Vector2I.Zero;
        // A free lane of 14 cells near the castle.
        foreach (var d in new[] { Vector2I.Right, Vector2I.Down, Vector2I.Left, Vector2I.Up })
            for (int y = -14; y <= 14 && step == Vector2I.Zero; y++) for (int x = -14; x <= 14 && step == Vector2I.Zero; x++)
                if (Enumerable.Range(-1, 16).All(k => Enumerable.Range(-1, 3).All(w => b.CanStand(b.Hero, home + new Vector2I(x, y) + d * k + new Vector2I(d.Y, d.X) * w)))) { start = home + new Vector2I(x, y); step = d; }
        Check(step != Vector2I.Zero, "There is a lane for the march");
        var side = new Vector2I(step.Y, step.X); var men = new[] { b.SpawnForTest(0, start, 0), b.SpawnForTest(0, start + side, 0), b.SpawnForTest(0, start - side, 0) };
        var foe = b.SpawnForTest(10, start + step * 7, 1); foe.Record[3] = (byte)b.Rules.EnemySlot; var goal = start + step * 13;
        foreach (var man in men) man.Health *= 4;   // the march is checked here, not the luck of the fight
        b.Advance(4 / b.Rules.TicksPerSecond); game.FocusWorld(Middle(start + step * 6));
        ControlGroups.SelectUnits(game, [.. men.Select(a => a.Id)]); overlay.Panel.Commands.PressKey("A", false); Check(game.PendingOrder == 3, "A arms the attack");
        Check(overlay.OrderAt(Middle(goal), MouseButton.Left) && game.PendingOrder == 0 && men.All(a => overlay.Marches.Marches(a.Id)), "A on the ground: all three march");
        int health = foe.Health; Run(900, () => !foe.Alive); Check(!foe.Alive || foe.Health < health, $"The enemy on the way is struck ({health} -> {foe.Health})"); Check(!foe.Alive, "The enemy on the way falls");
        Run(900, () => !men.Any(a => overlay.Marches.Marches(a.Id))); Check(men.All(a => !a.Alive || (a.Cell - goal).Length() <= 5), $"Then they come to the place ({string.Join(' ', men.Select(a => a.Cell))}, {goal})");
        men = [.. men.Where(a => a.Alive)]; Check(men.Length > 1, $"Two men and more are left after the fight ({men.Length})");   // one of them may fall
        overlay.Marches.Order(men.Select(a => a.Id), start); b.Stop([men[0].Id]); overlay.Marches.Tick(); Check(!overlay.Marches.Marches(men[0].Id) && overlay.Marches.Marches(men[1].Id), "Another order ends the march of its unit alone");

        // The rally points: the ground, then the forest.
        var castle = b.PlayerCastle; game.SelectOne(castle.Id); Check(overlay.OrderAt(Middle(goal), MouseButton.Right) && overlay.Rally.Of(castle.Id) == goal, "The right button sets the rally point of the castle");
        SkirmishActor Hire() { var old = b.Actors.Select(a => a.Id).ToHashSet(); b.GrantPeople(3); b.QueueWorker(); SkirmishActor? made = null; Run(3000, () => (made = b.Actors.Find(a => a is { Team: 0, Worker: true, Alive: true } && !old.Contains(a.Id))) != null); Check(made != null, "The castle makes a worker"); return made!; }
        var first = Hire(); Run(1500, () => (first.Cell - goal).Length() <= 2); Check((first.Cell - goal).Length() <= 2, $"The new worker comes to the point ({first.Cell}, {goal})");
        var tree = (from y in Enumerable.Range(-25, 51) from x in Enumerable.Range(-25, 51) let c = home + new Vector2I(x, y) where b.Harvestable(c) orderby (c - home).Length() select c).First();
        game.SelectOne(castle.Id); overlay.OrderAt(Middle(tree), MouseButton.Right); var second = Hire(); Run(40, () => second.JobText != "Без задания");
        Check(b.Journal.Any(e => e.Op == "GatherTimber" && e.Ids.Contains(second.Id)), $"A point in the forest sends the worker to fell it ({second.JobText})");
        overlay.OrderAt(castle.Position, MouseButton.Right); Check(overlay.Rally.Of(castle.Id) == null, "A click on the castle takes the point away");
    }
    /// <summary>Shift: the orders one after another; the patrol; several buildings in a row.</summary>
    private async System.Threading.Tasks.Task ChainChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        game.Restart(); await Frames(1); var b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; Vector2 Middle(Vector2I c) => (Vector2)c * 32 + Vector2.One * 16;
        void Run(int updates, Func<bool> done) { for (int k = 0; k < updates && !done(); k += 2) { b.Advance(2 / b.Rules.TicksPerSecond); overlay.TickOrders(); } }
        var home = b.PlayerCastle.Cell; var ground = from y in Enumerable.Range(-14, 29) from x in Enumerable.Range(-14, 29) select home + new Vector2I(x, y);
        var corner = ground.First(c => Enumerable.Range(0, 81).All(k => b.CanStand(b.Hero, c + new Vector2I(k % 9, k / 9))));   // a free square
        foreach (var beast in b.Actors.Where(a => a is { Team: not 0, Structure: false } && (a.Cell - home).Length() < 40)) beast.Health = 0;   // nobody disturbs the walk
        var men = new[] { b.SpawnForTest(0, corner, 0), b.SpawnForTest(0, corner + Vector2I.Right, 0) }; b.Advance(4 / b.Rules.TicksPerSecond);
        ControlGroups.SelectUnits(game, [.. men.Select(m => m.Id)]); Vector2I[] stops = [corner + new Vector2I(7, 1), corner + new Vector2I(7, 7), corner + new Vector2I(1, 7)];
        foreach (var stop in stops) Check(overlay.OrderAt(Middle(stop), MouseButton.Right, queue: true), "Shift and the right button take a point");
        Check(overlay.Chain.Ahead(men[0].Id).Select(s => s.Cell).SequenceEqual(stops) && b.Journal.All(e => e.Op is not ("Move" or "SquadMove")), "Three points wait, nothing is ordered yet");
        bool Near(Vector2I c) => men.All(m => (m.Cell - c).Length() <= 2.5f); var seen = new List<int>(); Run(2400, () => { for (int k = 0; k < 3; k++) if (!seen.Contains(k) && Near(stops[k])) seen.Add(k); return !overlay.Chain.Has(men[0].Id); });
        Check(seen.SequenceEqual([0, 1, 2]) && Near(stops[2]), $"They pass the points in turn ({string.Join(' ', seen)}, {men[0].Cell} {men[1].Cell})"); Check(!overlay.Chain.Has(men[0].Id), "and the chain ends");
        // An order without Shift takes the chain away; one unit can leave it.
        overlay.OrderAt(Middle(stops[0]), MouseButton.Right, queue: true); overlay.OrderAt(Middle(stops[1]), MouseButton.Right, queue: true); Run(20, () => false); b.Stop([men[0].Id]); overlay.TickOrders();
        Check(!overlay.Chain.Has(men[0].Id) && overlay.Chain.Has(men[1].Id), "Another order ends the chain of its unit alone"); b.Stop([men[1].Id]); overlay.TickOrders(); Check(!overlay.Chain.Has(men[1].Id), "and then of the other");
        // The first step waits for the order the units are on.
        b.Move(men.Select(m => m.Id), stops[0]); overlay.TickOrders(); overlay.OrderAt(Middle(stops[1]), MouseButton.Right, queue: true); Run(900, () => Near(stops[0])); Check(Near(stops[0]) && overlay.Chain.Has(men[0].Id), "The order they are on comes first"); Run(900, () => !overlay.Chain.Has(men[0].Id)); Check(Near(stops[1]), "then the point with Shift");

        // The patrol, with a third point; a save made meanwhile holds only ordinary orders.
        ControlGroups.SelectUnits(game, [.. men.Select(m => m.Id)]); overlay.Panel.Commands.PressKey("P", false); Check(overlay.Panel.Commands.PatrolArmed && overlay.Panel.Commands.Card().Count(c => c.Armed) == 1, "P arms the patrol alone");
        await RemakeShot("remake-patrol"); Check(overlay.OrderAt(Middle(stops[0]), MouseButton.Left) && game.PendingOrder == 0 && overlay.Chain.Patrols(men[0].Id), "The click sends them on patrol");
        overlay.Panel.Commands.PressKey("P", false); overlay.OrderAt(Middle(stops[2]), MouseButton.Left, queue: true); Check(overlay.Chain.Ahead(men[0].Id).Count == 3 && game.PendingOrder == 2, "Shift adds a point and keeps the tool"); game.CancelOrder();
        var walls = men.Select(m => m.Cell).ToArray(); int rounds = 0; bool far = false; Run(6000, () => { if (Near(stops[0])) far = true; else if (far && Near(stops[2])) { far = false; rounds++; } return rounds == 2; });
        Check(rounds == 2 && overlay.Chain.Patrols(men[0].Id), $"They go round and round ({rounds})"); game.FocusWorld(Middle(corner + new Vector2I(4, 4))); await RemakeShot("remake-chain"); b.Stop(men.Select(m => m.Id)); overlay.TickOrders(); Check(!overlay.Chain.Has(men[0].Id), "«Стоять» ends the patrol");
        var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "check", 1, image: true)); Check(men.All(m => again.Find(m.Id)?.Cell == m.Cell), "The save holds what they did"); again.Dispose();

        // Several farms in a row.
        b.GrantPeople(30); b.SetCheats(SkirmishCheats.EndlessStores); b.Advance(4 / b.Rules.TicksPerSecond); var castle = b.PlayerCastle; game.SelectOne(castle.Id); game.FocusWorld(castle.Position); await Frames(2);
        var farm = overlay.Panel.Commands.Card().First(c => c.Item?.Template.Name == "Ферма"); overlay.Panel.Commands.Press(farm); Check(game.PlacingBuilding, "The farm is in hand");
        int Farms() => b.Actors.Count(a => a is { Team: 0, Alive: true } && a.Source.TemplateName == "Ферма"); int before = Farms(); var canvas = GetViewport().GetCanvasTransform();
        async System.Threading.Tasks.Task<bool> Place(bool shift)
        {
            var cell = ground.Where(c => game.Explored(c) && b.ProbeFarm(c).Status == ConstructionPlacementStatus.Clear && game.MapScreenRect.Grow(-20).HasPoint(canvas * Middle(c))).Select(c => (Vector2I?)c).FirstOrDefault(); if (cell is not { } free) return false;
            var at = canvas * Middle(free); var click = new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, ShiftPressed = shift, Position = at, GlobalPosition = at }; overlay._UnhandledInput(click); game._UnhandledInput(click); await Frames(2); return true;
        }
        Check(await Place(false) && Farms() == before + 1 && game.PlacingBuilding && game.Selection.Contains(castle.Id), $"The farm is placed and the next one is in hand ({Farms() - before}, {game.PlacingBuilding}, wood {b.Wood}, gold {b.Gold}, {overlay.MapActive})");
        Check(await Place(true) && Farms() == before + 2 && game.PlacingBuilding, $"and so after the second, with Shift too ({Farms() - before}, {game.PlacingBuilding})"); await RemakeShot("remake-in-a-row");
        void Send(InputEvent e) { overlay._UnhandledInput(e); game._UnhandledInput(e); }
        Send(new InputEventMouseButton { ButtonIndex = MouseButton.Right, Pressed = true, Position = game.MapScreenRect.GetCenter() }); await Frames(2); Check(!game.PlacingBuilding && Farms() == before + 2, "The right button ends it");
        overlay.Panel.Commands.Press(farm); await Frames(2); game.SelectOne(b.Hero.Id); await Frames(2); Check(!game.PlacingBuilding && game.Selection.Contains(b.Hero.Id), "Another choice puts the building away");
        // The factory: towers and a line of the fence.
        SkirmishActor? works = null; foreach (var c in ground.Where(c => game.Explored(c) && b.ProbeFactory(c).Status == ConstructionPlacementStatus.Clear)) if ((works = b.BuildFactory(c)) != null) break;
        b.SetCheats(SkirmishCheats.EndlessStores | SkirmishCheats.FastBuildings); for (int k = 0; k < 6000 && works!.ConstructionRemaining > 0; k++) b.Advance(1 / b.Rules.TicksPerSecond); game.SelectOne(works!.Id); game.FocusWorld(works.Position); await Frames(2); canvas = GetViewport().GetCanvasTransform();
        async System.Threading.Tasks.Task Put(Vector2I cell) { var at = canvas * Middle(cell); Send(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = at, GlobalPosition = at }); await Frames(2); }
        Vector2I[] Free(Func<Vector2I, bool> fits) => [.. ground.Where(c => game.Explored(c) && fits(c) && game.MapScreenRect.Grow(-20).HasPoint(canvas * Middle(c)))];
        int Count(int index) => b.Actors.Count(a => a is { Team: 0, Alive: true } && a.Index02 == index); var list = overlay.Panel.Commands.Card(); var tower = list.FirstOrDefault(c => c.Item?.TemplateIndex == 13); int towers = Count(13);
        Check(tower != null && overlay.Panel.Commands.Press(tower), "A tower is in hand"); for (int k = 1; k <= 3; k++) { if (Free(c => b.ProbeIndex(13, c).Status == ConstructionPlacementStatus.Clear) is [var c, ..]) await Put(c); Check(Count(13) == towers + k && game.PlacingBuilding && game.Selection.Contains(works.Id), $"Tower {k} in a row ({Count(13) - towers}, {game.PlacingBuilding})"); }
        Send(new InputEventKey { Keycode = Key.Escape, PhysicalKeycode = Key.Escape, Pressed = true }); await Frames(2); Check(!game.PlacingBuilding, "Esc ends the towers");
        var fence = overlay.Panel.Commands.Card().FirstOrDefault(c => c.Item?.TemplateIndex == 5); int fences = Count(5); Check(fence != null && overlay.Panel.Commands.Press(fence), "The fence is in hand");
        for (int k = 1; k <= 2; k++) { int had = Count(5); if (Free(c => b.BridgeCells(c, c).All(b.BridgeCellFree)) is [var c, ..]) { await Put(c); await Put(c); } Check(Count(5) > had && game.PlacingBridge, $"Line {k} of the fence, and the fence stays in hand ({Count(5) - fences}, {game.PlacingBridge})"); }
        game.SelectOne(castle.Id); await Frames(2); Check(!game.PlacingBridge, "The castle chosen puts the fence away");
    }
    /// <summary>Several barracks as one, one order taken back, the repeat.</summary>
    private async System.Threading.Tasks.Task ProducerChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        game.Restart(); await Frames(1); var b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; var home = b.PlayerCastle.Cell;
        void Run(int updates, Func<bool> done) { for (int k = 0; k < updates && !done(); k += 2) { b.Advance(2 / b.Rules.TicksPerSecond); overlay.TickOrders(); } }
        var easy = SkirmishCheats.EndlessStores | SkirmishCheats.FastBuildings; b.SetCheats(easy); b.Advance(4 / b.Rules.TicksPerSecond);
        List<SkirmishActor> Works() => b.Actors.Where(a => a is { Team: 0, Alive: true, ConstructionRemaining: <= 0 } && a.Source.TemplateName == "Казарма").OrderBy(a => a.Id).ToList();
        foreach (var cell in from y in Enumerable.Range(-14, 29) from x in Enumerable.Range(-14, 29) let c = home + new Vector2I(x, y) orderby c.DistanceSquaredTo(home) select c)
        {   // apart from each other and from the castle, or one shuts the door of the other
            var sites = b.Actors.Where(a => a is { Team: 0, Alive: true } && a.Source.TemplateName == "Казарма").ToList(); if (sites.Count == 2) break;
            if ((cell - home).Length() > 6 && sites.All(s => (s.Cell - cell).Length() > 7)) b.BuildBarracks(cell);
        }
        Run(3000, () => Works().Count == 2); Check(Works().Count == 2, "Two barracks stand"); var (first, second) = (Works()[0], Works()[1]); game.FocusWorld((first.Position + second.Position) / 2); b.SetCheats(SkirmishCheats.None); await Frames(2);
        byte[] Row(SkirmishActor p) => p.Record.AsSpan(0x22, 5).ToArray().Where(t => t != 0xff).ToArray();
        Check(overlay.SelectSameKind(first) && overlay.Producers.Team().Count == 2 && game.Selection.SetEquals([first.Id]), "The double click takes both barracks");
        var card = overlay.Panel.Commands; card.PressKey("Q", false); card.PressKey("Q", false); card.PressKey("Q", false); Check(Row(first).Length == 2 && Row(second).Length == 1, $"Three orders are shared: {Row(first).Length} and {Row(second).Length}");
        card.PressKey("Q", true); Check(Row(first).Length + Row(second).Length == 8, "Shift gives five more"); await RemakeShot("remake-barracks");
        overlay.Groups.Assign(game, 4, [.. overlay.Producers.Team().Select(a => a.Id)]); game.SelectOne(b.Hero.Id); Check(overlay.Producers.Team().Count == 0 && overlay.UseGroup(4) && overlay.Producers.Team().Count == 2, "A group remembers both");
        overlay.OrderAt(b.PlayerCastle.Position + new Vector2(0, 200), MouseButton.Right); Check(overlay.Rally.Of(first.Id) != null && overlay.Rally.Of(first.Id) == overlay.Rally.Of(second.Id), "They have one rally point");

        // One order back: a waiting one, then the one in work with its price.
        for (int k = 4; k >= 0; k--) overlay.Producers.Cancel(second, k); Check(Row(second).Length == 0, "Click by click the queue is empty");
        for (int k = 4; k > 0; k--) overlay.Producers.Cancel(first, k); b.OrderUnit(first, 1 + 0); byte[] row = Row(first); Run(200, () => first.Record[0x15] != 0 && first.Record[0x27] > 0); Check(first.Record[0x15] != 0, "The first is in work");
        if (row.Length == 1) { b.OrderUnit(first, 0); row = Row(first); }
        var paid = (b.Metal, b.Gold, b.FreePeople); Check(overlay.Producers.Cancel(first, 0) && Row(first).SequenceEqual(row[1..]) && b.FreePeople > paid.FreePeople, $"The one in work goes back, its people too ({string.Join(' ', Row(first))})");
        Run(400, () => first.Record[0x15] != 0); Check(first.Record[0x15] != 0, "and the next is begun"); overlay.Producers.Cancel(first, 0); Check(Row(first).Length == 0, "The last one leaves an empty queue");

        // The repeat: more men than were ordered, until it is taken off.
        b.GrantPeople(40); overlay.Producers.Select([first.Id]); card.PressKey("Q", false); Check(card.PressKey("G", false) && overlay.Producers.Repeats(first.Id), "G repeats the order"); await RemakeShot("remake-repeat"); b.SetCheats(SkirmishCheats.EndlessStores | SkirmishCheats.FastUnits);
        int Men() => b.Actors.Count(a => a is { Team: 0, Alive: true, Structure: false, Worker: false }); int before = Men(); Run(4000, () => Men() >= before + 4); Check(Men() >= before + 4, $"One order makes man after man ({Men() - before}, queue {string.Join(' ', Row(first))}, paid {first.Record[0x15]}, done {first.Record[0x27]}, state {first.Record[0x14]:x2}, {b.BarracksRecruitmentTextFor(first)}, people {b.FreePeople}, gold {b.Gold}, outcome «{b.Outcome}», health {first.Health})");
        card.PressKey("G", false); Run(2000, () => Row(first).Length == 0); int now = Men(); Run(400, () => false); Check(Row(first).Length == 0 && Men() <= now, $"Without the repeat it stops (queue {string.Join(' ', Row(first))}, {now} men and then {Men()}, repeats {overlay.Producers.Repeats(first.Id)}, second {string.Join(' ', Row(second))}, done {first.Record[0x27]}, paid {first.Record[0x15]}, {b.BarracksRecruitmentTextFor(first).Replace("\n", " ")})");
        var data = SkirmishSave.Capture(b, "check"); var again = SkirmishMain.RestoreSkirmish(data); Check(again.UpdatesRun == b.UpdatesRun && again.FreePeople == b.FreePeople && again.Actors.Count(a => a is { Team: 0, Alive: true }) == b.Actors.Count(a => a is { Team: 0, Alive: true }) && again.RandomIndices.SequenceEqual(b.RandomIndices), "The journal repeats it all"); again.Dispose();
    }
    /// <summary>«Держать позицию»: the same enemies, with the order and without it.</summary>
    private async System.Threading.Tasks.Task HoldChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        game.Restart(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); var b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; var home = b.PlayerCastle.Cell;
        foreach (var a in b.Actors.Where(a => a is { Team: not 0, Structure: false } && (a.Cell - home).Length() < 40)) a.Health = 0;
        b.Diplomacy.Hostile[b.Rules.PlayerSlot] |= 1u << b.Rules.EnemySlot; b.Diplomacy.Hostile[b.Rules.EnemySlot] |= 1u << b.Rules.PlayerSlot;
        var corner = (from y in Enumerable.Range(-14, 29) from x in Enumerable.Range(-14, 29) select home + new Vector2I(x, y)).First(c => Enumerable.Range(0, 81).All(k => b.CanStand(b.Hero, c + new Vector2I(k % 9, k / 9))));
        void Run(int updates, Func<bool> done) { for (int k = 0; k < updates && !done(); k += 2) { b.Advance(2 / b.Rules.TicksPerSecond); overlay.TickOrders(); } }
        var keeper = b.SpawnForTest(0, corner + new Vector2I(1, 1), 0); var rover = b.SpawnForTest(0, corner + new Vector2I(1, 7), 0); foreach (var a in new[] { keeper, rover }) a.Health *= 4;
        b.Advance(4 / b.Rules.TicksPerSecond); game.SelectOne(keeper.Id); Check(overlay.Panel.Commands.PressKey("H", false) && keeper.Holding && overlay.Panel.Commands.Card().Single(c => c.Hold).Armed, "H: he holds his place"); await RemakeShot("remake-hold");
        SkirmishActor Foe(int y) { var foe = b.SpawnForTest(0, corner + new Vector2I(4, y), 1); foe.Record[3] = (byte)b.Rules.EnemySlot; return foe; }
        var place = keeper.Cell; var old = rover.Cell; var near = Foe(1); var far = Foe(7); Run(400, () => rover.Cell != old); Check(rover.Cell != old, $"The other goes after the enemy by himself ({old} → {rover.Cell}, target {rover.Target}, keeper {keeper.Cell} {keeper.Target}, foes {near.Cell} {near.Target} {far.Cell} {far.Target}, health {rover.Health} {keeper.Health} {near.Health} {far.Health})"); Run(300, () => false); Check(keeper.Cell == place && keeper.Holding, $"The holder stays ({keeper.Cell})");
        var another = Foe(1); Run(6, () => false); var close = b.SpawnForTest(10, place + Vector2I.Right, 1); close.Record[3] = (byte)b.Rules.EnemySlot; int health = close.Health; Run(600, () => close.Health < health || !close.Alive); Check(close.Health < health && keeper.Cell == place, $"and strikes who stands beside him ({health} → {close.Health}, {keeper.Cell})");
        var data = SkirmishSave.Capture(b, "check", 1, image: true); var again = SkirmishMain.RestoreSkirmish(data); Check(again.Find(keeper.Id)!.Holding && !again.Find(rover.Id)!.Holding, "The save remembers it"); again.Dispose();
        b.Move([keeper.Id], corner + new Vector2I(4, 4)); Check(!keeper.Holding, "The next order lets him go"); Run(300, () => keeper.Cell != place); Check(keeper.Cell != place, "and he walks");
    }
    /// <summary>The window «Журнал», what the remake adds to a save.</summary>
    private async System.Threading.Tasks.Task JournalChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        async System.Threading.Tasks.Task Key_(Key code) { Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = code, Keycode = code, Pressed = true }); await Frames(2); }
        game.Restart(); await Frames(2); var b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; var journal = overlay.Journal; journal.Restore(null); int me = b.Rules.PlayerSlot; var panel = overlay.Panel; journal.Tick();
        void Say(byte type, int other, int owner) { b.SendMessage(type, (byte)other, (byte)owner); b.Advance(1.5 / b.Rules.TicksPerSecond); journal.Tick(); }
        Check(!journal.Peoples.Any() && journal.NameOf(3) == "Илья", $"Nobody is known at first ({string.Join(", ", journal.Peoples.Select(p => p + journal.NameOf(p)))})"); await Key_(Key.J); Check(overlay.JournalPage == 0 && game.TimeStopped, "J opens the journal, the time stands"); await Key_(Key.Escape); Check(overlay.JournalPage == null, "Esc closes it");
        Say(3, me, 3); Check(journal.Knows(3) && journal.Peoples.SequenceEqual([3]) && journal.Relation(3) == (1, "Мир") && journal.Events.Count(e => e.Text == "Встречен народ: Илья") == 1, $"A people is met once ({string.Join("; ", journal.Entries.Select(e => e.Text))})");
        Say(3, me, 4); Say(6, 3, me); Check(journal.Talks.Last() is { Mine: true, Who: 3, Text: "Предлагаю тебе союз Илья" }, $"The player's offer ({journal.Entries.Last().Text})"); Say(33, me, 4); Check(journal.Tasks.Last() is { Who: 4, Mine: false } task && task.Text.StartsWith("Где-то в лесу, у холодного ключа, в сундуке лежит") && journal.Waits(task), $"An errand waits ({journal.Entries.Last().Text})");
        Check(!b.Diplomacy.AtWar(3, 4), $"Илья and Теймур are at peace so far ({b.Diplomacy.Hostile[3]:x}, {b.Diplomacy.Hostile[4]:x})"); Say(5, 4, 3); Check(b.Diplomacy.AtWar(3, 4) && journal.Foes(3).SequenceEqual([4]) && journal.Events.Any(e => e.Text is "Илья и Теймур начали войну"), $"A war of two others is told ({b.Diplomacy.AtWar(3, 4)}, {string.Join("; ", journal.Entries.TakeLast(5).Select(e => e.Text))})"); Say(5, me, 4); Check(journal.Relation(4) == (0, "Война") && journal.Talks.Last(e => e.Who == 4).Type == 5 && !journal.Waits(journal.Tasks.Last()), "A declared war takes the errand off");
        var place = b.PlayerCastle.Position; journal.Note("Построено: проверка", place); for (int k = 0; k < 14; k++) journal.Note($"Событие {k}", place + new Vector2(k * 8, 0));
        for (int page = 0; page < 4; page++) { panel.Press(panel.SheetRect(page).GetCenter(), MouseButton.Left); if (page == 0) overlay.ShowJournal(0); Check(overlay.JournalPage == page, $"The page {page}"); await RemakeShot($"remake-journal{page}"); }
        if (DisplayServer.GetName() != "headless")
        {
            overlay.ShowJournal(2); await RemakeShot("remake-journal"); Check(panel.JournalLines.Count > 8 && panel.JournalLines.All(l => l.Row.End.Y < 768), "The events fit into the window"); overlay.JournalScroll = 14; await RemakeShot("remake-journal"); Check(panel.JournalLines.Count > 0 && panel.JournalLines[0].Entry.Text == "Построено: проверка", "The wheel goes to the older ones");
            game.FocusWorld(new(3500, 3500)); panel.Press(panel.JournalLines[0].Row.GetCenter(), MouseButton.Left); Check(overlay.JournalPage == null && game.VisibleWorld().HasPoint(place), "A click on an event shows its place");
        }
        overlay.ShowJournal(null);

        // The statistics.
        var counts = overlay.Statistics; counts.Restore(null); b.SetResources(new(5000, 5000, 5000, 40)); var fallen = b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(3, 7), 0); int stood = counts.Now(-1).Units["Ополченец"];
        Check(b.QueueWorker(), "A worker is ordered"); for (int k = 0; k < 900 && !counts.Sum(-1, false).Units.ContainsKey("Рабочий"); k++) b.Advance(1.01 / b.Rules.TicksPerSecond); fallen.Record[0x19] = 0; for (int k = 0; k < 20; k++) b.Advance(1.01 / b.Rules.TicksPerSecond);
        counts.Tick(1); var sum = counts.Sum(-1, false); Check(sum.Units["Рабочий"][0] == 1 && sum.Units["Ополченец"][1] == 1 && counts.Now(-1).Units["Ополченец"] == stood - 1, $"One is made, one has died ({string.Join("; ", sum.Units.Select(u => u.Key + " " + string.Join(" ", u.Value)))})");
        Check(sum.Of(Statistics.Row.Army)[2] < 0 && sum.Of(Statistics.Row.Dead)[2] < 0 && sum.Seconds > 5, $"They have their price ({sum.Of(Statistics.Row.Army)[2]}, {sum.Of(Statistics.Row.Dead)[2]}, {sum.Seconds})");
        // Who has killed how many: by the hand, by an arrow (by a stone: remake-towers).
        var ground = b.PlayerCastle.Cell + new Vector2I(4, 5); var killers = new List<SkirmishActor>(); var relations = b.Diplomacy.Hostile.ToArray(); b.Diplomacy.Hostile[me] |= 1u << b.Rules.EnemySlot; b.Diplomacy.Hostile[b.Rules.EnemySlot] |= 1u << me;
        foreach (int kind in new[] { 0, 1 })
        {
            b.Hold(killers.Select(a => a.Id)); ground += new Vector2I(0, 6); /* far from the last killer: the long routes (G194) may lead the foe past him */ var killer = b.SpawnForTest(kind, ground, 0); var foe = b.SpawnForTest(10, ground + new Vector2I(kind == 1 ? 4 : 1, 0), 1); foe.Record[3] = (byte)b.Rules.EnemySlot; int before = counts.Sum(-1, false).Slain; b.Attack([killer.Id], foe.Id);
            for (int k = 0; k < 1500 && foe.Alive; k++) { b.Advance(1.01 / b.Rules.TicksPerSecond); killer.Record[0x19] = 100; } for (int k = 0; k < 30; k++) b.Advance(1.01 / b.Rules.TicksPerSecond);
            Check(!foe.Alive && counts.KillsOf(killer) == 1 && counts.Sum(-1, false).Slain == before + 1, $"{killer.Source.TemplateName} has killed one ({foe.Alive} {foe.Health} {foe.Removed} {foe.Cell} {killer.Cell} {killer.Health}, {counts.KillsOf(killer)}, {counts.Sum(-1, false).Slain - before})"); killers.Add(killer);
        }
        ControlGroups.SelectUnits(game, [.. killers.Select(a => a.Id)]); await RemakeShot("remake-kills"); game.SelectOne(killers[0].Id); await RemakeShot("remake-kills-one"); relations.CopyTo(b.Diplomacy.Hostile, 0);
        overlay.ShowJournal(4); for (int k = 0; k < 200; k++) b.Advance(1.01 / b.Rules.TicksPerSecond); await RemakeShot("remake-counts"); panel.Press(panel.CountScope(true).GetCenter(), MouseButton.Left); Check(overlay.CountsAll, "The whole campaign"); panel.Press(panel.CountRect(1).GetCenter(), MouseButton.Left); Check(overlay.CountsOf == 3, "The page of Илья"); await RemakeShot("remake-counts-foe"); panel.Press(panel.CountRect(0).GetCenter(), MouseButton.Left); overlay.CountsAll = false; overlay.ShowJournal(null);

        // A save keeps the journal, the groups, the rally point, the repeat, the march and the chain.
        var men = Enumerable.Range(0, 3).Select(k => b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(k, 6), 0)).ToList(); game.SelectOne(men[0].Id); overlay.Groups.Assign(game, 4); overlay.Rally.Set(b.PlayerCastle, b.PlayerCastle.Cell + new Vector2I(6, 6));
        Check(overlay.Marches.Order([men[1].Id], men[1].Cell + new Vector2I(8, 4)) && overlay.Chain.Patrol([men[2].Id], men[2].Cell + new Vector2I(6, 5)) && overlay.Chain.Add([men[0].Id], new(OrderChain.Kind.Walk, men[0].Cell + new Vector2I(0, 5))) && overlay.Chain.Add([men[0].Id], new(OrderChain.Kind.Walk, men[0].Cell + new Vector2I(4, 5))), "Orders before the save"); overlay.TickOrders();
        var lines = journal.Entries.ToList(); var goal = overlay.Rally.Of(b.PlayerCastle.Id); var steps = overlay.Chain.Ahead(men[0].Id); string file = SkirmishMain.SlotFile("remakecheck");
        try
        {
            Check(game.SaveGame(file, "Место") && game.LoadGame(file) && game.Battle != b, "Saved and loaded"); var now = game.Battle; now.FrameBudgetMs = 0;
            Check(overlay.Journal.Entries.SequenceEqual(lines), "The journal is back"); Check(overlay.Statistics.Sum(-1, false).Units["Ополченец"][1] == 1 && now.Booked != null, "The statistics too, and they go on"); Check(overlay.Groups.Members(now, 4).Select(a => a.Id).SequenceEqual([men[0].Id]) && overlay.Rally.Of(now.PlayerCastle.Id) == goal && goal != null, "the group and the rally point too");
            Check(overlay.Marches.Marches(men[1].Id) && overlay.Chain.Patrols(men[2].Id) && overlay.Chain.Ahead(men[0].Id).SequenceEqual(steps) && steps.Count == 2, $"the march, the patrol and the chain ({steps.Count}, {overlay.Chain.Ahead(men[0].Id).Count})"); await Frames(3); Check(overlay.Journal.Entries.Count == lines.Count, "Nothing is told twice after the load");
            var man = now.Find(men[0].Id)!; for (int k = 0; k < 600 && overlay.Chain.Has(man.Id); k++) { now.Advance(2 / now.Rules.TicksPerSecond); overlay.TickOrders(); } Check((man.Cell - steps[1].Cell).Length() < 3, $"The chain goes on to its end ({man.Cell}, {steps[1].Cell})");
            var plain = SkirmishSave.Read(file) with { Extra = null }; SkirmishSave.Write(file, plain, now); Check(SkirmishSave.Read(file).Extra == null && game.LoadGame(file) && overlay.Journal.Entries.Count == 0 | overlay.Rally.Of(game.Battle.PlayerCastle.Id) == null, "A save of the port is loaded with an empty journal");
            Check(overlay.SummaryOpen, "«Где вы остановились» after the load"); overlay.ShowSummary(false);
            // The kills go with the men to the next map and back.
            now = game.Battle; now.FrameBudgetMs = 0; overlay.Statistics.Tick(0); var hero = now.Hero; SkirmishActor? friend = now.SpawnForTest(1, hero.Cell + new Vector2I(1, 1), 0); friend.Record[0x16] = 60; var own = overlay.Statistics.Counts.Kills; own[1] = new() { [hero.Id] = 3, [friend.Id] = 7 }; overlay.Statistics.Counts.Names[1] = new() { [friend.Id] = "Добрыня" };
            foreach (int map in new[] { 2, 1 })
            {
                if (friend != null) { var to = CampaignEpisode.Load().PlaceOf(map)!.Value; var dos = new FileSaveDos(game.CampaignSavePath); Check(now.SendAheadForTest(friend, (byte)to.X, (byte)to.Y, 900, 900, dos), "A man goes ahead"); dos.Close(); }
                Check(game.TravelTo(map), $"The leader goes to the map {map}"); overlay.Statistics.Tick(0); now = game.Battle; now.FrameBudgetMs = 0; var with = now.Actors.FirstOrDefault(a => a.Team == 0 && a.Alive && a.Record[0x16] == 60 && a.Source.TemplateIndex == 1);
                Check(overlay.Statistics.KillsOf(now.Hero) == 3 && with != null && overlay.Statistics.KillsOf(with) == 7 && overlay.Statistics.VeteranOf(with) == "Добрыня", $"Their kills are with them on the map {map} ({overlay.Statistics.KillsOf(now.Hero)}, {(with == null ? "nobody" : overlay.Statistics.KillsOf(with))})"); friend = with;
            }
        }
        finally { System.IO.File.Delete(file); }
    }
    /// <summary>The pictures between the updates of the world, the even scroll.</summary>
    private async System.Threading.Tasks.Task MotionChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        game.Restart(); await Frames(1); var b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; game.SetProcess(false); overlay.SetProcess(false); bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false;
        try
        {
            var man = b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(0, 5), 0); b.Move([man.Id], man.Cell + new Vector2I(6, 3)); var seen = new List<Vector2>(); var real = new List<Vector2>(); double frame = 1 / 60.0; long start = b.UpdatesRun;
            for (int k = 0; k < 150; k++) { game._Process(frame); overlay._Process(frame); var at = man.Position; real.Add(at); seen.Add(at + overlay.Motion.Of(man)); }
            var steps = Enumerable.Range(1, seen.Count - 1).Select(k => seen[k].DistanceTo(seen[k - 1])).ToList(); int Moves(List<Vector2> way) => Enumerable.Range(1, way.Count - 1).Count(k => way[k] != way[k - 1]);
            Check(b.UpdatesRun - start is > 40 and < 50 && Moves(real) is > 25 and < 50, $"The rules go at their own pace ({b.UpdatesRun - start} updates, {Moves(real)} steps)");
            Check(Moves(seen) > Moves(real) * 2 && steps.Max() < 2, $"The picture moves in almost every frame and evenly ({Moves(seen)} of {seen.Count}, at most {steps.Max():0.00})");
            Check(Enumerable.Range(4, seen.Count - 4).All(k => Enumerable.Range(k - 4, 5).Any(j => real[j].DistanceTo(seen[k]) < 3)), "and never leaves the way of the unit");
            overlay.Halted = true; var halted = Enumerable.Range(0, 6).Select(_ => { game._Process(frame); overlay._Process(frame); return overlay.Motion.Of(man); }).Skip(1).ToList(); Check(halted.Distinct().Count() == 1, "On the pause nothing trembles"); overlay.Halted = false;
            RemakeSettings.Set(smooth: false); Check(overlay.Motion.Of(man) == Vector2.Zero, "The switch brings the steps back"); RemakeSettings.Set(smooth: true);
            overlay.Motion.Tick(); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(man.Record.AsSpan(4), (uint)man.Position.X + 320); b.Advance(1 / b.Rules.TicksPerSecond); overlay.Motion.Tick(); Check(overlay.Motion.Of(man).Length() < 4, "A leap is not drawn as a run");
            game.FocusWorld(new Vector2(1500, 1500)); Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = Key.Right, Keycode = Key.Right, Pressed = true }); await Frames(1); var ways = new List<float>(); for (int k = 0; k < 60; k++) { game._Process(frame); ways.Add(game.Camera.Position.X); }
            Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = Key.Right, Keycode = Key.Right }); await Frames(1); var jumps = Enumerable.Range(11, 49).Select(k => ways[k] - ways[k - 1]).ToList(); Check(jumps.Min() > 0 && jumps.Max() < 32 && ways[^1] - ways[0] > 200, $"The map glides under the arrow keys ({jumps.Min():0.0}…{jumps.Max():0.0} px, {ways[^1] - ways[0]:0})");
        }
        finally { RemakeSettings.Set(smooth: true); RemakeSettings.Keep = kept; game.SetProcess(true); overlay.SetProcess(true); }
    }
    /// <summary>Who shoots reaches a circle: the search and the blow agree with the border on the screen; without the rule it is the square of the original.</summary>
    private void RoundShotChecks(Skirmish b, SkirmishActor archer, SkirmishActor tower)
    {
        Check(b.RoundShots, "The remake asks for the circle"); var foe = b.SpawnForTest(0, archer.Cell + new Vector2I(2, 2), 1); b.Diplomacy.Hostile[archer.Record[3]] |= 1u << foe.Record[3]; b.Diplomacy.Relations[archer.Record[3], foe.Record[3]] = 5;
        foreach (var shooter in new[] { archer, tower })
        {
            byte[] target = [.. foe.Record], look = shooter.Record; var circle = Reach.Of(shooter)!.Value; int r = shooter.Parameters[0x72], round = 0, square = 0, wrong = 0;
            for (int y = -r - 2; y <= r + 2; y++) for (int x = -r - 2; x <= r + 2; x++)
            {
                var at = shooter.Position + new Vector2(x, y) * 32 + new Vector2(16, 16) * (shooter.Structure ? 1 : 0); if (at.X < 0 || at.Y < 0) continue; System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(target.AsSpan(4), (uint)at.X); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(target.AsSpan(8), (uint)at.Y);
                bool hits = OriginalCombatRules.Reach(look, shooter.Parameters, target, foe.Parameters, 0, true) == 0, old = OriginalCombatRules.Reach(look, shooter.Parameters, target, foe.Parameters, 0) == 0;
                if (hits) round++; if (old) square++; if (hits != at.DistanceTo(circle.Centre) <= circle.Radius || hits && !old) wrong++;
            }
            Check(wrong == 0 && round < square * .85f && round > square * .7f, $"{shooter.Source.TemplateName}: the shot goes as far as the circle shows ({round} cells, the square {square}, wrong {wrong})");
        }
        { var site = Enumerable.Range(0, b.Map.Width * b.Map.Height).Select(k => new Vector2I(k % b.Map.Width, k / b.Map.Width)).Where(c => b.ProbeIndex(13, c).Status == ConstructionPlacementStatus.Clear).OrderBy(c => c.DistanceSquaredTo(b.PlayerCastle.Cell)).First(); b.SetResources(new(9000, 9000, 9000, 60)); var built = b.BuildIndex(13, site)!; Check(built.Position == (Vector2)site * 32 + Skirmish.TowerMiddle, $"The circle under the pointer has the middle of the tower ({built.Position - (Vector2)site * 32})"); }
        // The search of the tower: a man at the corner of the square is left alone, one at the same distance to the side is shot at.
        uint Seen(Vector2 at) { Teleport(b, foe, (uint)at.X, (uint)at.Y); return OriginalTargetRules.FindEnemy(tower.Id, tower.Record, tower.Parameters, true, b.SearchWorldForTest(tower.Record[3])).Target; }
        int far = tower.Parameters[0x72]; var open = new[] { new Vector2I(1, 1), new(-1, 1), new(1, -1), new(-1, -1) }.Where(d => b.Inside(tower.Cell + d * far) && !b.InForestCell(tower.Cell + d * (far - 1))).ToList(); Check(open.Count > 0, "An open corner");
        foreach (var d in open) { var corner = tower.Position + (Vector2)d * (32 * far - 16); Check(Seen(corner) != foe.Id, $"Nobody shoots into the corner {d}"); b.SetRoundShots(false); uint before = Seen(corner); b.SetRoundShots(true); Check(before == foe.Id, $"where the square of the original reached ({d}, {before})"); }
        {   // An archer sent at a man in the corner of the square comes nearer and shoots him from the circle.
            int r = archer.Parameters[0x72]; var stand = Enumerable.Range(0, b.Map.Width * b.Map.Height).Select(k => new Vector2I(k % b.Map.Width, k / b.Map.Width)).Where(c => Enumerable.Range(0, r + 1).All(k => b.CanStand(archer, c + new Vector2I(k, k)) && !b.InForestCell(c + new Vector2I(k, k)))
                && b.Actors.All(a => !a.Alive || a.Structure || a.Rules.Damage == 0 || a.Cell.DistanceTo(c + new Vector2I(r, r)) > 12)).OrderBy(c => c.DistanceSquaredTo(b.PlayerCastle.Cell)).First();   // away from the other shooters: the blow must be his
            var bow = b.SpawnForTest(1, stand, 0); var prey = b.SpawnForTest(0, stand + new Vector2I(r, r), 1); int whole = prey.Health; float shot = 0;
            Check(b.Attack([bow.Id], prey.Id), "The order to strike the man in the corner"); for (int k = 0; k < 400 && prey.Alive && prey.Health == whole; k++) { b.Advance(1.001 / b.Rules.TicksPerSecond); shot = bow.Position.DistanceTo(prey.Position); }
            Check(prey.Health < whole && bow.Cell != stand, $"He comes into the circle and hits ({stand} -> {bow.Cell}, {shot:0} px, health {prey.Health} of {whole})"); b.StrikeForTest(prey); b.StrikeForTest(bow);
        }
        foreach (bool image in new[] { true, false }) { var kept = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "round", image: image)); if (image) Check(kept.RoundShots, "The save keeps the circle"); kept.Dispose(); }
        b.StrikeForTest(foe);
    }
    /// <summary>The border of the reach is the circle in which the search finds an enemy (<see cref="RoundReach"/>).</summary>
    private async System.Threading.Tasks.Task ReachChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        var b = game.Battle; bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false;
        try
        {
            var at = b.PlayerCastle.Cell + new Vector2I(-2, 7); var archer = b.SpawnForTest(1, at, 0); var other = b.SpawnForTest(1, at + new Vector2I(3, 0), 0); var man = b.SpawnForTest(0, at + new Vector2I(1, 1), 0);
            game.Selection.Clear(); game.Selection.Add(man.Id); Check(overlay.Reaches().Count == 0, "A swordsman has no reach to show");
            game.Selection.Clear(); game.Selection.Add(archer.Id); Check(overlay.Reaches().Count == 0, "The border is for the towers alone"); var area = Reach.Of(archer)!.Value; int r = archer.Parameters[0x72];
            Check(r > 1 && area == new Reach.Circle(archer.Position, 16 + 32 * r), $"An archer reaches {r} cells around him");
            Check(Reach.Border([area]) is [var ring] && ring.All(p => Math.Abs(p.DistanceTo(archer.Position) - area.Radius) < .1f), "One archer: a circle");
            var pair = Reach.Border([area, Reach.Of(other)!.Value]); Check(pair.Count == 2 && pair.SelectMany(l => l).All(p => p.DistanceTo(archer.Position) > area.Radius - .1f && p.DistanceTo(other.Position) > area.Radius - .1f), "Two of them: one border around both");
            var tower = b.SpawnForTest(13, at + new Vector2I(7, 3), 0); game.Selection.Add(other.Id); game.Selection.Add(tower.Id); Check(overlay.Reaches().SequenceEqual([Reach.Of(tower)!.Value]), "A chosen tower shows it"); game.FocusWorld(tower.Position); await RemakeShot("remake-reach");
            RemakeSettings.Set(reach: false); Check(overlay.Reaches().Count == 0, "The switch hides it"); game.Selection.Clear();
            RoundShotChecks(b, archer, tower);
        }
        finally { RemakeSettings.Set(reach: true); RemakeSettings.Keep = kept; }
    }
    /// <summary>The enlarged pictures: the same battle before and after F12.</summary>
    private async System.Threading.Tasks.Task HdChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        var b = game.Battle; bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false;
        try
        {
            var look = (HdPictures)game.Pictures!; Check(look.Has("ARMY__02.DAT", 0) && look.Has("ARMY__02.DAT", 2), "The militia and the castle have enlarged sheets");
            RemakeSettings.Set(hd: true); game.FocusWorld(b.PlayerCastle.Position + new Vector2(0, 60)); game.Camera.Zoom = Vector2.One * 2.5f;
            for (int k = 0; k < 6; k++) b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(k - 2, 5), 0);
            await RemakeShot("remake-hd"); await RemakeShot("remake-hd");
            await Key_(Key.F12); Check(!RemakeSettings.Hd && overlay.Notice.Contains("1999"), "F12 brings the pixels of 1999 back"); await RemakeShot("remake-old");
            await Key_(Key.F12); Check(RemakeSettings.Hd, "and the new pictures again");
        }
        finally { RemakeSettings.Set(hd: true); RemakeSettings.Keep = kept; }
        async System.Threading.Tasks.Task Key_(Key key) { Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = key, Keycode = key, Pressed = true }); for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
    }
    /// <summary>The window «Настройки»: own keys, the size of the panel, the colours; the ground under a building that is placed.</summary>
    private async System.Threading.Tasks.Task SettingsChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        async System.Threading.Tasks.Task Key_(Key code) { Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = code, Keycode = code, Pressed = true }); await Frames(2); }
        game.Restart(); await Frames(2); var b = game.Battle; b.FrameBudgetMs = 0; var panel = overlay.Panel; bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false; void Left(Rect2 r) => panel.Press(r.GetCenter(), MouseButton.Left);
        Rect2 Row(string id) => panel.BindRect(Array.FindIndex(KeySettings.All, a => a.Id == id));
        try
        {
            var windows = Enumerable.Range(0, KeySettings.All.Length).Select(panel.BindRect).ToList(); Check(windows.All(r => windows.Count(o => o.Intersects(r)) == 1), "The rows of the keys do not overlap");
            panel.Press(new Vector2(panel.TopItems()[^1].From + 20, 20), MouseButton.Left); await Frames(2); Check(overlay.SettingsPage == 0 && game.TimeStopped, "«Настройки» of the menu opens the window, the time stands"); await Key_(Key.Escape); Check(overlay.SettingsPage == null, "Esc closes it"); await Key_(Key.F7); Check(overlay.SettingsPage == 0, "F7 opens it");
            Left(Row("army")); Check(overlay.Binding == "army", "A row waits for a key"); await RemakeShot("remake-keys"); await Key_(Key.Y); Check(overlay.Binding == null && KeySettings.Of("army") == Key.Y, "The whole army is on Y");
            Left(Row("hero")); await Key_(Key.Y); Check(KeySettings.Of("hero") == Key.Y && KeySettings.Of("army") == Key.F1, "A taken key changes places");
            Left(Row("hero")); await Key_(Key.Q); Check(overlay.Binding == "hero" && KeySettings.Of("hero") == Key.Y, "A letter of the grid of the buildings is refused"); await Key_(Key.F9); Check(KeySettings.Of("hero") == Key.Y, "and a key of the port"); await Key_(Key.Escape); Check(overlay.Binding == null && overlay.SettingsPage == 0, "Esc leaves the key alone");
            Left(Row("M")); await Key_(Key.N); Check(KeySettings.Of("M") == Key.M, "An order does not take the key of the map"); await Key_(Key.X); Check(KeySettings.Of("M") == Key.X, "but takes a free letter"); await Key_(Key.F7);
            game.SelectOne(b.PlayerCastle.Id); await Key_(Key.Y); Check(game.Selection.SetEquals([b.Hero.Id]), "Y selects the leader now"); await Key_(Key.X); Check(game.PendingOrder == 2, "X orders to walk"); game.CancelOrder(); await Key_(Key.M); Check(game.PendingOrder == 0, "M does not any more");
            game.SelectOne(b.PlayerCastle.Id); double at = b.Elapsed; await Key_(Key.F2); Check(game.Selection.Contains(b.PlayerCastle.Id) && game.Battle == b && b.Elapsed >= at, "A key without an action does not reach the port"); await Key_(Key.R); Check(game.PendingOrder == 0, "The grid of the buildings stays"); await Key_(Key.Escape); game.CancelOrder();
            await Key_(Key.F7); Left(panel.SetRect(1)); Check(KeySettings.ByGrid && KeySettings.Letter("M") == "Q" && KeySettings.Of("hero") == Key.F1, "The set QWERT"); await Key_(Key.F7); game.SelectOne(b.Hero.Id); await Key_(Key.Q); Check(game.PendingOrder == 2, "Q orders to walk"); game.CancelOrder();
            await Key_(Key.F7); Left(panel.SetRect(0)); Check(KeySettings.ByNames && !KeySettings.ByGrid, "The usual set again"); KeySettings.Read(new() { ["army"] = "F1" }); Check(KeySettings.ByNames, "Two actions on one key in the file: the usual set"); KeySettings.Read(new() { ["army"] = "K", ["M"] = "7" }); Check(KeySettings.Of("army") == Key.K && KeySettings.Of("M") == Key.M, "The file is read"); KeySettings.Use(false);

            Left(panel.PageRect(1)); Check(overlay.SettingsPage == 1, "The page «Вид»"); float unit = panel.Unit;
            foreach (int size in RemakeSettings.Sizes)
            {
                Left(panel.SizeRect(Array.IndexOf(RemakeSettings.Sizes, size))); await Frames(2); var view = game.GetViewportRect();
                Check(Mathf.IsEqualApprox(panel.Unit, unit * size / 100, .002f) || panel.Wide <= 1401, $"The panel of {size} % ({panel.Unit:0.###})"); var shown = new[] { panel.MiniRect, panel.CardRect, panel.InfoRect, panel.PageRect(0), panel.SizeRect(4), panel.BindRect(11), panel.HeroRect, panel.MenuRect };
                Check(shown.All(r => view.Grow(1).Encloses(new Rect2(panel.ToScreen(r.Position), r.Size * panel.Unit))), "stands inside the window"); Check(!panel.MenuRect.Intersects(panel.GoodsRect), "The upper planks do not meet");
                if (size is 80 or 120) await RemakeShot($"remake-size{size}");
            }
            Left(panel.SizeRect(2)); Left(panel.ColorRect(1)); Check(RemakeSettings.ColorBlind && RemakePanel.HealthColor(1) == RemakeSettings.Good && RemakeSettings.Good.B > RemakeSettings.Good.R, "The colours for the colour-blind"); await RemakeShot("remake-colors"); Left(panel.ColorRect(0));
            Left(panel.PageRect(3)); var before = CheatSettings.Chosen; try { Left(panel.CheatRect(5)); Check(CheatSettings.Chosen == (before ^ SkirmishCheats.OpenMap), "A cheat is switched in the window"); await RemakeShot("remake-cheatpage"); } finally { CheatSettings.Set(before); }
            await Key_(Key.F7); Check(overlay.SettingsPage == null, "F7 closes the window");
        }
        finally { KeySettings.Use(false); RemakeSettings.Set(size: 100, colorBlind: false); RemakeSettings.Keep = kept; overlay.SettingsPage = null; }

        // The ground under a farm.
        game.SelectOne(b.PlayerCastle.Id); var farm = panel.Commands.Card().First(c => c.Item?.Template.Name == "Ферма"); panel.Commands.Press(farm); var template = game.PlacingTemplate!; var home = b.PlayerCastle.Cell;
        var cells = (from y in Enumerable.Range(-16, 33) from x in Enumerable.Range(-16, 33) select home + new Vector2I(x, y)).Where(b.Inside).ToList(); bool Free(Vector2I c) => overlay.SiteCells(c, template).TrueForAll(k => k.Free);
        Check(overlay.SiteCells(home, template).Count == template.Construction.FootprintWidth * template.Construction.FootprintHeight && !Free(home) && overlay.WhyNot(home, template, false) == "Место занято или не подходит", "On the castle the cells are red");
        Check(cells.All(c => !game.PlacementClear(c) || Free(c) && overlay.WhyNot(c, template, true) == ""), "A place that is allowed has only green cells"); Check(cells.All(c => (b.ProbeFarm(c).Status == ConstructionPlacementStatus.Clear && game.Explored(c)) == game.PlacementClear(c)), "and the check is that of the port");
        var spot = cells.Where(game.PlacementClear).MinBy(c => (c - home).LengthSquared()); game.FocusWorld((Vector2)spot * 32);
        if (DisplayServer.GetName() != "headless")
        {
            await Frames(2); async System.Threading.Tasks.Task Point(Vector2I c) { Input.WarpMouse(game.GetViewportRect().Size.Min(GetViewport().GetCanvasTransform() * ((Vector2)c * 32 + Vector2.One * 16))); await Frames(3); }
            await Point(spot); await RemakeShot("remake-site"); await Point(home + new Vector2I(2, 1)); await RemakeShot("remake-site-bad");
        }
        b.SetResources(b.Resources with { First = 1000, Second = 1000, Third = 1000 });   // the rich start (RichStart) would outlast forty farms
        for (int k = 0; k < 40 && b.CanAfford(template) && cells.Where(game.PlacementClear).Select(c => (Vector2I?)c).FirstOrDefault(c => c != spot) is { } next; k++) b.BuildFarm(next); spot = cells.First(c => Free(c) && c != spot); Check(!b.CanAfford(template) && !game.PlacementClear(spot) && overlay.WhyNot(spot, template, true) is { Length: > 0 } missing && !missing.StartsWith("Слишком"), $"Without money it says what is missing ({overlay.WhyNot(spot, template, true)})"); game.CancelOrder(); await Key_(Key.Escape);
    }
    /// <summary>The speed, the places of the camera, Tab in a squad.</summary>
    private async System.Threading.Tasks.Task ViewChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        async System.Threading.Tasks.Task Key_(Key code, bool shift = false, bool ctrl = false) { Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = code, Keycode = code, ShiftPressed = shift, CtrlPressed = ctrl, Pressed = true }); await Frames(2); }
        game.Restart(); await Frames(2); var b = game.Battle; b.FrameBudgetMs = 0;
        await Key_(Key.Equal); await Key_(Key.Equal); Check(game.Speed == 4, "+ twice: ×4"); await Key_(Key.Equal); Check(game.Speed == 4, "and no faster"); await Key_(Key.Minus); Check(game.Speed == 2, "−: ×2"); await RemakeShot("remake-speed");
        void Step() { b.Advance(2 / b.Rules.TicksPerSecond); overlay._Process(.01); }
        Step(); b.PlayerCastle.Health -= 3; Step(); Check(game.Speed == 2, "A blow keeps the speed the player chose (31.12)");
        bool slows = RemakeSettings.On("slowdown"); RemakeSettings.Turn("slowdown", true); overlay.Alerts.ResetPeaceForTest(); b.PlayerCastle.Health -= 3; Step(); Check(game.Speed == 1, "With «сбрасывают скорость» on the page «Помощь», a blow brings ×1 back"); overlay.Panel.Press(overlay.Panel.SpeedRect(2).GetCenter(), MouseButton.Left); Check(game.Speed == 2, "The button ×2"); b.PlayerCastle.Health -= 3; Step(); Check(game.Speed == 2, "The same fight does not change it again"); RemakeSettings.Turn("slowdown", slows); overlay.SetSpeed(1);

        game.FocusWorld(b.PlayerCastle.Position); await Frames(2); var here = game.VisibleWorld().GetCenter(); await Key_(Key.F6, ctrl: true); game.FocusWorld(new Vector2(3000, 3000)); await Frames(2); Check(game.VisibleWorld().GetCenter().DistanceTo(here) > 500, "The view is elsewhere");
        await Key_(Key.F6, shift: true); await Frames(2); Check(game.VisibleWorld().GetCenter().DistanceTo(here) < 40, "Shift+F6 returns to the place of Ctrl+F6"); Check(!overlay.UsePlace(3, false), "An empty place does nothing");

        var at = b.PlayerCastle.Cell + new Vector2I(0, 5); var squad = new[] { b.SpawnForTest(0, at, 0), b.SpawnForTest(0, at + Vector2I.Right, 0), b.SpawnForTest(1, at + Vector2I.Down, 0) };
        ControlGroups.SelectUnits(game, [.. squad.Select(a => a.Id)]); await Key_(Key.Tab); int one = game.Selection.Count; await Key_(Key.Tab); int two = game.Selection.Count; await Key_(Key.Tab);
        Check(one + two == 3 && one != two && game.Selection.Count == 3 && !game.CampaignMapOpen, $"Tab goes through the kinds and back to the squad ({one}, {two}, {game.Selection.Count})");
        await Key_(Key.N); Check(game.CampaignMapOpen, "N opens the campaign map"); await Key_(Key.Escape); Check(!game.CampaignMapOpen, "Esc closes it"); game.SelectOne(squad[0].Id); await Key_(Key.Tab); Check(game.CampaignMapOpen, "Tab with one kind: the map, as before"); await Key_(Key.Tab); Check(!game.CampaignMapOpen, "and back");
    }
    /// <summary>The events and the key Space, the leader in danger, the autosaves, the forecast of the treasury.</summary>
    private async System.Threading.Tasks.Task AlertChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        async System.Threading.Tasks.Task Key_(Key code) { Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = code, Keycode = code, Pressed = true }); await Frames(2); }
        game.Restart(); await Frames(3); var b = game.Battle; void Step() { b.Advance(2 / b.Rules.TicksPerSecond); overlay.Alerts.Tick(); }
        await Key_(Key.Space); Check(!b.Paused, "Space does not pause"); await Key_(Key.Pause); Check(overlay.Halted && game.TimeStopped && !b.Paused, "The key Pause stops the time");
        // The time stands, the orders are taken, and they are done afterwards.
        var man = b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(0, 5), 0); game.SelectOne(man.Id); long still = b.UpdatesRun; await Frames(8); var from = man.Cell; b.Move([man.Id], from + new Vector2I(3, 0)); await Frames(8); await RemakeShot("remake-halt");
        Check(b.UpdatesRun == still && man.Goal != null && man.Cell == from, $"An order while the time stands ({b.UpdatesRun - still} updates)"); await Key_(Key.Pause); Check(!overlay.Halted && !game.TimeStopped, "Pause lets go"); for (int k = 0; k < 200 && man.Cell == from; k++) b.Advance(2 / b.Rules.TicksPerSecond); Check(man.Cell != from, "and he walks");
        var castle = b.PlayerCastle; game.FocusWorld(new Vector2(3000, 3000)); await Frames(2); Step(); int before = overlay.Alerts.Fresh.Count();
        castle.Health -= 5; Step(); castle.Health -= 5; Step(); Check(overlay.Alerts.Fresh.Count() == before + 1 && overlay.Alerts.Fresh.Last().Bad, "Two blows out of sight raise one alarm");
        await Key_(Key.Space); Check(game.VisibleWorld().HasPoint(castle.Position), "Space shows the place");
        Check(!overlay.Alerts.HeroInDanger, "The healthy leader is not in danger"); b.Hero.Health = b.Hero.MaxHealth / 4; Step(); Check(overlay.Alerts.HeroInDanger && overlay.Alerts.Fresh.Last().Text.Contains("Предводитель"), "The wounded leader raises the alarm");
        await RemakeShot("remake-alerts");

        // The forecast is what the tax does.
        var (updates, goods, gold) = b.NextTax; Check(updates is > 0 and <= 4096, $"The next tax is within 4096 updates ({updates})");
        var purse = new { b.Metal, b.Gold }; int people = (int)b.FreePeople; b.Advance((updates - 40) / b.Rules.TicksPerSecond); for (int k = 0; k < 30; k++) b.Advance(100 / b.Rules.TicksPerSecond);
        (updates, goods, gold) = b.NextTax; int expect = b.EvenTax ? b.TributeNow.Gold * Skirmish.EvenTaxPercent / 100 : 2 * (int)b.FreePeople;   // EvenTax (28.12): metal and wood are 30 % of the gold
        Check(updates > 0 && goods == expect, $"The forecast follows the people ({goods}, expected {expect})");
        while (b.NextTax.Updates > 2) b.Advance(Math.Min(200, b.NextTax.Updates - 2) / b.Rules.TicksPerSecond);
        var (_, wood, coins) = b.NextTax; long metal = b.Metal, money = b.Gold; b.Advance(3 / b.Rules.TicksPerSecond);
        Check(b.Metal == metal + wood && b.Gold == Math.Max(0, money + coins), $"The tax comes as foreseen ({coins}: {money} -> {b.Gold}; {wood}: {metal} -> {b.Metal})");

        // The autosaves: three are kept, the newest first; a load goes back.
        var kept = Enumerable.Range(1, ReturnPoints.Count).Select(ReturnPoints.PathOf).ToArray(); var files = kept.Concat(Enumerable.Range(0, ReturnPoints.Places + 1).Select(ReturnPoints.PlaceOf)).SelectMany(p => new[] { p, p + ".jpg" }).ToArray(); var mine = files.Where(System.IO.File.Exists).ToDictionary(p => p, System.IO.File.ReadAllBytes); foreach (var p in files) System.IO.File.Delete(p);
        try
        {
            overlay.ToggleReturns(); Check(overlay.ReturnList is { Count: 6 } empty && empty.All(p => p is { Own: true, Empty: true }), "Without a save F8 shows six free places"); overlay.ToggleReturns(); Check(overlay.ReturnList == null, "F8 closes the window"); var item = overlay.Panel.TopItems().Find(i => i.Text == "Сохранения"); var press = new Vector2((item.From + item.To) / 2, 20); overlay.Panel.Press(press, MouseButton.Left); Check(overlay.ReturnList is { Count: 6 }, "«Сохранения» above opens it"); overlay.Panel.Press(press, MouseButton.Left); Check(overlay.ReturnList == null, "and closes it");
            var times = new List<double>(); for (int k = 0; k < 4; k++) { var watch = System.Diagnostics.Stopwatch.StartNew(); overlay.Returns.Save(); GD.Print($"autosave {watch.ElapsedMilliseconds} ms"); times.Add(b.Elapsed); b.Advance(40 / b.Rules.TicksPerSecond); }
            Check(kept.All(System.IO.File.Exists) && !System.IO.File.Exists(ReturnPoints.PathOf(0)), "Three autosaves are kept");
            await Key_(Key.F8); Check(overlay.ReturnList is { Count: 9 } && overlay.ReturnList[0].Title.Contains(", карта 1, "), $"F8 lists them ({overlay.ReturnList?[0].Title})");
            await Frames(2); Check(game.TimeStopped && !game.Hud.Visible, "The time stands behind the window"); double here = game.Battle.Elapsed; overlay.Panel.Press(overlay.Panel.ReturnRect(4).GetCenter(), MouseButton.Left);
            Check(overlay.ReturnList is { Count: 9 } row && !row[4].Empty && row[3].Empty && System.IO.File.Exists(ReturnPoints.PlaceOf(2)) && !System.IO.File.Exists(ReturnPoints.PlaceOf(0)), "A click on a free place saves there"); if (DisplayServer.GetName() != "headless") Check(overlay.ReturnList![4].Picture != null && overlay.ReturnList[0].Picture != null, "with a picture");
            var written = System.IO.File.GetLastWriteTimeUtc(ReturnPoints.PlaceOf(2)); overlay.Panel.Press(overlay.Panel.SaveRect(4).GetCenter(), MouseButton.Left); Check(overlay.Replacing == 4 && System.IO.File.GetLastWriteTimeUtc(ReturnPoints.PlaceOf(2)) == written, "A filled place asks first"); await RemakeShot("remake-returns");
            overlay.Panel.Press(overlay.Panel.SaveRect(4).GetCenter(), MouseButton.Left); Check(overlay.Replacing == -1 && System.IO.File.GetLastWriteTimeUtc(ReturnPoints.PlaceOf(2)) > written, "and is replaced by the second press");
            overlay.Panel.Press(overlay.Panel.ReturnRect(1).GetCenter(), MouseButton.Left); Check(overlay.ReturnList == null && Math.Abs(game.Battle.Elapsed - times[2]) < 1, $"The second row goes back to the second newest ({game.Battle.Elapsed:0.0}, {times[2]:0.0})");
            overlay.ShowSummary(false); await Frames(2); overlay.ToggleReturns(); overlay.Panel.Press(overlay.Panel.ReturnRect(4).GetCenter(), MouseButton.Left); Check(overlay.ReturnList == null && Math.Abs(game.Battle.Elapsed - here) < 1, $"The place of the player is loaded ({game.Battle.Elapsed:0.0}, {here:0.0})"); overlay.ShowSummary(false); await Frames(2); Check(game.Hud.Visible && !game.TimeStopped, "and the time goes on");
        }
        finally { foreach (var p in files) if (mine.TryGetValue(p, out var bytes)) System.IO.File.WriteAllBytes(p, bytes); else System.IO.File.Delete(p); }
    }
    /// <summary>The new rules: the return of the leader, here and to another map, the repair by itself; the journal repeats all of it.</summary>
    private async System.Threading.Tasks.Task RuleChecks(SkirmishMain game, RemakeOverlay overlay)
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        string file = game.CampaignSavePath; game.CampaignSavePath = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-remake-{System.Environment.ProcessId}.sav"); game.SetProcess(false);
        game.Restart(); await Frames(2); var b = game.Battle; Check(b.Rules is { HeroReturns: true, AutoRepair: true, TowerKinds: true, Smithy: true, Grades: true, Skills: true, Bribes: true }, "The remake has its rules");
        void Run(Skirmish w, double seconds) { w.FrameBudgetMs = 0; for (int k = 0; k < seconds * 18.2 / 10; k++) w.Advance(10 / w.Rules.TicksPerSecond); }
        // The repair by itself.
        var castle = b.PlayerCastle; int full = castle.Template.InitialCondition; Run(b, 1); Check(b.LateRepair, "The remake mends from the half down"); castle.Health = full / 2 + 1; Run(b, 20); Check(castle.Health == full / 2 + 1 && !castle.Repairing, $"Above the half nothing is mended ({castle.Health} of {full})"); castle.Health = full / 2; Run(b, 60); int mended = castle.Health; Check(mended > full / 2 + 1, $"From the half the castle mends itself, also past it ({full / 2} -> {mended} of {full})");
        game.SelectOne(castle.Id); var card = overlay.Panel.Commands.Card(); Check(card.Single(c => c.Mending) is { Armed: true, Key: "V" } && card.Select(c => c.Cell).Distinct().Count() == card.Count, "The card shows the repair by itself on");
        overlay.Panel.Commands.PressKey("V", false); Check(castle.NoAutoRepair && !castle.Repairing, "V switches it off here"); castle.Health = full / 2 - 5; Run(b, 20); Check(castle.Health <= full / 2 - 5, "The castle is not mended any more");
        await RemakeShot("remake-repair");
        overlay.Panel.Commands.PressKey("V", false); Check(!castle.NoAutoRepair, "V switches it on again");
        // The leader falls and comes back at the castle.
        var hero = b.Hero; hero.Record[0x16] = 33; b.SettlementItems((byte)b.Rules.PlayerSlot)[0] = 5; hero.Health = 0; Run(b, 3);
        Check(!b.Hero.Alive && b.Outcome == "" && b.HeroReturnsIn is > 20 and < 30, $"The fallen leader is awaited ({b.HeroReturnsIn:0.0} s, {b.Outcome})"); overlay.Alerts.Tick(); await RemakeShot("remake-fallen");
        Run(b, 32); Check(b.Hero.Alive && b.Hero.Id != hero.Id && b.Outcome == "", $"The leader is back (alive {b.Hero.Alive} {b.Hero.Id} after {hero.Id}, health {b.Hero.Health}, at {b.Hero.Cell}, returns in {b.HeroReturnsIn:0.0}, outcome «{b.Outcome}», castle {b.PlayerCastle.Health}, {b.Journal.Count} entries, last {string.Join(" ", b.Journal.TakeLast(6).Select(e => e.Op + ":" + string.Join(",", e.Ints)))})"); Check((b.Hero.Position - castle.Position).Length() < 320, $"at the castle ({b.Hero.Cell}, {castle.Cell})");
        Check(b.Hero.Record[0x16] >= 33 && b.Hero.Health >= b.Hero.MaxHealth / 2 && b.SettlementItems((byte)b.Rules.PlayerSlot)[0] == 5, "with his experience, half of his health and his items");
        var from = b.Hero.Cell; b.Move([b.Hero.Id], from + new Vector2I(0, 4)); Run(b, 6); Check(b.Hero.Cell != from, "and he takes orders");
        // Another map without a castle: he goes back to the first one.
        Check(game.TravelTo(2) && MapAssets.Current == 2, "The leader goes to the map 2"); var second = game.Battle; second.FrameBudgetMs = 0; Check(second.HeroCastle() == null, "There is no castle of his there");
        second.Hero.Health = 0; for (int k = 0; k < 400 && MapAssets.Current == 2 && second.Outcome == ""; k++) { game._Process(.1); }
        Check(MapAssets.Current == 1 && game.Battle.Hero.Alive && game.Battle.Outcome == "", $"He comes back on the map 1 (map {MapAssets.Current}, «{second.Outcome}»)");
        if (MapAssets.Current == 1 && game.Battle.HeroCastle() is { } home) Check((game.Battle.Hero.Position - home.Position).Length() < 480, $"near his castle ({game.Battle.Hero.Cell}, {home.Cell})");
        // The save keeps the world after the returns. Its image, not the journal: the deaths, the wounds and the item above were made by the check, past the journal.
        var now = game.Battle; now.SyncObjectPool(); var data = SkirmishSave.Capture(now, "check", 1, image: true); var again = SkirmishMain.RestoreSkirmish(data);
        Check(again.Hero.Cell == now.Hero.Cell && again.Hero.Health == now.Hero.Health && again.PlayerCastle.Health == now.PlayerCastle.Health && again.UpdatesRun == now.UpdatesRun && again.LoadedFromImage && again.RandomIndices.SequenceEqual(now.RandomIndices), "The save gives the same world"); again.Dispose();
        // No castle anywhere: the defeat of the original.
        game.Restart(); b = game.Battle; b.PlayerCastle.Health = 0; b.Hero.Health = 0; for (int k = 0; k < 400 && b.Outcome == ""; k++) b.Advance(10 / b.Rules.TicksPerSecond);
        Check(b.Outcome.StartsWith("Поражение") && !b.Hero.Alive, "Without a castle the mission is lost");
        System.IO.File.Delete(game.CampaignSavePath); game.CampaignSavePath = file; game.SetProcess(true); game.Restart(); await Frames(2);
    }
}
