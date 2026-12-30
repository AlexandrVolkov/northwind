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
    public Foreman Foreman { get; private set; } = null!;
    public OrderChain Chain { get; private set; } = null!;
    public Trek Trek { get; } = new(game);
    public LeftNotes Left { get; } = new(game);
    public Plans Plans => _plans ??= new(game, Rebuild);
    private Plans? _plans;
    public MapMarks Marks { get; } = new(game);
    public Alarm Alarm { get; } = new(game);
    public CarefulHero Careful => _careful ??= new(game, Marches);
    private CarefulHero? _careful;
    public Rebuild Rebuild { get; } = new(game);
    public Gates Gates { get; } = new(game);
    public Shades Shades { get; private set; } = null!;
    public HermitLand Lands { get; } = new(game);
    public void RingAlarm() { bool was = Alarm.On; string? told = Alarm.Toggle(); if (Alarm.On != was) Gates.Alarm(Alarm.On); Tell(told ?? "Без замка некуда бежать"); }
    public void TurnGates(bool auto) { if ((auto ? Gates.Auto() : Gates.Toggle()) is { } told) { game.InterfaceSound(SkirmishMain.OrderSound); Tell(told); } }
    /// <summary>The right button on a building of an enemy strikes it, «Захватить» is off until the key is pressed again.</summary>
    public bool Smash { get; private set; }
    /// <summary>What the right button does with the thing under the pointer; the building may be captured or struck.</summary>
    public (string Text, bool Either) RightClick(SkirmishActor target)
    {
        var b = game.Battle; var own = game.Selection.Select(b.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false }).ToList(); if (own.Count == 0) return ("", false); byte kind = b.PlayerObjectClass(target); bool peace = (kind & 3) == 2;
        if (b.IsLocalLegend(target)) return own.TrueForAll(a => a.Worker && !b.CanFell(a)) ? ("", false) : ("Атаковать местную легенду", false); // C167
        bool take = (kind & 0x10) != 0 && Panel.Commands.Card().Exists(c => c.Slot is { Mode: 6 });
        if (take && !Smash) return (peace ? "Народ мирный: захватить нельзя" : "Захватить", true);
        if (!b.Attackable(target) || own.TrueForAll(a => a.Worker && !b.CanFell(a))) return ("", false); return (peace ? "Начать войну: два щелчка" : take ? "Сломать" : "Атаковать", take);
    }
    /// <summary>The window «В поход» is open.</summary>
    public bool TrekOpen { get; private set; }
    public void ShowTrek(bool open) { SettingsPage = null; ReturnList = null; JournalPage = null; BribeOpen = false; TrekOpen = open && Trek.Prepare(); }
    public RemakePanel Panel { get; private set; } = null!;
    public Alerts Alerts { get; } = new(game);
    public ReturnPoints Returns { get; } = new(game);
    /// <summary>The time stands and orders are taken (the key Pause).</summary>
    public bool Halted { get; set; }
    /// <summary>The window of the saves is open (F8): the three autosaves at most, then the six places of the player. The time stands meanwhile.</summary>
    public List<ReturnPoints.Point>? ReturnList { get; private set; }
    private Image? _look;
    public void ToggleReturns()
    {
        Replacing = -1; SettingsPage = null; JournalPage = null; TrekOpen = BribeOpen = false; if (ReturnList != null) { ReturnList = null; return; }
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
    public static readonly float[] Speeds = [.5f, 1, 2, 4];
    public static string SpeedName(float speed) => speed < 1 ? "×½" : $"×{speed:0}";
    public void SetSpeed(float speed) => game.TakeSpeed(speed);
    /// <summary>+ and −: the next speed of the row.</summary>
    private void StepSpeed(int step) { int at = Array.FindLastIndex(Speeds, s => s <= game.Speed + .01); SetSpeed(Speeds[Math.Clamp(at + step, 0, Speeds.Length - 1)]); Tell($"Скорость {SpeedName(game.Speed)}"); }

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
        Tell(next >= kinds.Count ? "Весь отряд" : $"{chosen[0].Source.TemplateName}: {chosen.Count}, дальше: {KeySettings.Name("kinds")}"); return true;
    }
    private uint _lastIdle; private int _lastNumber = -1; private ulong _lastPress; private double _diplomacy;

    public Pointer Pointer { get; private set; } = null!;
    public override void _Ready()
    {
        ProcessMode = ProcessModeEnum.Always; Chain = new OrderChain(game, Marches); Foreman = new Foreman(game, Chain, Marches); game.FastDraw = true; game.Hud.PanelHidden = true; game.RuinsUnder = true; Traces = new Traces(game); game.GroundDrawn = Traces.Draw; game.MapCovered = at => Panel.Covers(at); game.OrderNoted = NoteOrder; game.CursorHint = () => Panel.Covers(GetViewport().GetMousePosition()) ? null : SignAt(game.GetGlobalMousePosition()); Motion = new Motion(game); game.Drift = Motion.Of; game.Pictures = new HdPictures(); Journal = new Chronicle(game); Alerts.Heard = Journal.Note; Statistics = new(game, Book) { Told = Journal.Note }; game.WorldReopened = Statistics.Reopen; game.KeepExtra = KeepState; game.KeepMapExtra = () => MapState().Write(); game.MapExtraLoaded = line => RestoreMap(RemakeState.Read(line)); CheatSettings.Set(game.Battle.Cheats); DisplaySettingsWindow.Extra = ("Читы", CheatSettings.Rows); TreeExiting += () => DisplaySettingsWindow.Extra = null; game.ExtraLoaded = line => { CheatSettings.Set(game.Battle.Cheats); RestoreState(line); ShowSummary(RemakeSettings.On("summary")); }; game.Loudness = Volume.Share; if (game.LoadedExtra != null) RestoreState(game.LoadedExtra); game.LetterScrolling = false;   // G195
        // Under the layer 2 of the port: its windows and its cursor stay in front of the panel.
        Shades = new Shades(game, this); AddChild(Shades); var layer = new CanvasLayer { Layer = 1 }; AddChild(layer); Panel = new RemakePanel(game, this); layer.AddChild(Panel); Panel.Commands.OpenTrek = () => ShowTrek(true); Panel.Commands.Tell = Tell; Trek.Tell = Tell; Plans.Tell = Tell; Careful.Tell = Tell; Lands.Tell = Tell;
        var above = new CanvasLayer { Layer = 6 }; AddChild(above); above.AddChild(new LeftBoard(game, Left));   // over the map of the campaign (5)
        var top = new CanvasLayer { Layer = 90 }; AddChild(top); Pointer = new Pointer(game, this); top.AddChild(Pointer);   // over every window, under the fading (100)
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
        game.MessageMouse = Panel.BribeOffered && Panel.BribeButton.HasPoint(Panel.ToLayout(GetViewport().GetMousePosition())) || MapActive && Panel.Covers(GetViewport().GetMousePosition()) || game.ToMessageScreen(game.ToHud(GetViewport().GetMousePosition())) is var p && OriginalHud.DiplomacyButton.HasPoint(p) ? (0u, 639, 0) : null;
    }

    /// <summary>The map takes orders: no window, pause, tool or campaign map in front of it.</summary>
    public bool MapActive => game.ReadyToPlay && !game.Battle.Paused && game.Battle.Outcome == "" && !game.CampaignMapOpen && !game.Hud.MenuOpen
        && !game.ManuscriptOpen && !game.InventoryActive && game.LabDialog == null && game.Messages is not { Open: true };
    /// <summary>A building or a line of the castle's or the factory's list is in the hand; the castle of the leader and the pit of a worker are single.</summary>
    private bool Building => game.PlacingBuilding && !game.PlacingLeader || game.PlacingBridge;
    private bool ToolArmed => game.PlacingBuilding || game.PlacingBridge || game.PendingOrder != 0 || Panel.Commands.Aiming != null;

    /// <summary>The empty workers without a job, in the order of the world.</summary>
    public List<SkirmishActor> IdleWorkers()
    {
        if (Alarm.On) return [];
        var list = new List<SkirmishActor>();
        var actors = game.Battle.Actors;
        for (int i = 0; i < actors.Count; i++) if (Foreman.Idle(actors[i])) list.Add(actors[i]);
        return list;
    }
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
        if (unit.Turncoat) return SelectTurncoats();
        if (unit is not { Team: 0, Alive: true, Structure: false }) return false;
        ControlGroups.SelectUnits(game, game.Battle.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && a.Source.TemplateFile == unit.Source.TemplateFile
            && a.Source.TemplateName == unit.Source.TemplateName && view.HasPoint(a.Position)).Select(a => a.Id).ToList());
        return true;
    }

    /// <summary>The key of the things once more, or a click beside them, closes their window (the original knows only Esc and the right button).</summary>
    private bool LeaveThings(InputEvent e)
    {
        if (game.InventoryWindow is not { State: 0xb } || game.Battle.Paused || game.Hud.MenuOpen) return false;
        bool leave = e is InputEventKey { Pressed: true, Echo: false } key && key.PhysicalKeycode == KeySettings.Of("I") || e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } click && !game.Hud.InventoryRowAt(game.ToHud(click.Position));
        if (leave) game.CloseInventory(); return leave;
    }
    public override void _UnhandledInput(InputEvent e)
    {
        if (e is InputEventKey { Pressed: true, Echo: false } stop && Binding == null && KeySettings.Everywhere(stop.PhysicalKeycode) == "pause" && game.ReadyToPlay && (MapActive || game.Battle.Paused)) { if (game.Battle.Paused) game.TogglePause(); else Halted = !Halted; GetViewport().SetInputAsHandled(); return; }
        if (LeaveThings(e)) { GetViewport().SetInputAsHandled(); return; }
        if (!MapActive) return;
        if (SummaryOpen && e is InputEventKey { Pressed: true } or InputEventMouseButton { Pressed: true } && SummaryOpen) { ShowSummary(false); GetViewport().SetInputAsHandled(); return; }
        if (SettingsPage != null && e is InputEventKey { Pressed: true } pressed)
        {   // the window has the keyboard: a key for the chosen action, or the way out
            if (!pressed.Echo && pressed.PhysicalKeycode is not (Key.Shift or Key.Ctrl or Key.Alt or Key.Meta))
            {
                if (pressed.PhysicalKeycode == Key.Escape) { if (Binding != null) Binding = null; else SettingsPage = null; }
                else if (Binding is { } id) { if (KeySettings.Bind(id, pressed.PhysicalKeycode) is { } why) Tell(why); else Binding = null; }
                else if (KeySettings.Everywhere(pressed.PhysicalKeycode) == "settings") SettingsPage = null;
            }
            GetViewport().SetInputAsHandled(); return;
        }
        if (WindowOpen && Outside(e)) { GetViewport().SetInputAsHandled(); return; }
        bool taken = false;
        if (e is InputEventKey { Pressed: true, Echo: false, AltPressed: false, MetaPressed: false } key)
        {
            int place = (int)key.PhysicalKeycode - (int)Key.F5; int number = (int)key.PhysicalKeycode - (int)Key.Key0;
            if (number is >= 1 and <= ControlGroups.Count) taken = key.CtrlPressed ? Groups.Assign(game, number, [.. Producers.Team().Select(a => a.Id)]) : key.ShiftPressed ? Groups.Join(game, number) : UseGroup(number);
            else if (place is >= 0 and < 4 && (key.CtrlPressed || key.ShiftPressed)) { UsePlace(place, key.CtrlPressed); taken = true; }
            else if (key.CtrlPressed) taken = key.PhysicalKeycode is not (Key.A or Key.Ctrl or Key.F10 or Key.F11);   // Ctrl+A chooses the whole army; the port takes the other letters and F1…F4 for its own keys, Ctrl or not
            else if (key.PhysicalKeycode == Key.Escape && (ReturnList != null || JournalPage != null || TrekOpen || BribeOpen)) { ReturnList = null; JournalPage = null; TrekOpen = BribeOpen = false; taken = true; }
            else if (key.PhysicalKeycode == Key.Escape && (Panel.HousesOpen || Panel.NeighboursOpen || Panel.WorkersOpen) && !ToolArmed) { Panel.HousesOpen = Panel.NeighboursOpen = Panel.WorkersOpen = false; taken = true; }   // G190, G191
            else if (key.PhysicalKeycode == Key.Escape && Panel.Commands.Aiming != null) { Panel.Commands.Aiming = null; taken = true; }
            else if (KeySettings.Everywhere(key.PhysicalKeycode) is { } act) taken = Do(act);
            else if (key.PhysicalKeycode == Key.F4 || KeySettings.Moved(key.PhysicalKeycode)) taken = true;   // F4: the port opens the map with it, here that is one of the cheats; a key the player has moved must not reach the port
            else if (key.PhysicalKeycode is >= Key.A and <= Key.Z) { if (!Panel.Commands.PressKey(((char)key.PhysicalKeycode).ToString(), key.ShiftPressed) && key.PhysicalKeycode == KeySettings.Of("B")) OpenBuildings(); taken = true; }   // the letters belong to the card: R does not restart the mission here
            else if (key.PhysicalKeycode == Key.Period) { NextIdleWorker(); taken = true; }
            else if (key.PhysicalKeycode == Key.F10) { game.Hud.MenuOpen = true; taken = true; }
        }
        else if (e is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: true } click && (click.DoubleClick || click.CtrlPressed) && !ToolArmed && game.MapScreenRect.HasPoint(click.Position)
            && game.Pick(GetViewport().GetCanvasTransform().AffineInverse() * click.Position) is { } unit) taken = SelectSameKind(unit);
        else if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left or MouseButton.Right } order && game.MapScreenRect.HasPoint(order.Position))
            taken = OrderAt(GetViewport().GetCanvasTransform().AffineInverse() * order.Position, order.ButtonIndex, order.CtrlPressed, order.ShiftPressed);
        else if (e is InputEventKey { Pressed: false, PhysicalKeycode: Key.Shift } && _chaining) { _chaining = false; game.CancelOrder(); }   // the tool stays only while Shift is held
        if (taken) GetViewport().SetInputAsHandled();
    }
    /// <summary>The input a window over the game keeps from the map: every key but those of the windows, the saves and the menu, and the clicks beside the window.</summary>
    private static bool Outside(InputEvent e) => e is InputEventMouseButton { Pressed: true } || e is InputEventKey { Pressed: true } key
        && !(key.PhysicalKeycode is Key.Escape or Key.F5 or Key.F9 or Key.F10 or Key.F11 && !key.CtrlPressed && !key.ShiftPressed || KeySettings.Everywhere(key.PhysicalKeycode) is "saves" or "journal" or "settings" or "graphics" && !key.CtrlPressed && !key.ShiftPressed);
    /// <summary>B without units: the buildings of the castle, and the view stays where it is.</summary>
    public bool OpenBuildings()
    {
        if (game.Battle.PlayerCastle is not { Alive: true, Team: 0 } castle || game.Selection.Select(game.Battle.Find).Any(a => a is { Team: 0, Alive: true, Structure: false })) return false;
        game.CancelOrder(); game.SelectOne(castle.Id); return true;
    }
    /// <summary>What a key does everywhere (<see cref="KeySettings"/>).</summary>
    private bool Do(string act)
    {
        switch (act)
        {
            case "hero": SelectHero(); break;
            case "army": game.SelectArmy(); break;
            case "worker": NextIdleWorker(); break;
            case "castle": game.SelectCastle(); break;
            case "event": if (!Alerts.Jump()) Tell("Событий пока не было"); break;
            case "alarm": RingAlarm(); break;
            case "houses": Panel.HousesOpen = !Panel.HousesOpen; if (Panel.HousesOpen) Panel.NeighboursOpen = Panel.WorkersOpen = false; break;   // G190, G191
            case "neighbours": Panel.NeighboursOpen = !Panel.NeighboursOpen; if (Panel.NeighboursOpen) Panel.HousesOpen = Panel.WorkersOpen = false; break;   // G190, G191
            case "workers": Panel.WorkersOpen = !Panel.WorkersOpen; if (Panel.WorkersOpen) Panel.HousesOpen = Panel.NeighboursOpen = false; break;   // G191
            case "gates": TurnGates(false); break;
            case "tribute": Panel.TakeTribute(); break;
            case "swap": Smash = !Smash; Tell(Smash ? "Правая кнопка ломает здания" : "Правая кнопка захватывает здания"); break;
            case "keys": break;   // held: RemakePanel.DrawKeys
            case "kinds": return NextKind();   // one kind only: the campaign map, as in the port
            case "faster": StepSpeed(1); break;
            case "slower": StepSpeed(-1); break;
            case "map": game.ToggleCampaignMap(); break;
            case "journal": ToggleJournal(); break;
            case "graphics": RemakeSettings.Set(hd: !RemakeSettings.Hd); Tell(RemakeSettings.Hd ? "Графика в высоком разрешении" : "Графика 1999 года"); break;
            case "saves": ToggleReturns(); break;
            case "settings": ToggleSettings(); break;
        }
        return true;
    }
    public Motion Motion { get; private set; } = null!;
    /// <summary>The open page of the window «Настройки»; null: closed. The time stands meanwhile.</summary>
    public int? SettingsPage { get; set; }
    /// <summary>The action that waits for its new key.</summary>
    public string? Binding { get; set; }
    public void ToggleSettings() { Binding = null; ReturnList = null; JournalPage = null; TrekOpen = BribeOpen = false; SettingsPage = SettingsPage == null ? 0 : null; }
    public bool WindowOpen => ReturnList != null || SettingsPage != null || JournalPage != null || TrekOpen || BribeOpen || SummaryOpen;
    public Chronicle Journal { get; private set; } = null!;
    public Statistics Statistics { get; private set; } = null!;
    /// <summary>The listener of the battle: a method of this node, so the image of the world does not keep it.</summary>
    private void Book(LedgerLine line) { Statistics.Write(line); Traces.Note(line); }
    public Traces Traces { get; private set; } = null!;
    /// <summary>Whose statistics the page shows (−1: the player's), and whether of the whole campaign.</summary>
    public int CountsOf { get; set; } = -1;
    public bool CountsAll { get; set; }
    /// <summary>The open page of the window «Журнал»; null: closed.</summary>
    public int? JournalPage { get; private set; }
    /// <summary>How many lines from the newest the page is scrolled.</summary>
    public int JournalScroll { get; set; }
    public void ShowJournal(int? page) { SettingsPage = null; ReturnList = null; TrekOpen = BribeOpen = false; JournalPage = page; JournalScroll = 0; }
    public void ToggleJournal() => ShowJournal(JournalPage == null ? 0 : null);
    private string KeepState() { var kept = MapState(); kept.Journal = Journal.Entries; kept.Counts = Statistics.Counts; kept.Way = Trek.Keep(); kept.Left = Left.Keep(); return kept.Write(); }
    /// <summary>What belongs to this map alone: it waits there until the leader is back.</summary>
    private RemakeState MapState() => new() { Groups = Groups.Keep(game.Battle), Rally = Rally.Keep(), Repeats = Producers.Keep(), Marches = Marches.Keep(), Chains = Chain.Keep(), Alarm = Alarm.Keep(), Stocks = Producers.KeepStocks(), Lost = Rebuild.Keep(), Plans = Plans.Keep(), Crew = Plans.KeepCrew(), Gates = Gates.Keep(), Jobs = Foreman.Keep(),
        Views = _placesOf == game.Battle ? [.. _places.Select((p, k) => (p, k)).Where(v => v.p != null).Select(v => new RemakeState.View(v.k, v.p!.Value.X, v.p.Value.Y))] : [] };
    private void RestoreState(string? line)
    {
        var kept = RemakeState.Read(line); Smash = false; CountsOf = -1; CountsAll = false; Journal.Restore(kept.Journal); RestoreMap(kept); Statistics.Restore(kept.Counts); Trek.Restore(kept.Way); Left.Restore(kept.Left);
    }
    private void RestoreMap(RemakeState kept)
    {
        Groups.Restore(game.Battle, kept.Groups); Rally.Restore(kept.Rally); Producers.Restore(kept.Repeats); Marches.Restore(kept.Marches); Chain.Restore(kept.Chains); Alarm.Restore(kept.Alarm); Producers.RestoreStocks(kept.Stocks); Rebuild.Restore(kept.Lost); Plans.Restore(kept.Plans); Plans.RestoreCrew(kept.Crew); Gates.Restore(kept.Gates); Foreman.Restore(kept.Jobs);
        _placesOf = game.Battle; Array.Clear(_places); foreach (var view in kept.Views.Where(v => v.Number is >= 0 and < 4)) _places[view.Number] = new(view.X, view.Y);
    }
    private bool _chaining; private (Action Start, uint Producer)? _placeAgain;
    /// <summary>The helpers that give orders of their own. The chain looks first at what the player ordered and gives its next step last.</summary>
    public void TickOrders() { Chain.ReadOrders(); Marches.Tick(); Rally.Tick(); Trek.Tick(); Alarm.Tick(); Foreman.Rest = Alarm.On; Foreman.Tick(); Rebuild.Tick(); Plans.Rest = Alarm.On; Plans.Tick(); Careful.Tick(); Lands.Tick(); Chain.Tick(); Producers.Tick(); }
    private static Vector2I CellOf(Vector2 world) => new((int)MathF.Floor(world.X / 32), (int)MathF.Floor(world.Y / 32));
    /// <summary>The clicks the port has no order for: «Атаковать» on the ground goes there fighting, the right button with a producer selected sets its rally point, the far end of a patrol, and with Shift every order that comes after the others.
    /// <paramref name="ground"/> takes the place for ground whoever stands there (Ctrl, the small map).</summary>
    public bool OrderAt(Vector2 world, MouseButton button, bool ground = false, bool queue = false)
    {
        if (!MapActive) return false;
        if (AimSkill(world, button)) return true;
        if (!ToolArmed && !ground && Rebuild.At(world) is { } lost && game.Pick(world) == null)
        {
            if (button == MouseButton.Left) { if (Rebuild.Order(lost) is { } why) Tell(why); else { game.InterfaceSound(SkirmishMain.SiteSound); Tell($"Строится снова: {lost.Title}"); } return true; }
            if (!game.Selection.Any(id => game.Battle.Find(id) is { Team: 0, Structure: false })) { Rebuild.Drop(lost); return true; }
        }
        if (button == MouseButton.Left && game.PlacingBuilding && !game.PlacementClear(CellOf(world)) && Plans.Take(CellOf(world))) { game.InterfaceSound(SkirmishMain.SiteSound); return true; }   // the tool stays in the hand
        if (button == MouseButton.Right && !ToolArmed && !ground && Plans.At(world) is { } plan && game.Pick(world) == null && !game.Selection.Any(id => game.Battle.Find(id) is { Team: 0, Structure: false })) { Plans.Drop(plan); return true; }
        if (button == MouseButton.Left && Building) { _placeAgain = Panel.Commands.LastPlacement; return false; }   // the port places it
        if (button == MouseButton.Left && Panel.Commands.Aim is UnitAct.Retreat or UnitAct.Form)
        {
            bool back = Panel.Commands.Aim == UnitAct.Retreat; if (back) AttackMove.LeaveSquads(game.Battle, game.Selection.Select(game.Battle.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Structure: false }));
            if (back ? game.Battle.Retreat(game.Selection, CellOf(world)) : Formation.Order(game.Battle, game.Selection, CellOf(world))) { game.InterfaceSound(SkirmishMain.OrderSound); Mark(world, new Color(back ? "8fc7ff" : "ffd36b")); } else Tell("Туда не пройти");
            game.CancelOrder(); return true;
        }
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
            if (Chain.Add(game.Selection, step)) { game.InterfaceSound(SkirmishMain.OrderSound); Mark(world, new Color(step.Kind is OrderChain.Kind.March or OrderChain.Kind.Strike ? "ff6a4a" : "7fe08a"), step.Kind == OrderChain.Kind.Timber); } else Tell("Этот приказ в цепочку не добавить");
            if (button == MouseButton.Left) _chaining = true; return true;
        }
        if (button == MouseButton.Left && game.PendingOrder == 3)
        {
            if (!ground && game.Pick(world) is { } target && game.Battle.Attackable(target)) return false;   // the order of the port
            if (Panel.Commands.Turncoats().Count > 0) { Tell("Оборотням укажите, кого бить"); return true; }
            if (Marches.Order(game.Selection, CellOf(world))) { game.InterfaceSound(SkirmishMain.OrderSound); Mark(world, new Color("ff6a4a")); }
            else Tell("Туда не пройти");
            game.CancelOrder(); return true;
        }
        if (Smash && button == MouseButton.Right && !ToolArmed && !ground && game.Pick(world) is { } prey && RightClick(prey) is { Text: not "", Either: true })
        {
            AttackMove.LeaveSquads(game.Battle, game.Selection.Select(game.Battle.Find).OfType<SkirmishActor>()); if (game.Battle.Attack(game.Selection, prey.Id)) Mark(world, new Color("ff6a4a")); game.InterfaceSound(SkirmishMain.OrderSound); return true;
        }
        if (button == MouseButton.Right && !ToolArmed && game.Selection.Count == 1 && game.Battle.Find(game.Selection.Single()) is { } producer && RallyPoints.Produces(producer))
        {
            if (!Rally.Set(producer, CellOf(world))) return false;
            foreach (var other in Producers.Team().Skip(1)) if (Rally.Of(producer.Id) is { } point) Rally.Set(other, point); else Rally.Clear(other.Id);
            game.InterfaceSound(SkirmishMain.OrderSound); Mark(world, new Color("7fe08a")); if (Rally.Of(producer.Id) == null) Tell("Точка сбора снята"); return true;
        }
        return false;
    }
    private Skirmish? _giftsOf; private readonly int[] _giftRanks = new int[Skirmish.Gifts.Length];
    /// <summary>A skill of the leader has opened or grown with his experience.</summary>
    private void TickGifts()
    {
        var b = game.Battle; bool told = _giftsOf == b; _giftsOf = b; if (!b.Rules.HeroSkills || !b.HasPlayer) return;
        for (int k = 0; k < _giftRanks.Length; k++)
        {
            int rank = b.GiftRank(Skirmish.Gifts[k]), was = _giftRanks[k]; if (rank == was) continue; _giftRanks[k] = rank; if (!told || rank < was || rank == 0) continue;
            string name = Skirmish.SkillName(Skirmish.Gifts[k]); Tell(was == 0 ? $"Предводитель научился: «{name}»" : $"«{name}»: ступень {rank}");
        }
    }
    private static readonly Color Strike = new("ff6a4a"), Walk = new("7fe08a");
    private void Mark(Vector2 at, Color color, bool timber = false)
    {
        _mark = (at, color, .6);
        if (color != Strike) { _sign = timber ? (OriginalOrderCursor.Timber, .9) : (OriginalOrderCursor.Move, .7); return; }
        var target = game.Pick(at); _sign = (OriginalOrderCursor.For(2, target == null ? null : game.Battle.PlayerObjectClass(target)), .7);
    }
    /// <summary>The cursor of the order just given, the same as the tools of the panel have: the arrows of a walk, the skull of a strike.</summary>
    private ((ushort First, ushort Last) Family, double Left) _sign;
    private void NoteOrder(Vector2 at, int mode) { if (game.Selection.Any(id => game.Battle.Find(id) is { Team: 0, Alive: true, Structure: false })) Mark(at, mode == 2 ? Strike : Walk, mode == 4); }
    /// <summary>The cursor in place of the arrow: the order just given, then what the right button would strike.</summary>
    public (ushort First, ushort Last)? SignAt(Vector2 world)
    {
        if (!MapActive || WindowOpen) return null; if (_sign.Left > 0) return _sign.Family;
        return !ToolArmed && game.Pick(world) is { } foe && game.Explored(foe.Cell) && RightClick(foe).Text is "Атаковать" or "Сломать" or "Атаковать местную легенду" ? OriginalOrderCursor.For(2, game.Battle.PlayerObjectClass(foe)) : null; // C167
    }
    private (Vector2 At, Color Color, double Left) _mark;

    // C166: HordeForge is a journal order, applied with the other remake defaults.
    public override void _Process(double delta)
    {
        game.TimeStopped = Halted || WindowOpen; game.Hud.Visible = !WindowOpen || !MapActive;   // the letters of the port are drawn above the panel
        game.GlideScroll = RemakeSettings.Smooth; if (!game.ReadyToPlay) return;
        LeaveTalks(); Motion.Tick(); QueueRedraw(); if (DisplayServer.GetName() != "headless" || _diplomacy > 0) GiveMouse(); else game.MessageMouse = null;
        if (_diplomacy > 0 && (_diplomacy -= delta) <= 0 && game.Messages is not { Open: true }) Tell("Вы пока ни с кем не познакомились");
        if (_noticeTime > 0) _noticeTime -= delta;
        if (_mark.Left > 0) _mark.Left -= delta;
        if (_sign.Left > 0) _sign.Left -= delta;
        game.Battle.SetCheats(CheatSettings.Chosen); if (game.Battle.Outcome == "") { game.Battle.SetSlowMood(true); game.Battle.SetRoundShots(true); game.Battle.SetCarefulAim(true); game.Battle.SetLateRepair(true); game.Battle.SetLongPeace(true); game.Battle.SetWageMood(true); game.Battle.SetAlliesSpare(true); game.Battle.TakeGiftsInOrder(); game.Battle.TakeRichMines(); if (game.Battle.Rules.ChooseResearch) game.Battle.TakeQuickLab(); game.Battle.TakeHostile(); game.Battle.TakeHordeIncome(); game.Battle.TakeHordeForge(); game.Battle.TakeWildBeasts(); game.Battle.TakeEvenTax(); game.Battle.TakeCrowds(); game.Battle.TakeMillDetours(); game.Battle.TakeFeasts(); game.Battle.TakeTreaties(); game.Battle.TakeUnevenWaves(); game.Battle.TakePacks(); game.Battle.SetNoPeeking(RemakeSettings.On("peeking")); game.Battle.TakeMarchAlerts(); game.Battle.TakeWorkerPanel(); game.Battle.TakeBigPools(); game.Battle.TakeLongRoutes(); if (game.Battle.Rules.AiLevel > 0) { game.Battle.TakeOpenDoors(); game.Battle.TakeWarySites(); game.Battle.TakeTopAi(); game.Battle.TakeWideSites(); } game.Battle.SetAbsence(RemakeSettings.Absence); if (game.Battle.Rules.Grades) game.Battle.SetAutoGrades(RemakeSettings.AutoGrade); } TickOrders(); Journal.Tick(); Statistics.Tick(delta); Alerts.Tick(); Left.Tick();   // G190, G191, G193, G194
        game.Battle.SetCheats(CheatSettings.Chosen); if (game.Battle.Outcome == "") { game.Battle.SetSlowMood(true); game.Battle.SetRoundShots(true); game.Battle.SetCarefulAim(true); game.Battle.SetLateRepair(true); game.Battle.SetLongPeace(true); game.Battle.SetWageMood(true); game.Battle.SetAlliesSpare(true); game.Battle.TakeGiftsInOrder(); game.Battle.TakeRichMines(); if (game.Battle.Rules.ChooseResearch) game.Battle.TakeQuickLab(); game.Battle.TakeHostile(); game.Battle.TakeHordeIncome(); game.Battle.TakeHordeForge(); game.Battle.TakeWildBeasts(); game.Battle.TakeEvenTax(); game.Battle.TakeCrowds(); game.Battle.TakeMillDetours(); game.Battle.TakeFeasts(); game.Battle.TakeTreaties(); game.Battle.TakeUnevenWaves(); game.Battle.TakePacks(); game.Battle.SetNoPeeking(RemakeSettings.On("peeking")); game.Battle.TakeMarchAlerts(); game.Battle.TakeWorkerPanel(); if (game.Battle.Rules.AiLevel > 0) { game.Battle.TakeOpenDoors(); game.Battle.TakeWarySites(); game.Battle.TakeTopAi(); game.Battle.TakeWideSites(); } game.Battle.SetAbsence(RemakeSettings.Absence); if (game.Battle.Rules.Grades) game.Battle.SetAutoGrades(RemakeSettings.AutoGrade); } TickOrders(); Journal.Tick(); Statistics.Tick(delta); Alerts.Tick(); Left.Tick();   // G190, G191
        TickLegends(); // C167: journaled campaign encounters, with a soft occupied-save refusal.
        TickGifts(); TickTreaties(); TickSurvival();
        if (Alerts.PeaceBroken && game.Speed > 1) { SetSpeed(1); Tell("Вас атакуют: скорость ×1"); }
        if (_placeAgain is { } again)
        {   // the same tool once more, until the right button or Esc. A refused place and the first end of a line keep it by themselves.
            _placeAgain = null;
            if (!Building && game.Battle.Find(again.Producer) is { Alive: true } producer) { game.SelectOne(producer.Id); again.Start(); }
        }
        else if (!Building) Panel.Commands.ForgetPlacement();
        else if (Panel.Commands.LastPlacement is { } held && !game.Selection.Contains(held.Producer)) game.EndPlacement();   // the player has chosen somebody else
        if (MapActive && Returns.Tick()) Tell($"Игра сохранена, вернуться: {KeySettings.Name("saves")}");
    }

    /// <summary>The bar of health is shown for the hurt and the selected ones, with Alt for all the player sees.</summary>
    public bool ShowsHealth(SkirmishActor a, bool all) => a.Alive && a.MaxHealth > 0 && !Skirmish.IsHidden(a) && game.Explored(a.Cell)
        && (a.Team == 0 || !game.Battle.HiddenFrom(a, game.Battle.Rules.PlayerSlot)) && (all || a.Health < a.MaxHealth || game.Selection.Contains(a.Id));
    public double DrawMs;   // G195
    public override void _Draw()
    {
        if (!game.ReadyToPlay || game.CampaignMapOpen) return;
        long t0 = System.Diagnostics.Stopwatch.GetTimestamp();   // G195
        if (_mark.Left > 0) { float t = (float)(_mark.Left / .6); DrawArc(_mark.At, 6 + 12 * t, 0, Mathf.Tau, 32, new Color(_mark.Color, t), 2, true); DrawCircle(_mark.At, 2.5f, new Color(_mark.Color, t)); }
        var team = Producers.Team();
        foreach (uint id in game.Selection) if (game.Battle.Find(id) is { } producer && Rally.Of(id) is { } point) DrawRally(producer.Position, (Vector2)point * 32 + Vector2.One * 16);
        for (int i = 1; i < team.Count; i++)
        {
            var other = team[i];
            if (Rally.Of(other.Id) is { } point) DrawRally(other.Position, (Vector2)point * 32 + Vector2.One * 16);
            DrawFrame(game.Battle.Bounds(other).Grow(4));
        }
        var view = game.VisibleWorld().Grow(64);
        DrawLands(); DrawHome(view); DrawReach(); DrawChains(); DrawSite(); DrawLost(); DrawPlans(); DrawSkillMarks(); DrawFormation();
        bool all = Input.IsKeyPressed(Key.Alt);
        var visible = game.VisibleDrawn(view);   // G195: shared per-frame visible cache, zero LINQ
        DrawGrades(view, visible); DrawMasks(view); DrawCrews(view, visible);
        float vMinX = view.Position.X, vMinY = view.Position.Y, vMaxX = view.End.X, vMaxY = view.End.Y;
        var barBack = new Color(0, 0, 0, .75f);
        var b = game.Battle; int me = b.Rules.PlayerSlot; var sel = game.Selection;
        var ci = GetCanvasItem();
        for (int i = 0; i < visible.Count; i++)
        {
            var a = visible[i];
            if (!a.Alive || a.MaxHealth <= 0) continue;
            if (!all && a.Health >= a.MaxHealth && (sel.Count == 0 || !sel.Contains(a.Id))) continue;
            var pos = a.Position;
            if (pos.X < vMinX || pos.X > vMaxX || pos.Y < vMinY || pos.Y > vMaxY) continue;
            if (Skirmish.IsHidden(a) || !game.Explored(a.Cell) || (a.Team != 0 && b.HiddenFrom(a, me))) continue;
            float width = a.Structure ? 56 : 22, share = Mathf.Clamp((float)a.Health / a.MaxHealth, 0, 1);
            var top = a.Structure ? new Vector2(pos.X, b.Bounds(a).Position.Y - 6) : new Vector2(pos.X, pos.Y - 24);
            top += Motion.Of(a);
            RenderingServer.CanvasItemAddRect(ci, new Rect2(top.X - width / 2 - 1, top.Y - 1, width + 2, 5), barBack);
            RenderingServer.CanvasItemAddRect(ci, new Rect2(top.X - width / 2, top.Y, width * share, 3), RemakePanel.HealthColor(share));
        }
        DrawMs += (System.Diagnostics.Stopwatch.GetTimestamp() - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;   // G195
    }
    /// <summary>The levels of the buildings: up to three golden studs under the wall, and a ring that closes while the next one is made.</summary>
    private void DrawGrades(Rect2 view, IReadOnlyList<SkirmishActor> visible)
    {
        float vMinX = view.Position.X, vMinY = view.Position.Y, vMaxX = view.End.X, vMaxY = view.End.Y;
        for (int i = 0; i < visible.Count; i++)
        {
            var a = visible[i];
            if (!a.Structure || !a.Alive || (a.Grade <= 0 && a.GradeLeft <= 0)) continue;
            var pos = a.Position;
            if (pos.X < vMinX || pos.X > vMaxX || pos.Y < vMinY || pos.Y > vMaxY || !game.Explored(a.Cell)) continue;
            var box = game.Battle.Bounds(a); var at = new Vector2(pos.X - (Skirmish.MaxGrade - 1) * 4.5f, box.End.Y + 1);
            if (a.Grade > 0) for (int k = 0; k < Skirmish.MaxGrade; k++) { DrawCircle(at + new Vector2(9 * k, 0), 3.8f, new Color(0, 0, 0, .8f), true, -1, true); DrawCircle(at + new Vector2(9 * k, 0), 2.6f, k < a.Grade ? new Color("ffd36b") : new Color("5a4630"), true, -1, true); }
            if (a.Team != 0 || a.GradeLeft <= 0) continue;
            var ring = at + new Vector2(32, -1); DrawCircle(ring, 6, new Color(0, 0, 0, .75f), true, -1, true); DrawArc(ring, 4.5f, -Mathf.Pi / 2, -Mathf.Pi / 2 + Mathf.Tau * (float)game.Battle.GradeWork(a).Share, 20, new Color("ffd36b"), 2, true);
        }
    }
    /// <summary>Tests: a point of the world in place of the pointer.</summary>
    public Vector2? FrontAt { get; set; }
    private (Vector2I Cell, int Men, long Time, List<Formation.Place> Places) _formation;
    /// <summary>Where everybody would stand if the button were pressed now.</summary>
    private void DrawFormation()
    {
        if (Panel.Commands.Aim != UnitAct.Form) return; var cell = CellOf(FrontAt ?? GetGlobalMousePosition()); long now = game.Battle.UpdatesRun / 8;
        if (_formation.Places == null || _formation.Cell != cell || _formation.Men != game.Selection.Count || _formation.Time != now) _formation = (cell, game.Selection.Count, now, Formation.Plan(game.Battle, game.Selection, cell));
        foreach (var (unit, at) in _formation.Places!)
        {
            var c = (Vector2)at * 32 + Vector2.One * 16; var tone = new Color(unit.Hero ? "ffffff" : Fighter.Range(unit) > 1 ? "8fc7ff" : "ffd36b");
            DrawCircle(c, 9, new Color(tone, .25f), true, -1, true); DrawArc(c, 9, 0, Mathf.Tau, 20, tone, 1.5f, true);
        }
    }
    /// <summary>The way of the selected units through the orders ahead of them. Units of one chain are drawn once, from the middle of them.</summary>
    private void DrawChains()
    {
        if (game.Selection.Count == 0) return;   // G195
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
    /// <summary>The reach of the chosen towers (not of the men: the user, 27.12), and of a tower while its place is sought.</summary>
    public List<Reach.Circle> Reaches()
    {
        if (!RemakeSettings.Reach) return [];
        if (game.PlacingBuilding && game.PlacingTemplate is { TemplateIndex: 13 } tower && game.PlacingFactory)
        {
            var cell = CellOf(GetGlobalMousePosition()); if (Panel.Covers(GetViewport().GetMousePosition())) return [];
            var raw = game.MovingBuilding?.Parameters ?? Convert.FromHexString(tower.RawRecordHex); return [game.PlacingTower == TowerKind.Scout ? Reach.Sight(cell) : Reach.Area(new Vector2(cell.X, cell.Y) * 32 + Skirmish.TowerMiddle, raw, raw[0x72])];
        }
        return [.. game.Selection.Select(game.Battle.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Structure: true }).Select(Reach.Of).OfType<Reach.Circle>()];
    }
    private void DrawReach()
    {
        foreach (var line in Reach.Border(Reaches())) { DrawPolyline(line, new Color(0, 0, 0, .3f), 3, true); DrawPolyline(line, new Color("ffd36b", .6f), 1.5f, true); }
    }
    /// <summary>The ground under a building that is being placed: the cells it may and may not stand on, the reach of the castle and what is missing.</summary>
    private void DrawSite()
    {
        if (!game.PlacingBuilding || game.PlacingTemplate is not { } template || Panel.Covers(GetViewport().GetMousePosition())) return;
        var b = game.Battle; var cell = CellOf(GetGlobalMousePosition()); var size = new Vector2I(template.Construction.FootprintWidth, template.Construction.FootprintHeight); var first = cell - size / 2;
        bool clear = game.PlacementClear(cell), free = SiteCells(cell, template).TrueForAll(c => c.Free); bool clearing = !game.PlacingLeader && game.MovingBuilding == null && b.WantsClearing(template, cell, out _) && Rebuild.Kinds.Contains(template.TemplateIndex), waits = Waiting(cell, template, free); string why = clearing ? "Рабочие расчистят место" : WhyNot(cell, template, free) + (waits ? " · щелчок: построить, когда хватит" : "");
        foreach (var (at, ok) in SiteCells(cell, template))
        {
            bool later = clearing || waits; var color = b.Bush(at) && clearing ? RemakeSettings.Warn : ok && (clear || !free || later) ? RemakeSettings.Good : RemakeSettings.Bad; var r = new Rect2((Vector2)at * 32, new Vector2(32, 32)).Grow(-1); DrawRect(r, new Color(color, .34f)); DrawRect(r, new Color(color, .85f), false, 1);
        }
        if (b.NearCastleOnly(template) && !game.PlacingLeader) DrawBuildReach([.. b.ReachCentres(game.MovingBuilding)]);
        if (Lands.Building(cell) is { Length: > 0 } land && (clear || waits || clearing)) (why, waits, clear) = (why == "" ? land : $"{why} · {land}", true, false);
        if (clear || why == "") return;
        var place = new Vector2(first.X + size.X / 2f, first.Y) * 32 - new Vector2(150, 8); DrawStringOutline(ThemeDB.FallbackFont, place, why, HorizontalAlignment.Center, 300, 13, 4, Colors.Black); DrawString(ThemeDB.FallbackFont, place, why, HorizontalAlignment.Center, 300, 13, clearing || waits ? RemakeSettings.Warn.Lightened(.3f) : RemakeSettings.Bad.Lightened(.35f));
    }
    public static Color LandTone(HermitLand.Land land) => land.War ? RemakeSettings.Bad : land.Men || land.Builders ? new Color("c99bff") : new Color("9fd0c0");
    /// <summary>The border of the land of the hermits the player has met.</summary>
    private void DrawLands()
    {
        if (!RemakeSettings.On("land")) return; var view = game.VisibleWorld().Grow(64);
        foreach (var land in Lands.Lands())
        {
            var r = new Rect2((Vector2)land.Cells.Position * 32, (Vector2)land.Cells.Size * 32); if (!view.Intersects(r)) continue; var tone = new Color(LandTone(land), .75f); Vector2[] corners = [r.Position, new(r.End.X, r.Position.Y), r.End, new(r.Position.X, r.End.Y)];
            for (int k = 0; k < 4; k++) { DrawDashedLine(corners[k], corners[(k + 1) % 4], new Color(0, 0, 0, .35f), 4, 14); DrawDashedLine(corners[k], corners[(k + 1) % 4], tone, 2, 14); }
        }
    }
    /// <summary>Only the stores are missing: the place can be marked for later.</summary>
    private bool Waiting(Vector2I cell, TemplateEntry template, bool free) => free && !game.PlacingLeader && game.MovingBuilding == null && Rebuild.Kinds.Contains(template.TemplateIndex) && !game.PlacementClear(cell) && game.Battle.ProbeIndex(template.TemplateIndex, cell).Status == ConstructionPlacementStatus.Clear;
    /// <summary>The border of the settlement: the circles around the castle and the buildings joined into one line.</summary>
    private void DrawBuildReach((Vector2 Centre, float Radius)[] circles)
    {
        const int Parts = 120; var color = new Color("ffd36b", .45f);
        foreach (var (c, radius) in circles)
            for (int k = 0; k < Parts; k++)
            {
                var from = c + Vector2.Right.Rotated(k * Mathf.Tau / Parts) * radius; var to = c + Vector2.Right.Rotated((k + 1) * Mathf.Tau / Parts) * radius; var middle = (from + to) / 2;
                if (!circles.Any(o => (o.Centre != c || o.Radius != radius) && o.Centre.DistanceTo(middle) < o.Radius - 1)) DrawLine(from, to, color, 1.5f, true);
            }
    }
    /// <summary>The marked places and what they wait for.</summary>
    private void DrawPlans()
    {
        var tone = new Color("ffd36b");
        foreach (var plan in Plans.Places)
        {
            var r = Rebuild.Bounds(plan); bool over = !Panel.Covers(GetViewport().GetMousePosition()) && r.HasPoint(GetGlobalMousePosition()); DrawRect(r, new Color(tone, over ? .2f : .1f));
            Vector2[] corners = [r.Position, new(r.End.X, r.Position.Y), r.End, new(r.Position.X, r.End.Y)]; for (int k = 0; k < 4; k++) DrawDashedLine(corners[k], corners[(k + 1) % 4], new Color(tone, over ? 1 : .75f), 1.5f, 6);
            var at = new Vector2(r.GetCenter().X - 150, r.GetCenter().Y + 1); foreach (string text in over ? new[] { plan.Title, Plans.Waits(plan), "Правая кнопка: отменить" } : [plan.Title, Plans.Waits(plan)])
            { DrawStringOutline(ThemeDB.FallbackFont, at, text, HorizontalAlignment.Center, 300, 11, 4, new Color(0, 0, 0, .85f)); DrawString(ThemeDB.FallbackFont, at, text, HorizontalAlignment.Center, 300, 11, tone.Lightened(.4f)); at.Y += 14; }
        }
    }
    /// <summary>The cells of the building; like the port, it asks the fog only about the middle one.</summary>
    public List<(Vector2I At, bool Free)> SiteCells(Vector2I cell, TemplateEntry template)
    {
        int w = template.Construction.FootprintWidth, h = template.Construction.FootprintHeight; var first = cell - new Vector2I(w / 2, h / 2);
        return [.. Enumerable.Range(0, w * h).Select(k => first + new Vector2I(k % w, k / w)).Select(at => (at, game.Battle.Inside(cell) && game.Explored(cell) && game.Battle.BuildCellFree(template, at, game.MovingBuilding?.Id ?? 0)))];
    }
    /// <summary>Why a building cannot stand at the cell, in a few words.</summary>
    public string WhyNot(Vector2I cell, TemplateEntry template, bool free)
    {
        if (game.PlacementClear(cell)) return "";
        if (!free) return "Место занято или не подходит";
        if (game.MovingBuilding is { } house) return game.Battle.MissingResources(game.Battle.MovePrice(house)) is { Length: > 0 } lacks ? lacks : cell == house.Cell ? "Здание уже здесь" : Skirmish.IsMine(house) ? "Здесь нет руды" : "Слишком далеко от замка";
        if (!game.PlacingLeader && game.Battle.MissingResources(game.PlacingSmithy ? Skirmish.SmithyPrice : template.TemplateIndex == 13 ? game.Battle.TowerPrice(game.PlacingTower) : Skirmish.Price(template)) is { Length: > 0 } missing) return missing;
        return game.Battle.NearCastleOnly(template) && !game.PlacingLeader ? "Слишком далеко от замка" : "Здесь строить нельзя";
    }
    /// <summary>The places of the lost buildings; under the pointer the name and the price.</summary>
    private void DrawLost()
    {
        if (!RemakeSettings.On("rebuild")) return; var pale = new Color("e8dcc0");
        foreach (var lost in Rebuild.Places)
        {
            var r = Rebuild.Bounds(lost); bool over = !Panel.Covers(GetViewport().GetMousePosition()) && r.HasPoint(GetGlobalMousePosition()); DrawRect(r, new Color(pale, over ? .2f : .08f));
            Vector2[] corners = [r.Position, new(r.End.X, r.Position.Y), r.End, new(r.Position.X, r.End.Y)]; for (int k = 0; k < 4; k++) DrawDashedLine(corners[k], corners[(k + 1) % 4], new Color(pale, over ? 1 : .6f), 1.5f, 6);
            var at = new Vector2(r.GetCenter().X - 150, r.GetCenter().Y + 4); string text = lost.Title;
            if (over) { var p = Rebuild.Price(lost); text += $": {string.Join(", ", new[] { (p.First, "металл"), (p.Second, "дерево"), (p.Third, "золото"), (p.Fourth, "люди") }.Where(x => x.Item1 > 0).Select(x => $"{x.Item2} {x.Item1}"))}"; }
            DrawStringOutline(ThemeDB.FallbackFont, at, text, HorizontalAlignment.Center, 300, 11, 4, new Color(0, 0, 0, .8f)); DrawString(ThemeDB.FallbackFont, at, text, HorizontalAlignment.Center, 300, 11, new Color(pale, over ? 1 : .8f));
            if (over) { at.Y += 15; const string how = "Щелчок: построить снова. Правая кнопка: убрать"; DrawStringOutline(ThemeDB.FallbackFont, at, how, HorizontalAlignment.Center, 300, 10, 4, new Color(0, 0, 0, .8f)); DrawString(ThemeDB.FallbackFont, at, how, HorizontalAlignment.Center, 300, 10, pale); }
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
