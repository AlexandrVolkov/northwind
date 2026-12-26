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
        var screen = game.GetViewport().GetCanvasTransform() * militia[0].Position;
        await Press(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, DoubleClick = true, Position = screen, GlobalPosition = screen });
        await Press(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = screen, GlobalPosition = screen });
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
}
