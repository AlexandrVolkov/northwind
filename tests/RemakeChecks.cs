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
        var packed = GD.Load<PackedScene>("res://scenes/skirmish.tscn");
        var alone = packed.Instantiate<SkirmishMain>(); AddChild(alone); await Frames(2);
        Check(!alone.GetChildren().OfType<RemakeOverlay>().Any(), "The port alone has no overlay of the remake");
        Check(!alone.Hud.PanelHidden && alone.MapArea == null && alone.LetterScrolling, "The port alone keeps its panel, its map window and its keys");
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
        if (DisplayServer.GetName() != "headless")
        {
            await Press(KeyOf(Key.Key1)); game.FocusWorld(b.PlayerCastle.Position); await Frames(4); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); GetViewport().GetTexture().GetImage().SavePng("res://build/remake.png");
        }
        var left = b; game.TogglePause(); Check(!overlay.MapActive && !overlay.UseGroup(1), "On the pause the remake gives no orders"); game.TogglePause();
        game.Restart(); await Frames(2);
        Check(game.Battle != left && overlay.Groups.Members(game.Battle, 1).Count == 0, "Another world starts without groups");
        director.QueueFree(); game.QueueFree(); await Frames(2);
    }
    /// <summary>The panel of the remake: the card with its letters, the queue, the small map, the portraits, the fast keys.</summary>
    private async System.Threading.Tasks.Task PanelChecks(SkirmishMain game, RemakeOverlay overlay, SkirmishActor[] militia, SkirmishActor[] archers)
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        async System.Threading.Tasks.Task Key_(Key code, bool shift = false) { Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = code, Keycode = code, ShiftPressed = shift, Pressed = true }); await Frames(2); }
        async System.Threading.Tasks.Task Shot(string name)
        {
            if (DisplayServer.GetName() == "headless") return;
            await Frames(3); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); GetViewport().GetTexture().GetImage().SavePng($"res://build/{name}.png");
        }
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
        Check(card.Count(c => c.Item != null) == game.BuildItems().Length && card.Select(c => c.Cell).Distinct().Count() == card.Count, "The card of the castle shows its whole list at once");
        Check(card.Where(c => c.Label == "Разрушить").All(c => c.Key == ""), "«Разрушить» has no key");
        await Shot("remake-castle");
        int before = b.Actors.Count(a => a.Worker && a.Team == 0); await Key_(Enum.Parse<Key>(worker.Key)); Check(castle.Record[0x22] == 10, "The letter puts the worker into the queue");
        for (int k = 0; k < 40 && castle.Record[0x15] == 0; k++) b.Advance(5 / b.Rules.TicksPerSecond);
        Check(castle.Record[0x15] != 0, "The order starts without «Построить»");
        await Shot("remake-queue");
        var mill = card.First(c => c.Item is { } item && item.TemplateIndex != 10 && c.Enabled); await Key_(Enum.Parse<Key>(mill.Key)); Check(game.PlacingBuilding, "The letter of a building starts its placing"); await Key_(Key.Escape);
        Check(!game.PlacingBuilding, "Esc ends the placing");
        var poor = card.FirstOrDefault(c => !c.Enabled); if (poor != null) Check(!panel.Commands.Press(poor) && !game.PlacingBuilding, "A building that cannot be paid for is not placed");

        Check(Enumerable.Range(0, 5).All(k => panel.InfoRect.Encloses(panel.QueueRect(k))), "The queue fits into its box");
        // What the panel covers.
        Check(panel.Covers(panel.ToScreen(panel.CellRect(7).GetCenter())) && !panel.Covers(game.GetViewportRect().Size / 2), "The panel takes the mouse only where it stands");
        panel.Press(new Vector2(30, 20), MouseButton.Left); Check(game.Hud.MenuOpen && !panel._HasPoint(panel.ToScreen(panel.CellRect(7).GetCenter())), "«Меню» opens the menu of the port, the panel lets the mouse through"); await Shot("remake-menu"); game.Hud.MenuOpen = false;
        overlay.OpenDiplomacy(); await ToSignal(GetTree().CreateTimer(.8), SceneTreeTimer.SignalName.Timeout); Check(!game.Messages!.Open && overlay.Notice != "", "Without an acquaintance «Дипломатия» says so");
        byte me = (byte)b.Rules.PlayerSlot, foe = (byte)b.Rules.EnemySlot; b.Diplomacy.Relations[me, foe] = b.Diplomacy.Relations[foe, me] = 1;
        overlay.OpenDiplomacy(); await ToSignal(GetTree().CreateTimer(.8), SceneTreeTimer.SignalName.Timeout); Check(game.Messages!.Open, "«Дипломатия» opens the window"); await Shot("remake-diplomacy");
        game.HeldKey = 1; await ToSignal(GetTree().CreateTimer(.4), SceneTreeTimer.SignalName.Timeout); game.HeldKey = 0; Check(!game.Messages.Open && overlay.MapActive, "Esc closes the window, the panel is back");
        if (DisplayServer.GetName() != "headless")
        {
            foreach (var a in militia) a.Health = Math.Max(1, a.MaxHealth * (int)(a.Id % 3 + 1) / 3);
            game.FocusWorld(militia[0].Position); await Key_(Key.Key1); panel.Pointer = panel.CellRect(4).GetCenter(); await Shot("remake-army");
            await Key_(Key.Backspace); panel.Pointer = panel.CellRect(0).GetCenter(); await Shot("remake-hint"); panel.Pointer = null;
        }
    }
}
