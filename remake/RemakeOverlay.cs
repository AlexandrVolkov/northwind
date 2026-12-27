using Godot;
namespace Northwind.Remake;

/// <summary>What the remake adds to a mission of the port (docs/remake.md). It reads the world and gives the same orders a player could give, so the rules and the saves stay those of the port.</summary>
public partial class RemakeOverlay(SkirmishMain game) : Node2D
{
    /// <summary>For the engine, which needs a constructor without parameters.</summary>
    public RemakeOverlay() : this(null!) { }
    public ControlGroups Groups { get; } = new();
    public AttackMove Marches { get; } = new(game);
    public RallyPoints Rally { get; } = new(game);
    public Producers Producers { get; } = new(game);
    public OrderChain Chain { get; private set; } = null!;
    public RemakePanel Panel { get; private set; } = null!;
    public Alerts Alerts { get; } = new(game);
    public ReturnPoints Returns { get; } = new(game);
    /// <summary>The time stands and orders are taken (the key Pause).</summary>
    public bool Halted { get; private set; }
    /// <summary>The window of the saves is open (F8): the three autosaves at most, then the six places of the player. The time stands meanwhile.</summary>
    public List<ReturnPoints.Point>? ReturnList { get; private set; }
    private Image? _look;
    public void ToggleReturns()
    {
        Replacing = -1; if (ReturnList != null) { ReturnList = null; return; }
        _look = Returns.Look(); ReturnList = [.. Returns.List(), .. Returns.Own()];   // the picture before the window covers the map
    }
    /// <summary>The filled place that waits for the second press of «Сохранить».</summary>
    public int Replacing { get; private set; } = -1;
    /// <summary>A click on a save goes back to it.</summary>
    public void Return(int row) { if (ReturnList is not { } list || row < 0 || row >= list.Count) return; if (list[row].Empty) { SaveInto(row); return; } ReturnList = null; Halted = false; if (Returns.Load(list[row])) Tell(list[row].Own ? "Игра загружена" : "Вы вернулись к автосохранению"); }
    /// <summary>«Сохранить» of a place: a filled one asks once more.</summary>
    public void SaveInto(int row)
    {
        if (ReturnList is not { } list || row < 0 || row >= list.Count || !list[row].Own) return;
        if (!list[row].Empty && Replacing != row) { Replacing = row; return; }
        int place = row - list.Count(p => !p.Own) + 1; Replacing = -1; if (Returns.SaveTo(place, _look)) Tell($"Игра сохранена, место {place}"); ReturnList = [.. Returns.List(), .. Returns.Own()];
    }
    /// <summary>How many times faster the world may go.</summary>
    public static readonly int[] Speeds = [1, 2, 4];
    public void SetSpeed(int speed) { for (int k = 0; k < Speeds.Length && (int)game.Speed != speed; k++) game.ChangeSpeed(); }   // the port goes round 1, 2, 4
    /// <summary>+ and −: the next speed of the row.</summary>
    private void StepSpeed(int step) { int at = Array.FindLastIndex(Speeds, s => s <= game.Speed + .01); SetSpeed(Speeds[Math.Clamp(at + step, 0, Speeds.Length - 1)]); Tell($"Скорость ×{game.Speed:0}"); }

    // ---- the places of the camera ----
    private readonly Vector2?[] _places = new Vector2?[4]; private Skirmish? _placesOf;
    /// <summary>Ctrl+F5…F8 remembers the middle of the view, Shift+F5…F8 returns to it. F5 and F9 alone stay the save and the load.</summary>
    public bool UsePlace(int number, bool remember)
    {
        if (_placesOf != game.Battle) { _placesOf = game.Battle; Array.Clear(_places); }
        if (remember) { _places[number] = game.VisibleWorld().GetCenter(); Tell($"Место {number + 1} запомнено, вернуться: Shift+F{number + 5}"); return true; }
        if (_places[number] is not { } place) { Tell($"Место {number + 1} пустое, запомнить: Ctrl+F{number + 5}"); return false; }
        game.FocusWorld(place); return true;
    }

    // ---- Tab: one kind of the squad after another ----
    private List<uint> _whole = []; private HashSet<uint> _part = [];
    private static string KindOf(SkirmishActor a) => a.Source.TemplateFile + a.Source.TemplateName;
    /// <summary>The squad is of several kinds, or a part of such a squad is selected by Tab.</summary>
    public bool NextKind()
    {
        if (!MapActive) return false;
        if (_part.Count == 0 || !game.Selection.SetEquals(_part)) { _whole = [.. game.Selection]; _part = []; }
        var units = _whole.Select(game.Battle.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false }).ToList(); var kinds = units.Select(KindOf).Distinct().ToList(); if (kinds.Count < 2) return false;
        int now = _part.Count == 0 ? -1 : kinds.FindIndex(k => units.Any(a => _part.Contains(a.Id) && KindOf(a) == k)), next = now + 1;
        var chosen = next >= kinds.Count ? units : units.Where(a => KindOf(a) == kinds[next]).ToList();
        ControlGroups.SelectUnits(game, [.. chosen.Select(a => a.Id)]); _part = next >= kinds.Count ? [] : [.. chosen.Select(a => a.Id)];
        Tell(next >= kinds.Count ? "Весь отряд" : $"{chosen[0].Source.TemplateName}: {chosen.Count}, дальше: Tab"); return true;
    }
    private uint _lastIdle; private int _lastNumber = -1; private ulong _lastPress; private double _diplomacy;

    public override void _Ready()
    {
        ProcessMode = ProcessModeEnum.Always; Chain = new OrderChain(game, Marches); game.Hud.PanelHidden = true; game.LetterScrolling = false;
        // Under the layer 2 of the port: its windows and its cursor stay in front of the panel.
        var layer = new CanvasLayer { Layer = 1 }; AddChild(layer); Panel = new RemakePanel(game, this); layer.AddChild(Panel);
    }

    /// <summary>A line over the small map for a few seconds; empty when there is none.</summary>
    public string Notice => !MapActive ? "" : _noticeTime > 0 ? _notice : game.NoticeText;   // the port tells of its saves
    private string _notice = ""; private double _noticeTime;
    public void Tell(string text) { _notice = text; _noticeTime = 4; }
    /// <summary>The button «Дипломатия» of the port reads the mouse itself, so its press is played to it: the pointer comes, presses and lets go.</summary>
    public void OpenDiplomacy() => _diplomacy = .5;
    /// <summary>The windows of the messages hear the mouse only where the panel does not stand.</summary>
    private void GiveMouse()
    {
        if (_diplomacy > 0) { game.MessageMouse = (_diplomacy is > .15 and < .4 ? 1u : 0, 500, 455); return; }
        game.MessageMouse = MapActive && Panel.Covers(GetViewport().GetMousePosition()) || game.ToMessageScreen(game.ToHud(GetViewport().GetMousePosition())) is var p && OriginalHud.DiplomacyButton.HasPoint(p) ? (0u, 639, 0) : null;
    }

    /// <summary>The map takes orders: no window, pause, tool or campaign map in front of it.</summary>
    public bool MapActive => game.ReadyToPlay && !game.Battle.Paused && game.Battle.Outcome == "" && !game.CampaignMapOpen && !game.Hud.MenuOpen
        && !game.ManuscriptOpen && !game.InventoryActive && game.LabDialog == null && game.Messages is not { Open: true };
    private bool ToolArmed => game.PlacingBuilding || game.PlacingBridge || game.PendingOrder != 0;

    /// <summary>The empty workers without a job, in the order of the world.</summary>
    public List<SkirmishActor> IdleWorkers() => game.Battle.Actors.Where(a => a.Team == 0 && a.Alive && a.Worker && a.JobText == "Без задания" && !a.Stepping && a.Goal == null).ToList();
    /// <summary>Selects the next idle worker and shows him.</summary>
    public bool NextIdleWorker()
    {
        if (!MapActive) return false;
        var idle = IdleWorkers(); if (idle.Count == 0) return false;
        var next = idle[(idle.FindIndex(a => a.Id == _lastIdle) + 1) % idle.Count];
        _lastIdle = next.Id; game.SelectOne(next.Id); game.FocusWorld(next.Position); return true;
    }
    /// <summary>The number of a group: selects it; the second press within 0.4 s shows it.</summary>
    public bool UseGroup(int number)
    {
        if (!MapActive || !(Groups.Members(game.Battle, number) is [{ Structure: true }, ..] works ? Producers.Select([.. works.Select(a => a.Id)]) || Groups.Recall(game, number) : Groups.Recall(game, number))) return false;
        ulong now = Time.GetTicksMsec();
        if (_lastNumber == number && now - _lastPress < 400)
        {
            var members = Groups.Members(game.Battle, number);
            game.FocusWorld(members.Aggregate(Vector2.Zero, (sum, a) => sum + a.Position) / members.Count);
        }
        _lastNumber = number; _lastPress = now; return true;
    }
    /// <summary>F1: the leader; the second press within 0.4 s shows him.</summary>
    public bool SelectHero()
    {
        if (!MapActive || game.Battle.Hero is not { Alive: true } hero) return false;
        ulong now = Time.GetTicksMsec(); if (_lastNumber == 0 && now - _lastPress < 400) game.FocusWorld(hero.Position);
        _lastNumber = 0; _lastPress = now; game.SelectOne(hero.Id); return true;
    }
    /// <summary>All own units of the same kind in the view; for a building that makes units, all such buildings.</summary>
    public bool SelectSameKind(SkirmishActor unit)
    {
        var view = game.VisibleWorld();
        if (RallyPoints.Produces(unit)) return Producers.Select([unit.Id, .. game.Battle.Actors.Where(a => a.Id != unit.Id && RallyPoints.Produces(a) && a.Source.TemplateName == unit.Source.TemplateName && view.HasPoint(a.Position)).Select(a => a.Id)]);
        if (unit is not { Team: 0, Alive: true, Structure: false }) return false;
        ControlGroups.SelectUnits(game, game.Battle.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && a.Source.TemplateFile == unit.Source.TemplateFile
            && a.Source.TemplateName == unit.Source.TemplateName && view.HasPoint(a.Position)).Select(a => a.Id).ToList());
        return true;
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (e is InputEventKey { Pressed: true, Echo: false, PhysicalKeycode: Key.Pause } && game.ReadyToPlay && (MapActive || game.Battle.Paused)) { if (game.Battle.Paused) game.TogglePause(); else Halted = !Halted; GetViewport().SetInputAsHandled(); return; }
        if (!MapActive) return;
        bool taken = false;
        if (e is InputEventKey { Pressed: true, Echo: false, AltPressed: false, MetaPressed: false } key)
        {
            int place = (int)key.PhysicalKeycode - (int)Key.F5; int number = (int)key.PhysicalKeycode - (int)Key.Key0;
            if (number is >= 1 and <= ControlGroups.Count) taken = key.CtrlPressed ? Groups.Assign(game, number, [.. Producers.Team().Select(a => a.Id)]) : key.ShiftPressed ? Groups.Join(game, number) : UseGroup(number);
            else if (place is >= 0 and < 4 && (key.CtrlPressed || key.ShiftPressed)) { UsePlace(place, key.CtrlPressed); taken = true; }
            else if (key.CtrlPressed) { }
            else if (key.PhysicalKeycode == Key.Tab) taken = NextKind();   // one kind only: the campaign map, as in the port
            else if (key.PhysicalKeycode == Key.N) { game.ToggleCampaignMap(); taken = true; }
            else if (key.PhysicalKeycode is Key.Equal or Key.Minus) { StepSpeed(key.PhysicalKeycode == Key.Equal ? 1 : -1); taken = true; }
            else if (key.PhysicalKeycode == Key.F4) taken = true;   // the port opens the map with it; here that is one of the cheats
            else if (key.PhysicalKeycode is >= Key.A and <= Key.Z) { Panel.Commands.PressKey(((char)key.PhysicalKeycode).ToString(), key.ShiftPressed); taken = true; }   // the letters belong to the card: R does not restart the mission here
            else if (key.PhysicalKeycode is Key.Period or Key.F3) { NextIdleWorker(); taken = true; }
            else if (key.PhysicalKeycode == Key.F1) { SelectHero(); taken = true; }
            else if (key.PhysicalKeycode == Key.F2) { game.SelectArmy(); taken = true; }
            else if (key.PhysicalKeycode == Key.Backspace) { game.SelectCastle(); taken = true; }
            else if (key.PhysicalKeycode == Key.Space) { if (!Alerts.Jump()) Tell("Событий пока не было"); taken = true; }   // the pause is on the key Pause here
            else if (key.PhysicalKeycode == Key.F8) { ToggleReturns(); taken = true; }
            else if (key.PhysicalKeycode == Key.Escape && ReturnList != null) { ReturnList = null; taken = true; }
            else if (key.PhysicalKeycode == Key.F10) { game.Hud.MenuOpen = true; taken = true; }
        }
        else if (e is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true } click && (click.DoubleClick || click.CtrlPressed) && !ToolArmed && game.MapScreenRect.HasPoint(click.Position)
            && game.Pick(GetViewport().GetCanvasTransform().AffineInverse() * click.Position) is { } unit) taken = SelectSameKind(unit);
        else if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left or MouseButton.Right } order && game.MapScreenRect.HasPoint(order.Position))
            taken = OrderAt(GetViewport().GetCanvasTransform().AffineInverse() * order.Position, order.ButtonIndex, order.CtrlPressed, order.ShiftPressed);
        else if (e is InputEventKey { Pressed: false, PhysicalKeycode: Key.Shift } && _chaining) { _chaining = false; game.CancelOrder(); }   // the tool stays only while Shift is held
        if (taken) GetViewport().SetInputAsHandled();
    }
    private bool _chaining; private (Action Start, uint Producer)? _placeAgain;
    /// <summary>The helpers that give orders of their own. The chain looks first at what the player ordered and gives its next step last.</summary>
    public void TickOrders() { Chain.ReadOrders(); Marches.Tick(); Rally.Tick(); Chain.Tick(); Producers.Tick(); }
    private static Vector2I CellOf(Vector2 world) => new((int)MathF.Floor(world.X / 32), (int)MathF.Floor(world.Y / 32));
    /// <summary>The clicks the port has no order for: «Атаковать» on the ground goes there fighting, the right button with a producer selected sets its rally point, the far end of a patrol, and with Shift every order that comes after the others.
    /// <paramref name="ground"/> takes the place for ground whoever stands there (Ctrl, the small map).</summary>
    public bool OrderAt(Vector2 world, MouseButton button, bool ground = false, bool queue = false)
    {
        if (!MapActive) return false;
        if (button == MouseButton.Left && queue && game.PlacingBuilding && !game.PlacingLeader) { _placeAgain = Panel.Commands.LastPlacement; return false; }   // the port places it
        if (button == MouseButton.Left && Panel.Commands.PatrolArmed)
        {
            bool joins = queue && game.Selection.Count > 0 && game.Selection.All(Chain.Patrols);
            if (joins ? Chain.Add(game.Selection, new(OrderChain.Kind.March, CellOf(world))) : Chain.Patrol(game.Selection, CellOf(world))) { game.InterfaceSound(SkirmishMain.OrderSound); Mark(world, new Color("ffd36b")); }
            else Tell("Туда не пройти");
            if (queue) _chaining = true; else game.CancelOrder(); return true;
        }
        if (queue && (button == MouseButton.Right && !ToolArmed || button == MouseButton.Left && game.PendingOrder is 2 or 3) && game.Selection.Any(id => game.Battle.Find(id) is { Team: 0, Alive: true, Structure: false }))
        {
            var cell = CellOf(world); var target = ground ? null : game.Pick(world);
            var step = game.PendingOrder switch
            {
                2 => new(OrderChain.Kind.Walk, cell),
                3 => target != null && game.Battle.Attackable(target) ? new(OrderChain.Kind.Strike, cell, target.Id) : new(OrderChain.Kind.March, cell),
                _ => ground ? new(OrderChain.Kind.Walk, cell) : Chain.Meaning(game.Selection, world, cell),
            };
            if (Chain.Add(game.Selection, step)) { game.InterfaceSound(SkirmishMain.OrderSound); Mark(world, new Color(step.Kind is OrderChain.Kind.March or OrderChain.Kind.Strike ? "ff6a4a" : "7fe08a")); } else Tell("Этот приказ в цепочку не добавить");
            if (button == MouseButton.Left) _chaining = true; return true;
        }
        if (button == MouseButton.Left && game.PendingOrder == 3)
        {
            if (!ground && game.Pick(world) is { } target && game.Battle.Attackable(target)) return false;   // the order of the port
            if (Marches.Order(game.Selection, CellOf(world))) { game.InterfaceSound(SkirmishMain.OrderSound); Mark(world, new Color("ff6a4a")); }
            else Tell("Туда не пройти");
            game.CancelOrder(); return true;
        }
        if (button == MouseButton.Right && !ToolArmed && game.Selection.Count == 1 && game.Battle.Find(game.Selection.Single()) is { } producer && RallyPoints.Produces(producer))
        {
            if (!Rally.Set(producer, CellOf(world))) return false;
            foreach (var other in Producers.Team().Skip(1)) if (Rally.Of(producer.Id) is { } point) Rally.Set(other, point); else Rally.Clear(other.Id);
            game.InterfaceSound(SkirmishMain.OrderSound); Mark(world, new Color("7fe08a")); if (Rally.Of(producer.Id) == null) Tell("Точка сбора снята"); return true;
        }
        return false;
    }
    private void Mark(Vector2 at, Color color) => _mark = (at, color, .6);
    private (Vector2 At, Color Color, double Left) _mark;

    public override void _Process(double delta)
    {
        game.TimeStopped = Halted || ReturnList != null; game.Hud.Visible = ReturnList == null || !MapActive;   // the letters of the port are drawn above the panel
        if (!game.ReadyToPlay) return;
        QueueRedraw(); if (DisplayServer.GetName() != "headless" || _diplomacy > 0) GiveMouse(); else game.MessageMouse = null;
        if (_diplomacy > 0 && (_diplomacy -= delta) <= 0 && game.Messages is not { Open: true }) Tell("Вы пока ни с кем не познакомились");
        if (_noticeTime > 0) _noticeTime -= delta;
        if (_mark.Left > 0) _mark.Left -= delta;
        game.Battle.SetCheats(CheatSettings.Chosen); TickOrders(); Alerts.Tick();
        if (Alerts.PeaceBroken && game.Speed > 1) { SetSpeed(1); Tell("Вас атакуют: скорость ×1"); }
        if (_placeAgain is { } again)
        {   // Shift with a building: the same tool once more. A refused place keeps the tool by itself.
            _placeAgain = null;
            if (!game.PlacingBuilding && game.Battle.Find(again.Producer) is { Alive: true } producer) { game.SelectOne(producer.Id); again.Start(); }
        }
        if (MapActive && Returns.Tick()) Tell("Игра сохранена, вернуться: F8");
    }

    /// <summary>The bar of health is shown for the hurt and the selected ones, with Alt for all the player sees.</summary>
    public bool ShowsHealth(SkirmishActor a, bool all) => a.Alive && a.MaxHealth > 0 && !Skirmish.IsHidden(a) && game.Explored(a.Cell)
        && (a.Team == 0 || !game.Battle.HiddenFrom(a, game.Battle.Rules.PlayerSlot)) && (all || a.Health < a.MaxHealth || game.Selection.Contains(a.Id));
    public override void _Draw()
    {
        if (!game.ReadyToPlay || game.CampaignMapOpen) return;
        if (_mark.Left > 0) { float t = (float)(_mark.Left / .6); DrawArc(_mark.At, 6 + 12 * t, 0, Mathf.Tau, 32, new Color(_mark.Color, t), 2, true); DrawCircle(_mark.At, 2.5f, new Color(_mark.Color, t)); }
        foreach (uint id in game.Selection.Concat(Producers.Team().Skip(1).Select(a => a.Id))) if (game.Battle.Find(id) is { } producer && Rally.Of(id) is { } point) DrawRally(producer.Position, (Vector2)point * 32 + Vector2.One * 16);
        foreach (var other in Producers.Team().Skip(1)) DrawFrame(game.Battle.Bounds(other).Grow(4));
        DrawChains();
        bool all = Input.IsKeyPressed(Key.Alt); var view = game.VisibleWorld().Grow(64);
        foreach (var a in game.DrawnObjects.Where(a => view.HasPoint(a.Position) && ShowsHealth(a, all)))
        {
            float width = a.Structure ? 56 : 22, share = Mathf.Clamp((float)a.Health / a.MaxHealth, 0, 1);
            var top = a.Structure ? new Vector2(a.Position.X, game.Battle.Bounds(a).Position.Y - 6) : a.Position - new Vector2(0, 24);
            DrawRect(new Rect2(top - new Vector2(width / 2 + 1, 1), new Vector2(width + 2, 5)), new Color(0, 0, 0, .75f));
            DrawRect(new Rect2(top - new Vector2(width / 2, 0), new Vector2(width * share, 3)), RemakePanel.HealthColor(share));
        }
    }
    /// <summary>The way of the selected units through the orders ahead of them. Units of one chain are drawn once, from the middle of them.</summary>
    private void DrawChains()
    {
        var drawn = new HashSet<OrderChain.Step>(ReferenceEqualityComparer.Instance);
        foreach (uint id in game.Selection)
        {
            var steps = Chain.Ahead(id); if (steps.Count == 0 || !drawn.Add(steps[0])) continue;
            var units = game.Selection.Where(u => Chain.Ahead(u) is [var first, ..] && ReferenceEquals(first, steps[0])).Select(game.Battle.Find).OfType<SkirmishActor>().ToList();
            var from = units.Aggregate(Vector2.Zero, (sum, a) => sum + a.Position) / Math.Max(1, units.Count); int number = 1;
            foreach (var step in steps)
            {
                var to = game.Battle.Find(step.Target)?.Position ?? (Vector2)step.Cell * 32 + Vector2.One * 16; var color = Chain.Patrols(id) ? new Color("ffd36b") : step.Kind is OrderChain.Kind.March or OrderChain.Kind.Strike ? new Color("ff7a5a") : new Color("8fe09a");
                var start = number == 1 ? from : from.MoveToward(to, 9); var end = to.MoveToward(from, 9);
                DrawDashedLine(start, end, new Color(0, 0, 0, .5f), 3, 8); DrawDashedLine(start, end, color, 1.5f, 8); DrawCircle(to, 8, new Color(0, 0, 0, .65f)); DrawArc(to, 8, 0, Mathf.Tau, 24, color, 1.5f, true);
                DrawString(ThemeDB.FallbackFont, to + new Vector2(-8, 4), number++.ToString(), HorizontalAlignment.Center, 16, 11, Colors.White); from = to;
            }
        }
    }
    /// <summary>The corners around a building that takes the orders with the selected one.</summary>
    private void DrawFrame(Rect2 r)
    {
        var color = new Color("58e05a"); float arm = Math.Min(14, r.Size.X / 4);
        foreach (var (at, x, y) in new[] { (r.Position, 1, 1), (new Vector2(r.End.X, r.Position.Y), -1, 1), (new Vector2(r.Position.X, r.End.Y), 1, -1), (r.End, -1, -1) }) { DrawLine(at, at + new Vector2(arm * x, 0), color, 1.5f); DrawLine(at, at + new Vector2(0, arm * y), color, 1.5f); }
    }
    private void DrawRally(Vector2 from, Vector2 to)
    {
        var color = new Color("ffd36b"); DrawDashedLine(from, to, new Color(0, 0, 0, .5f), 3, 10); DrawDashedLine(from, to, color, 1.5f, 10);
        DrawArc(to, 7, 0, Mathf.Tau, 24, color, 1.5f, true); DrawLine(to, to - new Vector2(0, 26), new Color("5a3416"), 2.5f);
        DrawColoredPolygon([to - new Vector2(0, 26), to - new Vector2(-16, 21), to - new Vector2(0, 15)], new Color("d8402c"));
    }
}
