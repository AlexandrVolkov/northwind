using Godot;
namespace Northwind.Remake;

/// <summary>What the remake adds to a mission of the port (docs/remake.md). It reads the world and gives the same orders a player could give, so the rules and the saves stay those of the port.</summary>
public partial class RemakeOverlay(SkirmishMain game) : Node2D
{
    /// <summary>For the engine, which needs a constructor without parameters.</summary>
    public RemakeOverlay() : this(null!) { }
    public ControlGroups Groups { get; } = new();
    private readonly VBoxContainer _column = new();
    private readonly Button _idle = new() { FocusMode = Control.FocusModeEnum.None };
    private readonly Button[] _groupButtons = new Button[ControlGroups.Count];
    private uint _lastIdle; private int _lastNumber; private ulong _lastPress;

    public override void _Ready()
    {
        ProcessMode = ProcessModeEnum.Always;
        var layer = new CanvasLayer { Layer = 3 }; AddChild(layer); layer.AddChild(_column);
        _column.MouseFilter = Control.MouseFilterEnum.Ignore; _column.AddThemeConstantOverride("separation", 6);
        _idle.Pressed += () => NextIdleWorker(); Style(_idle); _column.AddChild(_idle);
        for (int k = 0; k < _groupButtons.Length; k++)
        {
            int number = k + 1; var button = _groupButtons[k] = new Button { FocusMode = Control.FocusModeEnum.None };
            button.Pressed += () => UseGroup(number); Style(button); _column.AddChild(button);
        }
    }
    private static void Style(Button button)
    {
        button.AddThemeFontSizeOverride("font_size", 18); button.Alignment = HorizontalAlignment.Left; button.SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin;
        foreach (var (state, color) in new[] { ("normal", "2a1409"), ("hover", "4a2712"), ("pressed", "5d3417") })
        {
            var box = new StyleBoxFlat { BgColor = new Color(color, .88f), BorderColor = new Color("8a5a2a") };
            box.SetBorderWidthAll(2); box.SetCornerRadiusAll(5); box.ContentMarginLeft = box.ContentMarginRight = 12; box.ContentMarginTop = box.ContentMarginBottom = 5;
            button.AddThemeStyleboxOverride(state, box);
        }
        button.AddThemeColorOverride("font_color", new Color("f0dfc0"));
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
        if (!MapActive || !Groups.Recall(game, number)) return false;
        ulong now = Time.GetTicksMsec();
        if (_lastNumber == number && now - _lastPress < 400)
        {
            var members = Groups.Members(game.Battle, number);
            game.FocusWorld(members.Aggregate(Vector2.Zero, (sum, a) => sum + a.Position) / members.Count);
        }
        _lastNumber = number; _lastPress = now; return true;
    }
    /// <summary>All own units of the same kind in the view.</summary>
    public bool SelectSameKind(SkirmishActor unit)
    {
        if (unit is not { Team: 0, Alive: true, Structure: false }) return false;
        var view = game.VisibleWorld();
        ControlGroups.SelectUnits(game, game.Battle.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && a.Source.TemplateFile == unit.Source.TemplateFile
            && a.Source.TemplateName == unit.Source.TemplateName && view.HasPoint(a.Position)).Select(a => a.Id).ToList());
        return true;
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (!MapActive) return;
        bool taken = false;
        if (e is InputEventKey { Pressed: true, Echo: false, AltPressed: false, MetaPressed: false, ShiftPressed: false } key)
        {
            int number = (int)key.PhysicalKeycode - (int)Key.Key0;
            if (number is >= 1 and <= ControlGroups.Count) taken = key.CtrlPressed ? Groups.Assign(game, number) : UseGroup(number);
            else if (key.PhysicalKeycode == Key.Period && !key.CtrlPressed) taken = NextIdleWorker();
        }
        else if (e is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true, DoubleClick: true } click && !ToolArmed && game.MapScreenRect.HasPoint(click.Position)
            && game.Pick(GetGlobalMousePosition()) is { } unit) taken = SelectSameKind(unit);
        if (taken) GetViewport().SetInputAsHandled();
    }

    public override void _Process(double delta)
    {
        if (!game.ReadyToPlay) return;
        QueueRedraw(); _column.Visible = MapActive; if (!MapActive) return;
        _column.Position = game.MapScreenRect.Position + new Vector2(10, 10);
        int idle = IdleWorkers().Count; _idle.Visible = idle > 0; _idle.Text = $"Без дела: {idle}  [ . ]";
        for (int k = 0; k < _groupButtons.Length; k++)
        {
            var members = Groups.Members(game.Battle, k + 1); _groupButtons[k].Visible = members.Count > 0;
            if (members.Count > 0) _groupButtons[k].Text = $"{k + 1}   {(members.All(a => a.Source.TemplateName == members[0].Source.TemplateName) ? members[0].Source.TemplateName : "Отряд")} ×{members.Count}";
        }
    }

    /// <summary>The bar of health is shown for the hurt and the selected ones, with Alt for all the player sees.</summary>
    public bool ShowsHealth(SkirmishActor a, bool all) => a.Alive && a.MaxHealth > 0 && !Skirmish.IsHidden(a) && game.Explored(a.Cell)
        && (a.Team == 0 || !game.Battle.HiddenFrom(a, game.Battle.Rules.PlayerSlot)) && (all || a.Health < a.MaxHealth || game.Selection.Contains(a.Id));
    public override void _Draw()
    {
        if (!game.ReadyToPlay || game.CampaignMapOpen) return;
        bool all = Input.IsKeyPressed(Key.Alt); var view = game.VisibleWorld().Grow(64);
        foreach (var a in game.DrawnObjects.Where(a => view.HasPoint(a.Position) && ShowsHealth(a, all)))
        {
            float width = a.Structure ? 56 : 22, share = Mathf.Clamp((float)a.Health / a.MaxHealth, 0, 1);
            var top = a.Structure ? new Vector2(a.Position.X, game.Battle.Bounds(a).Position.Y - 6) : a.Position - new Vector2(0, 24);
            DrawRect(new Rect2(top - new Vector2(width / 2 + 1, 1), new Vector2(width + 2, 5)), new Color(0, 0, 0, .75f));
            DrawRect(new Rect2(top - new Vector2(width / 2, 0), new Vector2(width * share, 3)), new Color(share > .5f ? "7fd34a" : share > .25f ? "e6b43c" : "e0492f"));
        }
    }
}
