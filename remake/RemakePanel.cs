using Godot;
namespace Northwind.Remake;

/// <summary>The panel of the remake (docs/remake.md): the layout of StarCraft II in the carved wood of the original. Everything is laid out for a screen 1080 high and <see cref="Wide"/> wide and scaled to the window.
/// The pictures are those of the original, enlarged four times (<c>remake/art</c>).</summary>
public partial class RemakePanel(SkirmishMain game, RemakeOverlay overlay) : Control
{
    public RemakePanel() : this(null!, null!) { }
    private const string Art = "res://remake/art/";
    private const int Times = 4;
    private static readonly Color Ink = new("f2e2c4"), Dim = new("c9a877"), Edge = new("6b4120"), Bronze = new("a8702f"), Shine = new("eabf6e"), Dark = new("1b0b04"), Gold = new("ffd36b"), Well = new("0d0502b8"), CellBack = new("1a0b05");
    public RemakeCommands Commands { get; } = new(game, overlay.Producers);
    /// <summary>Screen points per point of the layout; the width of the screen in the layout.</summary>
    public float Unit { get; private set; } = 1;
    public float Wide { get; private set; } = 1920;
    private readonly Dictionary<int, InterfaceArmy> _armies = [];
    private readonly Dictionary<string, Texture2D> _art = [];
    private InterfaceAtlas _heroes = null!;
    private Font _font = null!, _bold = null!;
    private Vector2[] _outline = [];
    private bool _mapDrag;

    public override void _Ready()
    {
        SetAnchorsPreset(LayoutPreset.FullRect); MouseFilter = MouseFilterEnum.Stop; FocusMode = FocusModeEnum.None;
        TextureFilter = TextureFilterEnum.LinearWithMipmaps; TextureRepeat = TextureRepeatEnum.Enabled;
        var data = InterfaceData.Load(); foreach (var army in data.Armies) _armies[army.Army] = army; _heroes = data.HeroPortraits;
        _font = LoadFont("500"); _bold = LoadFont("800"); Arrange();
    }
    private static Godot.Collections.Dictionary Figures => new() { [TextServerManager.GetPrimaryInterface().NameToTag("lnum")] = 1 };   // figures of one height
    internal static FontVariation LoadFont(string weight) => new() { BaseFont = GD.Load<Font>($"{Art}alegreya-sans-cyrillic-{weight}.woff2"), Fallbacks = [new FontVariation { BaseFont = GD.Load<Font>($"{Art}alegreya-sans-latin-{weight}.woff2"), OpentypeFeatures = Figures }], OpentypeFeatures = Figures };
    private Texture2D Picture(string name) => _art.TryGetValue(name, out var known) ? known : _art[name] = GD.Load<Texture2D>(Art + name + ".webp");

    // ---- the layout ----
    public Rect2 MiniRect => new(28, 802, 264, 264);
    public Rect2 IdleRect => new(8, 706, 66, 56);
    public Rect2 HeroRect => new(8, 640, 66, 60);
    /// <summary>The switch of the careful leader at the corner of his portrait.</summary>
    public Rect2 CarefulRect => new(78, 640, 30, 30);
    /// <summary>«Тревога», while there are workers.</summary>
    public Rect2 AlarmRect => new(8, 586, 66, 48);
    /// <summary>All the gates at once, while there are any.</summary>
    public Rect2 GatesRect => new(8, 476, 66, 48);
    private (Skirmish? Battle, long Update, int Actors, bool Gates, bool Workers) _flagsCache = (null, -1, -1, false, false);   // G195
    private void RefreshFlagsCache()
    {
        var b = game.Battle;
        if (ReferenceEquals(_flagsCache.Battle, b) && _flagsCache.Update == b.UpdatesRun && _flagsCache.Actors == b.Actors.Count) return;
        bool gates = false, workers = false, checkWorkers = b.PlayerCastle.Alive;
        if (b.HasPlayer)
        {
            var actors = b.Actors;
            for (int i = 0; i < actors.Count; i++)
            {
                var a = actors[i];
                if (a.Team != 0 || !a.Alive) continue;
                if (checkWorkers && a.Worker) workers = true;
                else if (a.Structure && a.ConstructionRemaining <= 0 && a.Source.TemplateName == "Ворота") gates = true;
                if (gates && (!checkWorkers || workers)) break;
            }
        }
        _flagsCache = (b, b.UpdatesRun, b.Actors.Count, gates, workers);
    }
    private bool HasGates { get { RefreshFlagsCache(); return _flagsCache.Gates; } }
    private bool HasWorkers { get { RefreshFlagsCache(); return _flagsCache.Workers; } }
    /// <summary>The cards of the window of the saves: the autosaves in the first line, the places of the player in the next two.</summary>
    public Rect2 ReturnRect(int row)
    {
        int autos = overlay.ReturnList?.Count(p => !p.Own) ?? 0, line = row < autos ? 0 : 1 + (row - autos) / 3, column = row < autos ? row : (row - autos) % 3; float x = ReturnBox.Position.X + 24 + column * 250;
        return new(x, ReturnBox.Position.Y + (line == 0 ? 66 : 90) + line * 154, 236, 148);
    }
    /// <summary>«Сохранить» at the foot of a card of the player.</summary>
    public Rect2 SaveRect(int row) { var r = ReturnRect(row); return new(r.End.X - 118, r.Position.Y + 6, 112, 28); }
    private Rect2 ReturnBox => new(Wide / 2 - 392, 202, 784, 558);   // below 200: the lower part of the layout moves with a narrow window
    private bool HasHero => game.Battle is { HasPlayer: true, Hero.Alive: true };
    public Rect2 MenuRect => new(0, 0, SpeedLeft + 141, 46);
    /// <summary>The items of the upper plank with their keys and the ends of their places. A narrow window has no room for the keys.</summary>
    public List<(string Text, string Key, float From, float To)> TopItems()
    {
        (string Text, string Key)[] all = [("Меню", "F10"), ("Дипломатия", ""), ("Сохранения", KeySettings.Name("saves")), ("Журнал", KeySettings.Name("journal")), ("Карта", KeySettings.Name("map")), ("Настройки", KeySettings.Name("settings"))];
        var words = all.Select(i => TextWidth(_bold, i.Text, 21)).ToArray(); var keys = all.Select(i => i.Key == "" ? 0 : Math.Min(TextWidth(_font, i.Key, 21) + 6, 40)).ToArray(); float x = 20, gap = 12;
        bool roomy = x + words.Sum() + keys.Sum() + gap * all.Length + 141 + GoodsRect.Size.X + 2 <= Wide; if (!roomy) { x = 12; gap = Math.Min(gap, (1400 - GoodsRect.Size.X - 2 - 141 - x - words.Sum()) / all.Length); }
        var list = new List<(string, string, float, float)>(); for (int k = 0; k < all.Length; k++) { float to = x + words[k] + (roomy ? keys[k] : 0); list.Add((all[k].Text, roomy ? all[k].Key : "", x, to + 1)); x = to + gap; }
        return list;
    }
    private float SpeedLeft { get { var last = TopItems()[^1]; return last.To + 8; } }
    /// <summary>The buttons ×½, ×1, ×2, ×4 in the upper plank.</summary>
    public Rect2 SpeedRect(int k) => new(SpeedLeft + 34 * k, 9, 32, 28);
    public Rect2 GoodsRect => new(Wide - 692, 0, 692, 50);
    public Rect2 InfoRect => new(404, 900, Wide - 1158, 164);
    public Rect2 WhoRect => new(Wide - 736, 900, 210, 164);
    public Rect2 CardRect => new(Wide - 464, 828, 442, 232);
    public Rect2 CellRect(int cell) => new(CardRect.Position + new Vector2(14 + cell % 5 * 84, 14 + cell / 5 * 70), new Vector2(78, 64));
    public Rect2 TabRect(int place) => new(404 + place * 84, 838, 80, 34);
    /// <summary>Where the units of the selected group stand: as many columns as fit, smaller pictures for a big group.</summary>
    public List<Rect2> UnitRects(int count)
    {
        var room = InfoRect.GrowIndividual(-16, -14, -16, -14); float scale = 1; int columns;
        while (true)
        {
            columns = Math.Max(1, (int)((room.Size.X + 9) / (75 * scale))); int rows = (count + columns - 1) / columns;
            if (rows * 65 * scale - 9 * scale <= room.Size.Y || scale < .3f) break;
            scale -= .05f;
        }
        return [.. Enumerable.Range(0, count).Select(k => new Rect2(room.Position + new Vector2(k % columns * 75, k / columns * 65) * scale, new Vector2(66, 56) * scale))];
    }
    /// <summary>31.12 (Alexandr: «проседает фпс, когда выбираю всю армию»): the portraits that fit the box at a readable size; a bigger selection is shown by kinds,
    /// one portrait for each with its count (a thousand portraits, most of them below the box, cost a tenth of a second a frame).</summary>
    public int PortraitRoom
    {
        get
        {
            var room = InfoRect.GrowIndividual(-16, -14, -16, -14); const float scale = .45f;
            return Math.Max(1, (int)((room.Size.X + 9) / (75 * scale))) * Math.Max(1, (int)((room.Size.Y + 9 * scale) / (65 * scale)));
        }
    }
    /// <summary>The kinds of a big selection, in the order of its men (by kind, then by id); turncoats apart from the true men of a kind.</summary>
    public static List<List<SkirmishActor>> SelectedKinds(List<SkirmishActor> units) =>
        [.. units.GroupBy(a => (a.Source.TemplateFile, a.Source.TemplateIndex, a.Turncoat, a.Team)).Select(g => g.ToList())];
    /// <summary>A narrow window (4:3) has no room for the second portrait: the queue takes the whole box, the health goes under the name.</summary>
    private bool Narrow => InfoRect.Size.X < 560;
    private float TextLeft => Narrow ? 18 : 172;
    public Rect2 QueueRect(int slot)
    {
        float step = Math.Min(75, (InfoRect.Size.X - TextLeft - 9) / 5), scale = step / 75;
        return new(InfoRect.Position + new Vector2(TextLeft + slot * step, 86), new Vector2(66, 56) * scale);
    }
    private Rect2 PortraitRect => new(InfoRect.Position + new Vector2(18, 16), new Vector2(132, 104));

    private void Arrange()
    {
        var size = GetViewportRect().Size; float unit = size.Y / 1080 * RemakeSettings.Size / 100, wide = Math.Max(1400, size.X / unit);
        unit = size.X / wide;   // a narrow window keeps the panel whole
        game.MapArea = new Rect2(0, 0, size.X, size.Y - 208 * unit); game.MapSlack = new Vector2(50, 100) * unit;
        if (_outline.Length > 0 && unit == Unit && wide == Wide) return;
        Unit = unit; Wide = wide; float top = Drop;
        var points = new List<Vector2> { new(0, 772 + top) };
        void Bend(Vector2 a, Vector2 b, Vector2 c) { for (int k = 0; k <= 6; k++) { float t = k / 6f; points.Add(a.Lerp(b, t).Lerp(b.Lerp(c, t), t) + new Vector2(0, top)); } }
        Bend(new(318, 772), new(340, 772), new(346, 796)); Bend(new(356, 848), new(361, 872), new(386, 872));
        Bend(new(wide - 542, 872), new(wide - 517, 872), new(wide - 512, 848)); Bend(new(wide - 502, 796), new(wide - 496, 772), new(wide - 474, 772));
        points.Add(new(wide, 772 + top)); _outline = [.. points];
    }
    /// <summary>The panel stands at the lower edge: with a narrow window the layout is higher than 1080.</summary>
    private float Drop => GetViewportRect().Size.Y / Unit - 1080;
    /// <summary>A screen point in the layout; the panel at the bottom moves with <see cref="Drop"/>.</summary>
    public Vector2 ToLayout(Vector2 screen) { var p = screen / Unit; return p.Y > 200 ? p - new Vector2(0, Drop) : p; }
    public Vector2 ToScreen(Vector2 layout) => (layout.Y > 200 ? layout + new Vector2(0, Drop) : layout) * Unit;

    /// <summary>The panel stands here, not the map.</summary>
    public bool Covers(Vector2 screen)
    {
        var p = ToLayout(screen); if (overlay.SummaryOpen) return true;
        if (MenuRect.HasPoint(p) || GoodsRect.HasPoint(p) || IdleRect.HasPoint(p) && overlay.IdleWorkers().Count > 0 || (HeroRect.HasPoint(p) || CarefulRect.HasPoint(p)) && HasHero || AlarmRect.HasPoint(p) && HasWorkers || CoversHouses(p) || CoversNeighbours(p) || CoversWorkers(p) || GatesRect.HasPoint(p) && HasGates || TurncoatRect.HasPoint(p) && HasTurncoats || overlay.WindowOpen && ReturnBox.HasPoint(p)) return true;   // G190, G191
        if (p.Y >= 772 && (p.X < 340 || p.X > Wide - 496) || p.Y >= 872) return true;
        if (CoversDemand(p) || Unrest() is not null && UnrestRect.HasPoint(p) || HasTribute && TributeRect.HasPoint(p) || TradeAt(p) || WorkAt(p) >= 0 || AdviceRect.HasPoint(p) && Advised() != null) return true;
        return Tabs().Where((_, k) => TabRect(k).HasPoint(p)).Any();
    }
    public override bool _HasPoint(Vector2 point) => overlay.MapActive && Covers(point) || BribeOffered && BribeButton.HasPoint(ToLayout(point));
    private List<int> Tabs() => [.. Enumerable.Range(1, ControlGroups.Count).Where(n => overlay.Groups.Members(game.Battle, n).Count > 0)];
    private List<SkirmishActor> Selected() => [.. game.Selection.Select(game.Battle.Find).OfType<SkirmishActor>().OrderBy(a => a.Source.TemplateIndex).ThenBy(a => a.Id)];

    // ---- the mouse ----
    public override void _GuiInput(InputEvent e)
    {
        if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelUp or MouseButton.WheelDown } wheel && overlay.JournalPage != null) { overlay.JournalScroll = Math.Max(0, overlay.JournalScroll + (wheel.ButtonIndex == MouseButton.WheelDown ? 1 : -1)); AcceptEvent(); }
        else if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.WheelUp or MouseButton.WheelDown } turn) { Turn(ToLayout(turn.Position), turn.ButtonIndex == MouseButton.WheelUp ? 1 : -1); AcceptEvent(); }
        else if (e is InputEventMouseButton { ButtonIndex: MouseButton.Left or MouseButton.Right } b)
        {
            if (b.Pressed) Press(ToLayout(b.Position), b.ButtonIndex, b.ShiftPressed, b.CtrlPressed); else _mapDrag = false;
            AcceptEvent();
        }
        else if (e is InputEventMouseMotion m && _mapDrag)
        {
            if ((m.ButtonMask & MouseButtonMask.Left) == 0) _mapDrag = false; else ClickMap(ToLayout(m.Position), MouseButton.Left);
        }
        else if (e is InputEventMouseButton) AcceptEvent();   // the wheel over the panel does not zoom the map
    }
    private void ClickMap(Vector2 p, MouseButton button)
    {
        var at = ((p - MiniRect.Position) / MiniRect.Size).Clamp(Vector2.Zero, Vector2.One * .999f);
        var world = at * new Vector2(game.Battle.Map.Width, game.Battle.Map.Height) * 32;
        bool looks = button == MouseButton.Left && (game.PlacingBuilding || game.PlacingBridge);   // the small map shows another place for the building in the hand
        if (!_mapDrag && !looks && overlay.OrderAt(world, button, true, Input.IsKeyPressed(Key.Shift))) return;
        game.ClickMinimap(world, button == MouseButton.Right);
    }
    /// <summary>The wheel over the picture of a unit in the card: how many of them the building keeps.</summary>
    public void Turn(Vector2 p, int change) { if (HousesShown && HousesRect.HasPoint(p)) { _houseLine = Math.Max(0, _houseLine - change); return; } if (NeighboursShown && NeighboursRect.HasPoint(p)) { _neighbourLine = Math.Max(0, _neighbourLine - change); return; } if (overlay.MapActive && !overlay.WindowOpen && Commands.Card().Find(c => CellRect(c.Cell).HasPoint(p)) is { } command && Commands.Keeps(command)) overlay.Producers.Want(command.Item!.TemplateIndex, change); }   // G190
    /// <summary>A press at a point of the layout.</summary>
    public void Press(Vector2 p, MouseButton button, bool shift = false, bool ctrl = false)
    {
        if (BribeOffered) { if (button == MouseButton.Left && BribeButton.HasPoint(p)) overlay.ShowBribe(true); return; }
        if (!overlay.MapActive) return;
        if (overlay.SummaryOpen) { overlay.ShowSummary(false); return; }
        if (overlay.BribeOpen && ReturnBox.HasPoint(p)) { if (button == MouseButton.Left) PressBribe(p); return; }
        if (overlay.JournalPage is { } sheet && ReturnBox.HasPoint(p)) { if (button == MouseButton.Left) PressJournal(p, sheet); return; }
        if (overlay.TrekOpen && ReturnBox.HasPoint(p)) { if (button == MouseButton.Left) PressTrek(p); return; }
        if (overlay.SettingsPage is { } page && ReturnBox.HasPoint(p)) { if (button == MouseButton.Left) PressSettings(p, page); return; }
        if (overlay.ReturnList is { } returns && ReturnBox.HasPoint(p)) { if (button != MouseButton.Left) return; int row = Enumerable.Range(0, returns.Count).FirstOrDefault(k => ReturnRect(k).HasPoint(p), -1); if (row >= 0 && returns[row].Own && SaveRect(row).HasPoint(p)) overlay.SaveInto(row); else overlay.Return(row); return; }
        if (PressHouses(p, button) || PressNeighbours(p, button) || PressWorkers(p, button)) return;   // G190, G191
        if (MiniRect.HasPoint(p)) { bool look = button == MouseButton.Left && game.PendingOrder is not (2 or 3); _mapDrag = false; ClickMap(p, button); _mapDrag = look; return; }
        if (PressSkills(p, button)) return;
        if (GatesRect.HasPoint(p) && HasGates) { overlay.TurnGates(button == MouseButton.Right); return; }
        if (button != MouseButton.Left) return;
        for (int k = 0; k < RemakeOverlay.Speeds.Length; k++) if (SpeedRect(k).HasPoint(p)) { overlay.SetSpeed(RemakeOverlay.Speeds[k]); return; }
        if (MenuRect.HasPoint(p))
        {
            if (p.X >= SpeedLeft - 3) return;
            switch (TopItems().LastOrDefault(i => p.X >= i.From - 4).Text) { case "Дипломатия": overlay.OpenDiplomacy(); break; case "Сохранения": overlay.ToggleReturns(); break; case "Журнал": overlay.ToggleJournal(); break; case "Карта": game.ToggleCampaignMap(); break; case "Настройки": overlay.ToggleSettings(); break; default: game.Hud.MenuOpen = true; break; }
            return;
        }
        if (PressDemand(p)) return; if (Unrest() is not null && UnrestRect.HasPoint(p)) { overlay.Feast(); return; }
        if (HasTribute && TributeRect.HasPoint(p)) { TakeTribute(); return; } if (PressTrade(p, shift)) return;
        if (PressWork(p) || PressAdvice(p)) return;
        if (HeroRect.HasPoint(p) && HasHero) { overlay.SelectHero(); return; }
        if (CarefulRect.HasPoint(p) && HasHero) { RemakeSettings.Turn("careful", !RemakeSettings.On("careful")); overlay.Tell(RemakeSettings.On("careful") ? "Осторожный герой: при трети здоровья отойдёт сам" : "Герой больше не отходит сам"); return; }
        if (AlarmRect.HasPoint(p) && HasWorkers) { overlay.RingAlarm(); return; }
        if (TurncoatRect.HasPoint(p) && HasTurncoats) { overlay.PressTurncoats(); return; }
        if (IdleRect.HasPoint(p)) { overlay.NextIdleWorker(); return; }
        if (Commands.Card().FirstOrDefault(c => CellRect(c.Cell).HasPoint(p)) is { } command)
        {
            if (shift && Commands.Keeps(command) && command.Enabled) { int kept = overlay.Producers.WantMost(command.Item!.TemplateIndex); overlay.Tell(kept > 0 ? $"Держать {kept}: {command.Label}" : $"Больше не держать: {command.Label}"); game.InterfaceSound(SkirmishMain.OrderSound); return; }   // 01.01.2027
            Commands.Press(command, shift); return;
        }
        var tabs = Tabs(); for (int k = 0; k < tabs.Count; k++) if (TabRect(k).HasPoint(p)) { overlay.UseGroup(tabs[k]); return; }
        var units = Selected();
        if (units.Count > 1)
        {
            if (units.Count > PortraitRoom)   // 31.12: by kinds; a click takes the kind, Shift takes it away
            {
                var kinds = SelectedKinds(units); int kind = UnitRects(kinds.Count).FindIndex(r => r.HasPoint(p)); if (kind < 0) return;
                var ids = shift ? units.Except(kinds[kind]).Select(a => a.Id) : kinds[kind].Select(a => a.Id);
                if (units.TrueForAll(a => a.Turncoat)) overlay.SelectTurncoats(ids); else ControlGroups.SelectUnits(game, [.. ids]);
                return;
            }
            var rects = UnitRects(units.Count); int hit = rects.FindIndex(r => r.HasPoint(p)); if (hit < 0) return;
            if (units.TrueForAll(a => a.Turncoat)) { overlay.SelectTurncoats(shift ? units.Where((_, k) => k != hit).Select(a => a.Id) : ctrl ? units.Where(a => a.Source.TemplateName == units[hit].Source.TemplateName).Select(a => a.Id) : [units[hit].Id]); return; }
            if (shift) ControlGroups.SelectUnits(game, [.. units.Where((_, k) => k != hit).Select(a => a.Id)]);
            else if (ctrl) ControlGroups.SelectUnits(game, [.. units.Where(a => a.Source.TemplateName == units[hit].Source.TemplateName).Select(a => a.Id)]);
            else game.SelectOne(units[hit].Id);
        }
        else if (units is [var one] && !game.PlacingBuilding && !game.PlacingBridge && RallyPoints.Produces(one) && PressOrder(one, p)) { }
        else if (units is [{ Smithy: true, Team: 0 } forge] && Enumerable.Range(0, Skirmish.ForgeQueue).FirstOrDefault(k => QueueRect(k).HasPoint(p), -1) is >= 0 and var level) { if (game.Battle.CancelForge(forge, level)) game.InterfaceSound(SkirmishMain.CloseSound); }
        else if (units is [var shown] && !Narrow && PortraitRect.HasPoint(p)) game.FocusWorld(shown.Position);
    }

    // ---- the drawing ----
    public override void _Process(double delta)
    {
        if (!game.ReadyToPlay) return;
        Arrange(); Visible = !game.CampaignMapOpen; QueueRedraw();
    }
    private Rect2 S(Rect2 r) => new(ToScreen(r.Position), r.Size * Unit);
    private readonly Dictionary<(Font, string), float> _textWidth64 = [];   // G195
    private float Fit(Font font, string text, float size, float room) { float width = TextWidth(font, text, size); return width <= room ? size : size * room / width; }
    private float TextWidth(Font font, string text, float size)
    {
        string s = Spelled(text);
        if (!_textWidth64.TryGetValue((font, s), out float w64))
        {
            if (_textWidth64.Count > 2048) _textWidth64.Clear();
            _textWidth64[(font, s)] = w64 = font.GetStringSize(s, HorizontalAlignment.Left, -1, 64).X;
        }
        return w64 * size / 64;
    }
    /// <summary>The template of the original is called «Балиста».</summary>
    private static string Spelled(string text) => text.Contains("алист", StringComparison.Ordinal) ? text.Replace("Балист", "Баллист").Replace("балист", "баллист") : text;
    /// <summary>A line whose left (or right) upper corner is at the point.</summary>
    private void Write(string text, Vector2 at, float size, Color color, bool bold = false, bool right = false, bool halo = false)
    {
        var font = bold ? _bold : _font; int px = Math.Max(6, Mathf.RoundToInt(size * Unit)); var p = ToScreen(at); text = Spelled(text);
        if (right) p.X -= font.GetStringSize(text, HorizontalAlignment.Left, -1, px).X;
        p.Y += font.GetAscent(px);
        if (halo) DrawStringOutline(font, p, text, HorizontalAlignment.Left, -1, px, Math.Max(2, px / 4), new Color(0, 0, 0, .85f));
        DrawString(font, p, text, HorizontalAlignment.Left, -1, px, color);
    }
    private void Box(Rect2 layout, Color back, Color line, float width = 1.5f)
    {
        var r = S(layout); DrawRect(r, back); DrawRect(r, line, false, Math.Max(1, width * Unit));
    }
    private void Bar(Rect2 layout, float share, Color color)
    {
        var r = S(layout); DrawRect(r, new Color("120703")); r = r.Grow(-Math.Max(.7f, Unit)); DrawRect(new Rect2(r.Position, r.Size * new Vector2(Mathf.Clamp(share, 0, 1), 1)), color);
    }
    public static Color HealthColor(float share) => share > .6f ? RemakeSettings.Good : share > .33f ? RemakeSettings.Warn : RemakeSettings.Bad;
    /// <summary>A region cut to the shape of the place, without the frame the original has around its portraits.</summary>
    private void Cut(string name, Rect2 cell, Rect2 layout, float inner, Color? light = null)
    {
        var from = new Rect2(cell.Position * Times, cell.Size * Times); from = new Rect2(from.GetCenter() - from.Size * inner / 2, from.Size * inner);
        float shape = layout.Size.X / layout.Size.Y; var size = from.Size;
        if (size.X / size.Y > shape) size.X = size.Y * shape; else size.Y = size.X / shape;
        DrawTextureRectRegion(Picture(name), S(layout), new Rect2(from.GetCenter() - size / 2, size), light ?? Colors.White);
    }
    private void Face(SkirmishActor unit, Rect2 layout, Color? light = null)
    {
        DrawRect(S(layout), CellBack);
        if (game.Battle.IsLocalLegend(unit) && LegendModels.Portrait(unit) is { } look)   // 31.12: the legend's own model, the middle of its portrait
        {
            float shape = layout.Size.X / layout.Size.Y; var size = look.GetSize(); var whole = size;
            if (size.X / size.Y > shape) size.X = size.Y * shape; else size.Y = size.X / shape;
            DrawTextureRectRegion(look, S(layout), new Rect2((whole - size) / 2, size), light ?? Colors.White);
        }
        else if (game.Battle.IsLocalLegend(unit) && LegendPictures.Portrait(unit) is var (army, template)) // C167: the existing portrait of its visible guise.
            Cut($"army0{army}_portraits", _armies[army].Portraits.Region(_armies[army].Templates[template].Portrait), layout, .86f, light);
        else if (unit.Smithy) SmithyFace(layout, light);
        else if (game.Hud.Leader(unit) is { } leader) Cut("hero_portraits", _heroes.Region(leader.Sprite - _heroes.FirstSprite), layout, .92f, light);
        else if (game.Hud.Template(unit) is { } t) Cut($"army0{t.Army}_portraits", _armies[t.Army].Portraits.Region(t.Portrait), layout, .86f, light);
    }
    /// <summary>The top of a tower over its portrait.</summary>
    private void TowerPicture(TowerKind kind, Rect2 layout, Color light)
    {
        var size = layout.Size.Y * new Vector2(1, 1); var at = S(new Rect2(layout.GetCenter() - size / 2, size)); DrawRect(S(layout), new Color(0, 0, 0, .35f));
        if (kind != TowerKind.Scout) DrawTextureRectRegion(TowerTops.Sheet, at, new Rect2(TowerTops.Region(TowerTops.Row(kind) + 1, 0).Position + new Vector2(9, 1), new Vector2(46, 46)), light);
        else DrawTextureRectRegion(TowerTops.Scout, at, new Rect2(11, 29, 44, 44), light);
    }
    private void Kind(int template, Rect2 layout, Color? light = null) => Cut("army02_portraits", _armies[2].Portraits.Region(_armies[2].Templates[template].Portrait), layout, .86f, light);

    public double DrawMs;   // G195
    public override void _Draw()
    {
        if (!game.ReadyToPlay || _outline.Length == 0) return;
        long t0 = System.Diagnostics.Stopwatch.GetTimestamp();   // G195
        DrawWood(); DrawTop(); DrawMap(); DrawGroups(); DrawSelected(); DrawCard(); DrawSkills(); DrawUnrest(); DrawSurvival(); DrawHouses(); DrawNeighbours(); DrawWorkers(); DrawDemand(); DrawTribute(); DrawTrade(); DrawAdvice(); DrawWorks(); DrawHalt(); DrawReturns(); DrawSettings(); DrawJournal(); DrawTrek(); DrawBribe(); DrawSummary(); DrawItemWords(); DrawTip(); DrawKeys();   // G190, G191
        DrawMs += (System.Diagnostics.Stopwatch.GetTimestamp() - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;   // G195
    }
    private (float Unit, float Wide, float Drop, int OutlineLen, Vector2[] Points, Color[] Colors, Vector2[] Uv, Vector2[] Edge, Vector2[][] Shadows, Vector2[] Wave, Vector2[] Rivets) _woodCache;   // G195
    private void DrawWood()
    {
        if (_woodCache.Points == null || _woodCache.Unit != Unit || _woodCache.Wide != Wide || _woodCache.Drop != Drop || _woodCache.OutlineLen != _outline.Length)
        {
            float bottom = 1080 + Drop;
            int n = _outline.Length;
            var body = new Vector2[n + 2];
            for (int i = 0; i < n; i++) body[i] = _outline[i];
            body[n] = new Vector2(Wide, bottom); body[n + 1] = new Vector2(0, bottom);
            var points = new Vector2[n + 2]; var uv = new Vector2[n + 2]; var colors = new Color[n + 2];
            for (int i = 0; i < n + 2; i++)
            {
                points[i] = body[i] * Unit;
                uv[i] = body[i] / new Vector2(560, 520);
                colors[i] = Godot.Colors.White.Darkened(Mathf.Clamp((body[i].Y - Drop - 772) / 308, 0, 1) * .5f);
            }
            var edge = new Vector2[n];
            for (int i = 0; i < n; i++) edge[i] = _outline[i] * Unit;
            var shadows = new Vector2[5][];
            for (int k = 5; k > 0; k--)
            {
                var sh = new Vector2[n];
                for (int i = 0; i < n; i++) sh[i] = (_outline[i] - new Vector2(0, k * 2)) * Unit;
                shadows[5 - k] = sh;
            }
            var waveList = new List<Vector2>();
            for (float x = 420; x <= Wide - 560; x += 3) waveList.Add(ToScreen(new Vector2(x, 885 - 4.5f * MathF.Sin((x - 420) / 36 * Mathf.Tau))));
            Vector2[] rivets = [ToScreen(new(16f, 788f)), ToScreen(new(304, 788)), ToScreen(new(Wide - 454, 794)), ToScreen(new(Wide - 22, 794)), ToScreen(new(388, 1060)), ToScreen(new(Wide - 508, 1060))];
            _woodCache = (Unit, Wide, Drop, n, points, colors, uv, edge, shadows, [.. waveList], rivets);
        }
        var shadowCol = new Color(0, 0, 0, .1f);
        for (int k = 0; k < 5; k++) DrawPolyline(_woodCache.Shadows[k], shadowCol, 6 * Unit);
        DrawPolygon(_woodCache.Points, _woodCache.Colors, _woodCache.Uv, Picture("wood"));
        DrawPolyline(_woodCache.Edge, Dark, 11 * Unit, true); DrawPolyline(_woodCache.Edge, Bronze, 5 * Unit, true); DrawPolyline(_woodCache.Edge, Shine, Math.Max(1, 1.5f * Unit), true);
        DrawPolyline(_woodCache.Wave, new Color(Dark, .8f), 4 * Unit, true); DrawPolyline(_woodCache.Wave, new Color("b9803a"), Math.Max(1, 1.8f * Unit), true);
        var r1 = new Color("8a5824"); var r2 = new Color("d39a48"); var r3 = new Color("ffe6ae");
        var rivetsArr = _woodCache.Rivets;
        for (int i = 0; i < rivetsArr.Length; i++)
        {
            var c = rivetsArr[i];
            DrawCircle(c, 9 * Unit, Dark, true, -1, true); DrawCircle(c, 7 * Unit, r1, true, -1, true); DrawCircle(c - Vector2.One * 1.2f * Unit, 5 * Unit, r2, true, -1, true); DrawCircle(c - new Vector2(2, 3) * Unit, 2 * Unit, r3, true, -1, true);
        }
    }
    private void Plank(Rect2 layout)
    {
        var r = S(layout); DrawTextureRectRegion(Picture("wood"), r, new Rect2(Vector2.Zero, layout.Size), new Color(.8f, .8f, .8f));
        bool left = layout.Position.X <= 0; float x = left ? r.End.X : r.Position.X, y = r.End.Y, w = GetViewportRect().Size.X;
        Vector2[] line = [new(x, 0), new(x, y - 14 * Unit), new(x + (left ? -4 : 4) * Unit, y - 4 * Unit), new(x + (left ? -14 : 14) * Unit, y), new(left ? 0 : w, y)];
        DrawPolyline(line, Dark, 9 * Unit, true); DrawPolyline(line, Bronze, 4 * Unit, true); DrawPolyline(line, Shine, Math.Max(1, 1.2f * Unit), true);
    }
    private void DrawTop()
    {
        Plank(MenuRect); float x;
        foreach (var (text, key, from, to) in TopItems())
        {
            Write(text, new(from, 9), 21, Ink, true); float at = from + TextWidth(_bold, text, 21) + 6; if (at + TextWidth(_font, key, 21) <= to) Write(key, new(at, 9), 21, Dim);   // a long name of a key has no room here
        }
        for (int k = 0; k < RemakeOverlay.Speeds.Length; k++)
        { var r = SpeedRect(k); bool on = Mathf.IsEqualApprox((float)game.Speed, RemakeOverlay.Speeds[k]); Box(r, on ? new Color("5a3416") : Well, on || r.HasPoint(Mouse) ? Gold : Edge, 1.5f); Write(RemakeOverlay.SpeedName(RemakeOverlay.Speeds[k]), new(r.GetCenter().X - TextWidth(_bold, RemakeOverlay.SpeedName(RemakeOverlay.Speeds[k]), 18) / 2, r.Position.Y + 1), 18, on ? Gold : Dim, true); }
        Plank(GoodsRect); var b = game.Battle; x = GoodsRect.Position.X + 12;
        var (updates, _, gold) = b.NextTax; int left = (int)(updates / b.Rules.TicksPerSecond);
        if (updates > 0) Write($"Дань {left / 60}:{left % 60:00}", new(x, 12), 19, Dim);
        x += 88; int goods = updates > 0 ? b.TributeNow.Goods : 0;
        foreach (var (icon, value, change) in new[] { (1, b.Metal, goods), (2, b.Wood, goods), (0, b.Gold, gold) })
        {
            DrawTextureRectRegion(Picture("campaign_resources"), S(new Rect2(x, 13, 40, 22)), new Rect2(icon * 128, 0, 117, 64)); string has = value.ToString("N0", Numbers), comes = change < 0 ? $"−{-change}" : $"+{change}"; float room = 134 - 46; float size = Math.Min(24, 24 * (room - TextWidth(_bold, comes, 17) - 8) / TextWidth(_bold, has, 24));
            Write(has, new(x + 45, 8 + (24 - size) / 2), size, Ink, true); if (updates > 0 && change != 0) Write(comes, new(x + 50 + TextWidth(_bold, has, size), 13), 17, change > 0 ? new Color("a9dc7a") : value + change < 0 ? new Color("ff6a4a") : new Color("ffc07a"), true);
            x += 134;
        }
        string people = $"Люди {b.FreePeople}"; float peopleSize = Fit(_bold, people, 22, IdleTopRect.Position.X - x - 6); Write(people, new(x, 8 + (24 - peopleSize) / 2), peopleSize, b.FreePeople == 0 ? new Color("ff8f6a") : Ink, true); DrawIdleTop();   // G191
    }
    private static readonly System.Globalization.NumberFormatInfo Numbers = new() { NumberGroupSeparator = "\u00a0", NumberDecimalDigits = 0 };
    private void DrawMap()
    {
        var r = S(MiniRect); DrawRect(r.Grow(4 * Unit), Bronze); DrawRect(r.Grow(2 * Unit), Dark); DrawTextureRect(game.SmallMap(), r, false);
        var world = new Vector2(game.Battle.Map.Width, game.Battle.Map.Height) * 32; DrawLands(r, world); DrawDots(r, world); DrawMarks(r, world); var view = game.VisibleWorld();
        var seen = new Rect2(r.Position + view.Position / world * r.Size, view.Size / world * r.Size).Intersection(r); DrawRect(seen, Colors.White, false, Math.Max(1, 2 * Unit));
        ulong now = Time.GetTicksMsec(); float line = 722;
        if (overlay.Notice is { Length: > 0 } notice) { Write(notice, new(92, line), 21, Ink, true, false, true); line -= 30; }
        foreach (var alert in overlay.Alerts.Fresh.Reverse())
        {
            float t = (now - alert.Time) % 1000 / 1000f; var color = alert.Bad ? RemakeSettings.Bad.Lightened(.15f) : RemakeSettings.Good.Lightened(.2f);
            DrawArc((r.Position + alert.At / world * r.Size).Clamp(r.Position, r.End), (4 + 14 * t) * Unit, 0, Mathf.Tau, 24, new Color(color, 1 - t), Math.Max(1, 2 * Unit), true);
            if (overlay.MapActive) { Write(alert.Text, new(line < 680 && HasHero ? 118 : 92, line), 21, color, true, false, true); line -= 30; }
        }
        if (!HasHero && game.Battle.HeroReturnsIn > 0)
        {
            Face(game.Battle.Hero, HeroRect, new Color(.35f, .35f, .4f)); Box(HeroRect, Colors.Transparent, Bronze, 2);
            Write($"{Math.Ceiling(game.Battle.HeroReturnsIn):0}", HeroRect.Position + new Vector2(46, 14), 26, Ink, true, true, true);
        }
        if (HasHero)
        {
            var hero = game.Battle.Hero; float share = (float)hero.Health / hero.MaxHealth; bool danger = overlay.Alerts.HeroInDanger, flash = danger && now / 350 % 2 == 0;
            Face(hero, HeroRect, flash ? new Color(1.4f, .7f, .6f) : null); Box(HeroRect, Colors.Transparent, flash ? new Color("ff4a30") : game.Selection.Contains(hero.Id) ? Gold : Bronze, danger ? 3 : 2);
            Bar(new Rect2(HeroRect.Position.X + 3, HeroRect.End.Y - 9, HeroRect.Size.X - 6, 6), share, HealthColor(share)); Write(KeySettings.Name("hero"), HeroRect.Position + new Vector2(4, 0), 15, Gold, true, false, true);
            bool careful = RemakeSettings.On("careful"), over = CarefulRect.HasPoint(Mouse); Box(CarefulRect, Well, careful || over ? Gold : Edge, careful ? 2.5f : 1.5f); var m = ToScreen(CarefulRect.GetCenter()); float f = Unit; var tone = careful ? new Color("8fc7ff") : new Color("7a6a58");
            foreach (var (ink, thick) in new[] { (new Color(0, 0, 0, .8f), 6f), (tone, 3.5f) }) { DrawPolyline([m + new Vector2(8, 7) * f, m + new Vector2(8, -3) * f, m + new Vector2(-7, -3) * f], ink, thick * f, true); DrawPolyline([m + new Vector2(-2, -9) * f, m + new Vector2(-8, -3) * f, m + new Vector2(-2, 3) * f], ink, thick * f, true); }
            if (over) Write(careful ? "Осторожный герой: при трети здоровья отходит сам" : "Осторожный герой выключен", new(114, CarefulRect.Position.Y + 3), 19, Ink, true, false, true);
        }
        if (HasWorkers) DrawAlarm(now); DrawTurncoats(); if (HasGates) DrawGates();
        var idle = overlay.IdleWorkers(); if (idle.Count == 0) return;
        Face(idle[0], IdleRect); Box(IdleRect, Colors.Transparent, Bronze, 2); Write(KeySettings.Name("worker"), IdleRect.Position + new Vector2(4, 0), 15, Gold, true, false, true); Write(idle.Count.ToString(), IdleRect.End - new Vector2(5, 25), 20, Gold, true, true, true);
    }
    /// <summary>The bell of the alarm; it glows while the workers stand at the castle.</summary>
    private void DrawGates()
    {
        bool shut = overlay.Gates.AllShut, over = GatesRect.HasPoint(Mouse); Box(GatesRect, Well, over || shut ? Gold : Bronze, shut ? 3 : 2); var c = ToScreen(GatesRect.GetCenter() + new Vector2(8, 4)); float u = Unit; var wood = new Color("a8793f");
        DrawRect(new Rect2(c + new Vector2(-18, -14) * u, new Vector2(6, 32) * u), wood); DrawRect(new Rect2(c + new Vector2(12, -14) * u, new Vector2(6, 32) * u), wood); DrawRect(new Rect2(c + new Vector2(-20, -18) * u, new Vector2(40, 6) * u), wood);
        float foot = shut ? 17 : -4; for (int k = 0; k < 4; k++) DrawRect(new Rect2(c + new Vector2(-10.5f + k * 6, -12) * u, new Vector2(3, foot + 12) * u), Gold); DrawRect(new Rect2(c + new Vector2(-12, foot - 6) * u, new Vector2(24, 2.5f) * u), Gold);
        Write(KeySettings.Name("gates"), GatesRect.Position + new Vector2(4, 0), 15, Gold, true, false, true); if (over) Write((shut ? "Открыть все ворота" : "Закрыть все ворота") + ", правая кнопка: сами для своих", new(82, GatesRect.Position.Y + 12), 19, Ink, true, false, true);
    }
    private void DrawAlarm(ulong now)
    {
        bool on = overlay.Alarm.On, over = AlarmRect.HasPoint(Mouse); Box(AlarmRect, on ? new Color("6a1c10") : Well, on || over ? Gold : Bronze, on ? 3 : 2); var c = ToScreen(AlarmRect.GetCenter() + new Vector2(6, 2)); float u = Unit; var tone = on && now / 400 % 2 == 0 ? new Color("ffe9a8") : Gold;
        DrawColoredPolygon([.. new[] { new Vector2(-13, 11), new(-9, 5), new(-8, -5), new(-4, -12), new(4, -12), new(8, -5), new(9, 5), new(13, 11) }.Select(v => c + v * u)], tone); DrawCircle(c + new Vector2(0, 14) * u, 3.5f * u, tone, true, -1, true); DrawCircle(c + new Vector2(0, -14) * u, 2.5f * u, tone, true, -1, true);
        Write(KeySettings.Name("alarm"), AlarmRect.Position + new Vector2(4, 0), 15, Gold, true, false, true); if (over) Write(on ? "Отбой: рабочие вернутся к делу" : "Тревога: все рабочие к замку", new(152, AlarmRect.Position.Y + 12), 19, Ink, true, false, true);
    }
    private void DrawGroups()
    {
        var tabs = Tabs();
        for (int k = 0; k < tabs.Count; k++)
        {
            var members = overlay.Groups.Members(game.Battle, tabs[k]); var r = TabRect(k); bool on = members.Count > 0 && members.Select(a => a.Id).ToHashSet().SetEquals(members[0].Structure ? overlay.Producers.Team().Select(a => a.Id) : game.Selection);
            Box(r, new Color("2c1408"), on ? Gold : Bronze, on ? 2.5f : 1.5f); Write(tabs[k].ToString(), r.Position + new Vector2(8, 7), 16, Dim, true);
            Face(members[0], new Rect2(r.Position + new Vector2(22, 5), new Vector2(32, 24))); Write(members.Count.ToString(), new(r.End.X - 8, r.Position.Y + 5), 19, Ink, true, true);
        }
    }
    private void DrawSelected()
    {
        Box(InfoRect, Well, Edge); Box(WhoRect, Well, Edge); var units = Selected(); if (units.Count == 0) return;
        var lead = units[0]; string name = game.Battle.IsLocalLegend(lead) ? lead.Title : game.Hud.Leader(lead)?.Name ?? overlay.Statistics.VeteranOf(lead) ?? lead.Title; // C167
        bool veteran = overlay.Statistics.VeteranOf(lead) != null; var face = new Rect2(WhoRect.Position + new Vector2(12, 10), new Vector2(186, 98));
        Face(lead, face); Box(face, Colors.Transparent, Edge); Write(name, WhoRect.Position + new Vector2(12, 112), Fit(_bold, name, 21, 186), Ink, true);
        string who = game.Battle.IsLocalLegend(lead) ? "местная легенда" : units.TrueForAll(a => a.Turncoat) ? units.Count > 1 ? $"оборотней: {units.Count}" : "оборотень" : units.Count > 1 ? $"отряд из {units.Count}" : lead.Team != 0 ? "не ваш" : overlay.Producers.Team() is { Count: > 1 } team ? $"выбрано таких: {team.Count}" : lead.Structure ? HouseLine(lead) : lead.Worker ? "рабочий" : veteran ? $"{lead.Title.ToLower()}, ветеран" : "воин";
        Write(who, WhoRect.Position + new Vector2(12, 136), Fit(_font, who, 17, Narrow && units.Count == 1 ? 180 - TextWidth(_font, HealthText(lead), 17) : 186), Dim);
        if (units.Count > 1)
        {
            (string Name, Rect2 At)? hovered = null;
            if (units.Count > PortraitRoom) { DrawKinds(SelectedKinds(units), ref hovered); if (hovered is { } kind) Plate(kind.Name, kind.At); return; }
            var rects = UnitRects(units.Count);
            for (int k = 0; k < units.Count; k++)
            {
                float share = (float)units[k].Health / units[k].MaxHealth; var r = rects[k]; Face(units[k], r); string? named = overlay.Statistics.VeteranOf(units[k]); Box(r, Colors.Transparent, named != null || r.HasPoint(Mouse) ? Gold : Edge, named != null ? 3 : 2); if (named != null && r.HasPoint(Mouse)) hovered = (named, r);
                Bar(new Rect2(r.Position.X + 3, r.End.Y - 9, r.Size.X - 6, 6), share, HealthColor(share)); if (RemakeSettings.On("ranks") && units[k].Team == 0 && !units[k].Worker) DrawRank(RemakeCommands.Rank(units[k]), r.Position + new Vector2(4, 4), Math.Clamp(r.Size.X * .2f, 8, 14));
                if (RemakeSettings.On("kills") && overlay.Statistics.KillsOf(units[k]) is > 0 and var n) DrawKills(n, r.Position + new Vector2(r.Size.X - 3, 0), Math.Clamp(r.Size.Y * .3f, 11, 17));
            }
            if (hovered is { } man) Plate(man.Name, man.At);
            return;
        }
        float health = (float)lead.Health / lead.MaxHealth; var left = PortraitRect;
        if (Narrow) { Bar(new Rect2(face.Position.X, face.End.Y - 9, face.Size.X, 9), health, HealthColor(health)); Write(HealthText(lead), WhoRect.Position + new Vector2(198, 136), 17, Dim, false, true); }
        else { Face(lead, left); Box(left, Colors.Transparent, Edge, 2); Bar(new Rect2(left.Position.X, left.End.Y + 5, left.Size.X, 9), health, HealthColor(health)); Write(HealthText(lead), new(left.Position.X, left.End.Y + 14), 16, Dim); }
        var at = InfoRect.Position + new Vector2(TextLeft, 14); float room = InfoRect.End.X - at.X - 18; var slots = game.Hud.QueueSlots();
        if (lead.Team == 0 && lead.ConstructionRemaining > 0) { Write($"Строится, ещё {Math.Ceiling(lead.ConstructionRemaining):0} с", at, 21, Ink, true); return; }
        if (lead is { Smithy: true, Team: 0 } && !game.PlacingBuilding) { DrawForge(lead, at, room); return; }
        if (!game.PlacingBuilding && !game.PlacingBridge && RallyPoints.Produces(lead) && Skirmish.QueueCount(lead) > 0) { DrawOrders(lead, at, room); return; }
        if (slots.Any(s => s != 0xff)) { DrawQueue(lead, slots, at, room); return; }
        if (Skirmish.IsPlayerLab(lead) && !game.PlacingBuilding) { DrawResearch(lead, at, room); return; }
        string line = lead.Turncoat ? "Тайно служит вам, враг этого не знает" : lead.Team != 0 ? "" : lead.Worker ? lead.JobText : Skirmish.IsMine(lead) ? $"{Capital(Skirmish.OreName(lead.Record[0x23]))}, осталось {Foreman.Stock(lead).ToString("N0", Numbers)}" : !lead.Structure ? $"Опыт {Math.Min(127, (int)lead.Record[0x16])} из 127" : "";
        if (lead.Team == 0 && Skirmish.IsMine(lead)) { int hands = Foreman.Hands(game.Battle, lead); Write(hands > 0 ? $"Рабочих: {hands}" : "Рабочих нет", at + new Vector2(0, 60), 19, hands > 0 ? Ink : new Color("ff8f6a"), true); }
        bool raised = GradeLines(lead).Count > 0; int slain = overlay.Statistics.KillsOf(lead); bool kills = lead.Team == 0 && (!lead.Structure && !lead.Worker || slain > 0); float under = line == "" ? 34 : lead.Team == 0 && Skirmish.IsMine(lead) ? 86 : 60;
        if (!lead.Structure && !lead.Worker && lead.Team == 0 && RemakeSettings.On("ranks")) DrawRank(RemakeCommands.Rank(lead), new Vector2(at.X + TextWidth(_font, line, 19) + 10, at.Y + 40), 15);
        if (kills) { Write($"Убито: {slain}", at + new Vector2(0, under), 19, slain > 0 ? Gold : Dim, slain > 0); under += 26; }
        if (Fighter.Blow(lead) > 0 && !lead.Worker && at.Y + under < InfoRect.End.Y - 22) { string numbers = Fighter.Line(lead, game.Battle); // C167: full local strength.
            Write(numbers, at + new Vector2(0, under), Fit(_font, numbers, 19, room), Ink); under += 26; }
        Write(name, at, Fit(_bold, name, 26, room), Ink, true); if (line != "") Write(line, at + new Vector2(0, 34), Fit(_font, line, 19, room), Dim); if (raised) DrawGradeLines(lead, at + new Vector2(0, under), room);
        DrawBonuses(lead, raised ? at + new Vector2(Math.Min(room, TextWidth(_bold, name, 26)) + 16, 3) : at + new Vector2(0, under), room);
    }
    /// <summary>One to three chevrons, one under another; the point is their left upper corner.</summary>
    private void Plate(string name, Rect2 at)
    {
        float wide = TextWidth(_bold, name, 19) + 20; var plate = new Rect2(Math.Clamp(at.GetCenter().X - wide / 2, InfoRect.Position.X + 6, InfoRect.End.X - 6 - wide), Math.Min(at.End.Y + 5, InfoRect.End.Y - 32), wide, 28);
        Box(plate, Well, Gold); Write(name, plate.Position + new Vector2(10, 3), 19, Gold, true);
    }
    /// <summary>31.12: a big selection by kinds: the portrait of the kind, how many, their health together and the best rank among them.</summary>
    private void DrawKinds(List<List<SkirmishActor>> kinds, ref (string Name, Rect2 At)? hovered)
    {
        var rects = UnitRects(kinds.Count);
        for (int k = 0; k < kinds.Count; k++)
        {
            var men = kinds[k]; var lead = men[0]; var r = rects[k]; long health = 0, maximum = 0; int rank = 0;
            foreach (var a in men) { health += Math.Max(0, a.Health); maximum += Math.Max(1, a.MaxHealth); if (a.Team == 0 && !a.Worker) rank = Math.Max(rank, RemakeCommands.Rank(a)); }
            float share = (float)health / Math.Max(1, maximum); bool over = r.HasPoint(Mouse);
            Face(lead, r); Box(r, Colors.Transparent, over ? Gold : Edge, 2); Bar(new Rect2(r.Position.X + 3, r.End.Y - 9, r.Size.X - 6, 6), share, HealthColor(share));
            if (RemakeSettings.On("ranks")) DrawRank(rank, r.Position + new Vector2(4, 4), Math.Clamp(r.Size.X * .2f, 8, 14));
            Write(men.Count.ToString(), r.Position + new Vector2(r.Size.X - 4, 1), Math.Clamp(r.Size.Y * .34f, 13, 20), Ink, true, true, true);
            if (over) hovered = ($"{lead.Title}: {men.Count}", r);
        }
    }
    private void DrawRank(int rank, Vector2 at, float size)
    {
        for (int k = 0; k < rank; k++)
        {
            var c = ToScreen(at + new Vector2(0, k * size * .42f)); float u = size * Unit; Vector2[] line = [c, c + new Vector2(u * .5f, u * .38f), c + new Vector2(u, 0)];
            DrawPolyline(line, new Color(0, 0, 0, .85f), Math.Max(3, u * .34f), true); DrawPolyline(line, Gold, Math.Max(1.2f, u * .17f), true);
        }
    }
    /// <summary>The picture of an order of the remake, drawn: there is no button for it in the original.</summary>
    private void ActPicture(UnitAct act, Rect2 cell, Color light)
    {
        var c = ToScreen(cell.GetCenter()); float u = Unit; var gold = Gold * light; var red = new Color("e0503a") * light; var dark = new Color(0, 0, 0, .75f);
        void Line(Color tone, float wide, params Vector2[] way) { var p = way.Select(v => c + v * u).ToArray(); DrawPolyline(p, dark, (wide + 3) * u, true); DrawPolyline(p, tone, wide * u, true); }
        void Dot(Vector2 at, float size, Color tone) { DrawCircle(c + at * u, (size + 1.5f) * u, dark, true, -1, true); DrawCircle(c + at * u, size * u, tone, true, -1, true); }
        void Cross(Vector2 at, float arm) { foreach (var (tone, grow) in new[] { (dark, 2f), (red, 0f) }) { DrawRect(new Rect2(c + (at - new Vector2(arm / 3 + grow, arm + grow)) * u, new Vector2(arm * 2 / 3 + 2 * grow, 2 * arm + 2 * grow) * u), tone); DrawRect(new Rect2(c + (at - new Vector2(arm + grow, arm / 3 + grow)) * u, new Vector2(2 * arm + 2 * grow, arm * 2 / 3 + 2 * grow) * u), tone); } }
        switch (act)
        {
            case UnitAct.Heal: Line(gold, 3, new(4, 16), new(4, 0), new(17, -12), new(30, 0), new(30, 16), new(4, 16)); Cross(new(17, 5), 6); Line(gold, 3, new(-28, 4), new(-6, 4)); Line(gold, 3, new(-13, -4), new(-5, 4), new(-13, 12)); break;
            case UnitAct.Home: Line(gold, 3, new(4, 16), new(4, 0), new(17, -12), new(30, 0), new(30, 16), new(4, 16)); Line(gold, 3, new(-28, 4), new(-6, 4)); Line(gold, 3, new(-13, -4), new(-5, 4), new(-13, 12)); break;
            case UnitAct.Veterans: for (int k = 0; k < 3; k++) Line(gold, 4, new(-16, -16 + k * 11), new(0, -5 + k * 11), new(16, -16 + k * 11)); break;
            case UnitAct.Together: for (int k = -1; k <= 1; k++) { Line(gold, 4, new(-14, k * 12), new(8, k * 12)); Line(gold, 3, new(4, k * 12 - 5), new(11, k * 12), new(4, k * 12 + 5)); } Line(red, 4, new(20, -20), new(20, 20)); break;
            case UnitAct.Retreat: Line(new Color("8fc7ff") * light, 5, new(20, 14), new(20, -6), new(8, -14), new(-18, -14)); Line(new Color("8fc7ff") * light, 5, new(-8, -24), new(-20, -14), new(-8, -4)); Line(red, 3, new(-18, 8), new(4, 20)); Line(red, 3, new(4, 8), new(-18, 20)); break;
            case UnitAct.Form: for (int k = -2; k <= 2; k++) { Dot(new(k * 10, -8), 4, gold); if (Math.Abs(k) < 2) Dot(new(k * 10, 5), 4, new Color("8fc7ff") * light); } Dot(new(0, 18), 4, Colors.White * light); Line(red, 3, new(-22, -20), new(22, -20)); break;
            case UnitAct.LabPace: for (int k = 0; k < 2; k++) Line(gold, 5, new(-16 + k * 16, -14), new(0 + k * 16, 0), new(-16 + k * 16, 14)); break;
            case UnitAct.LabMore or UnitAct.LabLess: Dot(new(-8, -9), 7, gold); Line(gold, 6, new(-20, 16), new(-16, 5), new(0, 5), new(4, 16)); Line(Colors.White * light, 4, new(10, 0), new(26, 0)); if (act == UnitAct.LabMore) Line(Colors.White * light, 4, new(18, -8), new(18, 8)); break;
            case UnitAct.Wounded: Cross(Vector2.Zero, 16); break;
            case UnitAct.Trek: Line(new Color("a8793f") * light, 3, new(-12, 18), new(-12, -20)); DrawColoredPolygon([c + new Vector2(-10, -20) * u, c + new Vector2(16, -12) * u, c + new Vector2(-10, -3) * u], red); Line(gold, 3, new(-4, 12), new(22, 12)); Line(gold, 3, new(14, 4), new(22, 12), new(14, 20)); break;
        }
    }
    /// <summary>The number of the killed with a small sword before it; the point is its right upper corner.</summary>
    private void DrawKills(int count, Vector2 at, float size)
    {
        string text = count.ToString(); Write(text, at, size, Gold, true, true, true); float s = size * .9f * Unit; var c = ToScreen(new Vector2(at.X - TextWidth(_bold, text, size) - size * .62f, at.Y + size * .62f));
        Vector2 tip = c + new Vector2(s * .5f, -s * .5f), end = c + new Vector2(-s * .5f, s * .5f), mid = c + new Vector2(-s * .16f, s * .16f), side = new Vector2(1, 1) * s * .28f;
        foreach (var (wide, tone) in new[] { (Math.Max(3, s * .5f), new Color(0, 0, 0, .85f)), (Math.Max(1.2f, s * .18f), Gold) }) { DrawLine(tip, end, tone, wide, true); DrawLine(mid - side * .8f, mid + side * .8f, tone, wide, true); }
    }
    private static string Capital(string text) => char.ToUpper(text[0]) + text[1..];
    private void DrawQueue(SkirmishActor producer, byte[] slots, Vector2 at, float room)
    {
        bool placing = game.PlacingBuilding || game.PlacingBridge; int first = Array.FindIndex(slots, s => s != 0xff); var template = game.Battle.TemplateOf(slots[first]);
        float share = !placing && first == 0 && producer.Record[0x27] <= template.InitialCondition ? (float)producer.Record[0x27] / Math.Max(1, (int)template.InitialCondition) : 0; bool working = producer.Record[0x15] != 0;
        string head = placing ? $"Укажите место: {(game.PlacingSmithy ? "Кузница" : template.Name)}" : working ? $"Готовится: {template.Name}" : $"В очереди: {template.Name}", missing = placing || working ? "" : game.Battle.MissingForUnit(template);
        Write(head, at, Fit(_bold, head, 21, room - 60), Ink, true); if (placing) { if (!game.PlacingLeader) Write((game.MovingBuilding != null ? "Перенос за половину цены, правая кнопка отменяет" : "Можно ставить подряд, правая кнопка заканчивает"), at + new Vector2(0, 32), Fit(_font, (game.MovingBuilding != null ? "Перенос за половину цены, правая кнопка отменяет" : "Можно ставить подряд, правая кнопка заканчивает"), 17, room), Dim); return; }
        Write($"{share * 100:0} %", new(at.X + room, at.Y), 21, Dim, false, true); Bar(new Rect2(at + new Vector2(0, 32), new Vector2(room, 10)), share, new Color("e0a63c"));
        if (missing != "") Write(missing, at + new Vector2(0, 46), Fit(_font, missing, 17, room), new Color("ff8f6a"));
        for (int k = 0; k < 5; k++) { var r = QueueRect(k); if (slots[k] != 0xff) Kind(slots[k], r); else DrawRect(S(r), new Color(CellBack, .5f)); bool over = slots[k] != 0xff && r.HasPoint(Mouse); Box(r, Colors.Transparent, over ? Gold : slots[k] != 0xff ? Bronze : Edge); if (over) Write("×", new(r.End.X - 5, r.Position.Y - 4), 24, new Color("ff8f6a"), true, true, true); }
    }
    /// <summary>Tests: a point of the layout in place of the real pointer.</summary>
    public Vector2? Pointer { get; set; }
    private Vector2 Mouse => Pointer ?? ToLayout(GetViewport().GetMousePosition());
    /// <summary>The picture of the button «Ремонт» of the original.</summary>
    private int RepairButton => _repairButton ??= _armies[2].Templates.SelectMany(t => t.Slots).First(s => s.Label == "Ремонт" && s.Button != null).Button!.Value;
    private int? _repairButton;
    private void DrawCard()
    {
        Box(CardRect, new Color("0d050299"), Edge); var card = game.Battle.Outcome == "" ? Commands.Card() : []; bool live = overlay.MapActive; RemakeCommand? hover = null;
        for (int cell = 0; cell < RemakeCommands.Cells; cell++)
        {
            var r = CellRect(cell); if (card.FirstOrDefault(c => c.Cell == cell) is not { } command) { Box(r, new Color(CellBack, .4f), new Color(Edge, .5f)); continue; }
            bool over = live && r.HasPoint(Mouse); if (over) hover = command; bool pressed = over && Input.IsMouseButtonPressed(MouseButton.Left); var light = !command.Enabled || !live ? new Color(.38f, .38f, .38f) : pressed ? new Color(.75f, .75f, .75f) : over ? new Color(1.18f, 1.18f, 1.18f) : Colors.White;
            DrawRect(S(r), CellBack);
            if (command.Slot is { } slot) Cut($"army0{slot.Army}_buttons", _armies[slot.Army].Buttons.Region(slot.Button!.Value), r, .96f, light);
            else if (command.Mending) Cut($"army02_buttons", _armies[2].Buttons.Region(RepairButton), r, .96f, command.Armed ? light : light.Darkened(.5f));
            else if (command.Smithy) SmithyFace(r, light);
            else if (command.Upgrade is { } upgrade) UpgradePicture(upgrade, r, light, true);
            else if (command.Lesson is { } lesson) LessonPicture(command, lesson, r, light);
            else if (command.Craft != WorkerCraft.None) CraftPicture(command, r, light);
            else if (command.Page >= 0) PagePicture(command.Page, r, light);
            else if (command.Research is { } topic) ResearchPicture(command, topic, r, light);
            else if (command.Grade != GradeAct.None) GradePicture(command, r, light);
            else if (command.Act != UnitAct.None) ActPicture(command.Act, r, light);
            else if (!command.Repeat) Kind(command.Item!.TemplateIndex, r, light);
            if (command.Tower != TowerKind.Plain) TowerPicture(command.Tower, r, light);
            if (command.Hold)
            {   // a stake in the ground
                var c = ToScreen(r.GetCenter()); float u = Unit; var tint = new Color("ffd36b") * light;
                foreach (var (size, tone) in new[] { (6.5f, new Color(0, 0, 0, .75f)), (3.5f, tint) }) { DrawLine(c + new Vector2(-20, 17) * u, c + new Vector2(20, 17) * u, tone, size * u, true); DrawLine(c + new Vector2(0, -16) * u, c + new Vector2(0, 8) * u, tone, size * u, true); }
                DrawColoredPolygon([c + new Vector2(0, 15) * u, c + new Vector2(-8, 4) * u, c + new Vector2(8, 4) * u], tint);
            }
            if (command.Patrol)
            {   // there and back
                var c = ToScreen(r.GetCenter()); float u = Unit; var tint = new Color("ffd36b") * light;
                foreach (int side in new[] { -1, 1 })
                {
                    var from = c + new Vector2(-20 * side, 9 * side) * u; var to = c + new Vector2(16 * side, 9 * side) * u; DrawLine(from, to, new Color(0, 0, 0, .75f), 7 * u, true); DrawLine(from, to, tint, 3.5f * u, true);
                    DrawColoredPolygon([to + new Vector2(9 * side, 0) * u, to + new Vector2(-3 * side, -8) * u, to + new Vector2(-3 * side, 8) * u], tint);
                }
            }
            if (command.Mending || command.Repeat)
            {   // the round arrow: by itself
                var c = ToScreen(r.GetCenter()); float size = 21 * Unit; var tint = command.Armed ? new Color("8fe05a") : new Color("8a7a66"); var tip = c + Vector2.Right.Rotated(5.2f) * size;
                DrawArc(c, size, .3f, 5.2f, 32, new Color(0, 0, 0, .7f), 6 * Unit, true); DrawArc(c, size, .3f, 5.2f, 32, tint, 3 * Unit, true);
                var along = Vector2.Right.Rotated(5.2f + Mathf.Pi / 2); var across = Vector2.Right.Rotated(5.2f); DrawColoredPolygon([tip + along * 9 * Unit, tip + across * 7 * Unit, tip - across * 7 * Unit], tint);
            }
            Box(r, Colors.Transparent, command.Armed || over ? Gold : Edge, command.Armed ? 3 : 1.5f);
            Write(command.Key, r.Position + new Vector2(5, 0), 16, new Color("ffe2a0"), true, false, true);
            if (Commands.Keeps(command) && overlay.Producers.Wanted(game.Selection.Single(), command.Item!.TemplateIndex) is > 0 and var keep) Write($"{overlay.Producers.Have(game.Battle.Find(game.Selection.Single())!, command.Item.TemplateIndex)}/{keep}", new(r.End.X - 5, r.End.Y - 25), 19, new Color("8fe05a"), true, true, true);
        }
        if (hover != null) DrawHint(hover);
    }
    private void DrawReturns()
    {
        if (overlay.ReturnList is not { } list || !overlay.MapActive) return;
        DrawBox();
        Write("Сохранения", ReturnBox.Position + new Vector2(24, 8), 26, Ink, true); Write(KeySettings.Name("saves"), new(ReturnBox.End.X - 24, ReturnBox.Position.Y + 12), 21, Dim, false, true); int autos = list.Count(p => !p.Own);
        Write(autos > 0 ? "Автосохранения, каждые 5 минут" : "Автосохранений пока нет: первое через 5 минут игры", ReturnBox.Position + new Vector2(24, 42), 18, Dim); Write("Ваши места: щелчок загружает", ReturnBox.Position + new Vector2(24, 219), 19, Dim);
        for (int k = 0; k < list.Count; k++)
        {
            var r = ReturnRect(k); var point = list[k]; bool save = point.Own && SaveRect(k).HasPoint(Mouse), over = r.HasPoint(Mouse) && !save; Box(r, Well, over ? Gold : Edge, 2);
            var face = new Rect2(r.Position + new Vector2(4, 4), new Vector2(228, 98)); if (point.Picture != null) DrawTextureRectRegion(point.Picture, S(face), new Rect2(0, 21, 320, 138), over ? Colors.White : new Color(.85f, .85f, .85f)); else DrawRect(S(face), new Color(CellBack, .6f));
            if (point.Empty) { Write("Свободно", new(face.GetCenter().X - TextWidth(_bold, "Свободно", 21) / 2, face.GetCenter().Y - 4), 21, Dim, true); Write("щелчок сохраняет игру", r.Position + new Vector2(10, 112), 18, Dim); }
            else
            {
                int minutes = (int)point.Age.TotalMinutes; string ago = minutes < 1 ? "только что" : minutes < 120 ? $"{minutes} мин назад" : minutes < 2880 ? $"{minutes / 60} ч назад" : $"{minutes / 1440} дн. назад";
                Write(point.Title, r.Position + new Vector2(10, 101), Fit(_bold, point.Title, 19, 216), Ink, true); Write(ago, r.Position + new Vector2(10, 123), 17, Dim);
            }
            if (!point.Own || point.Empty) continue;
            var button = SaveRect(k); bool sure = overlay.Replacing == k; string word = sure ? "Заменить?" : "Сохранить"; Box(button, new Color("2c1408e0"), save || sure ? Gold : Bronze, 1.5f); Write(word, new(button.GetCenter().X - TextWidth(_bold, word, 17) / 2, button.Position.Y + 2), 17, sure ? new Color("ff8f6a") : Ink, true);
        }
    }
    /// <summary>The time stands: said over the map.</summary>
    private void DrawHalt()
    {
        if (!overlay.Halted || !overlay.MapActive || overlay.WindowOpen) return; const string text = "Пауза. Приказы можно отдавать";
        float width = TextWidth(_bold, text, 24) + 48; var r = new Rect2(Wide / 2 - width / 2, 62, width, 44); Box(r, new Color("160a05e0"), Bronze, 2); Write(text, r.Position + new Vector2(24, 6), 24, Gold, true);
    }
    private void DrawHint(RemakeCommand command)
    {
        if (command.Upgrade is { } upgrade) { UpgradeHint(command, upgrade); return; }
        if (command.Grade != GradeAct.None) { GradeHint(command); return; } if (command.Lesson is { } lesson) { LessonHint(command, lesson); return; }
        var price = command.Item is not { } item ? default : command.Smithy ? Skirmish.SmithyPrice : command.Tower != TowerKind.Plain ? game.Battle.TowerPrice(command.Tower) : Skirmish.Price(item.Template); bool free = Commands.Keeps(command) && (game.Battle.Cheats & SkirmishCheats.FreeUnits) != 0; if (free) price = default; string missing = command.Why != "" ? command.Why : command.Item != null ? game.Battle.MissingResources(price) : "";
        bool tip = missing == "" && Commands.Keeps(command); if (tip) missing = overlay.Producers.Wanted(game.Selection.Single(), command.Item!.TemplateIndex) is > 0 and var keep ? $"Держать {keep}, сейчас {overlay.Producers.Have(game.Battle.Find(game.Selection.Single())!, command.Item!.TemplateIndex)} (колесо мыши, Shift+щелчок: 999 или снять)" : "Колесо мыши: сколько держать всегда, Shift+щелчок: держать 999";
        bool priced = command.Item != null; float height = 40 + (priced ? 32 : 0) + (missing != "" ? 26 : 0), width = Math.Max(priced ? 352 : 300, Math.Max(TextWidth(_bold, command.Label, 21) + 80, TextWidth(_font, missing, 17) + 32));
        var r = new Rect2(Wide - 16 - width, 756 - height, width, height); Box(r, new Color("160a05f0"), Bronze, 2);
        Write(command.Label, r.Position + new Vector2(16, 7), 21, Ink, true); if (command.Key != "") Write($"[{command.Key}]", new(r.End.X - 16, r.Position.Y + 7), 21, Dim, false, true);
        if (!priced && missing != "") Write(missing, r.Position + new Vector2(16, 36), 17, command.Enabled ? Dim : new Color("ff8f6a"));
        if (!priced) return; float x = r.Position.X + 16, y = r.Position.Y + 38;
        foreach (var (icon, value) in new[] { (1, price.First), (2, price.Second), (0, price.Third) })
            if (value > 0) { DrawTextureRectRegion(Picture("campaign_resources"), S(new Rect2(x, y + 2, 34, 19)), new Rect2(icon * 128, 0, 117, 64)); Write(value.ToString(), new(x + 38, y - 1), 19, Ink, true); x += 82; }
        if (free) Write("Бесплатно", new(x, y - 1), 19, new Color("a9dc7a"), true); if (price.Fourth > 0) Write($"Люди {price.Fourth}", new(x, y - 1), 19, Ink, true);
        if (missing != "") Write(missing, new(r.Position.X + 16, y + 28), 17, tip ? Dim : new Color("ff8f6a"));
    }
}
