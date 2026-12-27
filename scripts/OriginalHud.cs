using Godot;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>Game screen of the original in its own 640×480 coordinates (docs/interface.md): frame SCREENS.SCR #0 with the
/// map window 16..463, resource counters, minimap 128×128 at (488, 32), selection name and bars, «Меню» and the menu panel
/// SCREENS.SCR #2. Positions were measured on DOSBox screenshots of the original; hit areas of buttons are approximate.</summary>
public partial class OriginalHud : Node2D
{
    public static readonly Vector2 Size = new(640, 480);
    public static readonly Rect2 MapWindow = new(16, 16, 448, 448);
    public static readonly Rect2 Minimap = new(488, 32, 128, 128);
    public static readonly Rect2 MenuButton = new(486, 0, 130, 22);
    public static readonly Rect2 DiplomacyButton = new(480, 446, 146, 30);
    // Menu panel (placed at x = 464): Назад, Панорама −/+, Игра −/+, Пауза, Выход.
    public static readonly Rect2 BackButton = new(490, 0, 126, 22);
    public static readonly Rect2 ScrollSlower = new(470, 78, 18, 20), ScrollFaster = new(624, 78, 18, 20);
    public static readonly Rect2 GameSlower = new(470, 124, 18, 20), GameFaster = new(624, 124, 18, 20);
    public static readonly Rect2 PauseButton = new(494, 402, 124, 24), ExitButton = new(494, 428, 124, 24);
    /// <summary>Port addition: «Экран» (screen settings) on the empty wood between «Тест» and «Пауза».</summary>
    public static readonly Rect2 ScreenButton = new(488, 340, 128, 28);
    private static readonly int[] CounterX = [66, 159, 260, 365];
    private readonly Dictionary<int, Color> _uiColors = [];
    private static readonly Rect2 HealthBar = new(572, 176, 9, 50), ExperienceBar = new(587, 176, 9, 50);

    public SkirmishMain Game { get; set; } = null!;
    /// <summary>Logical width of the screen: 640 as in the original (4:3); wider screens widen the map window to the left of the
    /// panel, which keeps the original pixels and stays at the right edge (port extension, docs/interface.md «Широкий экран»).</summary>
    public float Width { get; set; } = 640;
    public float Shift => Width - 640;
    public Rect2 MapRect => new(16, 16, Width - 192, 448);
    /// <summary>Point of the original 640×480 frame in the current logical screen (panel points move right by <see cref="Shift"/>).</summary>
    public Vector2 FromClassic(Vector2 point) => point.X >= 464 ? point + new Vector2(Shift, 0) : point;
    /// <summary>Logical point back to the original frame for hit tests of the panel.</summary>
    public Vector2 ToClassic(Vector2 point) => point.X >= 464 + Shift ? point - new Vector2(Shift, 0) : point;
    public bool MenuOpen { get; set; }
    /// <summary>For a game that draws a panel of its own (docs/remake.md): the frame, the counters, the small map, the selection and the list «Выбор» are neither drawn nor clicked; the windows, the menu and the cursor stay. Off in the port.</summary>
    public bool PanelHidden { get; set; }
    /// <summary>Order button slots: two columns, 71 px apart, rows 43 px apart from (485, 313); rows 1–2 measured, row 3 assumed.</summary>
    public static Rect2 Slot(int index) => new(485 + index % 2 * 71, 313 + index / 2 * 43, 69, 35);
    public static readonly Vector2 PortraitAt = new(482, 176);
    public InterfaceArmy Army { get; private set; } = null!;
    private InterfaceAtlas _heroes = null!;
    /// <summary>The panels of the armies 1..3: a unit shows the picture and the buttons of its own army file (type 5: the frame +15 of the army +14).</summary>
    private readonly Dictionary<int, InterfaceArmy> _armies = [];
    private readonly Dictionary<string, Texture2D> _armyAtlases = [];
    private Texture2D Atlas(string file) => _armyAtlases.TryGetValue(file, out var known) ? known : _armyAtlases[file] = GD.Load<Texture2D>(InterfaceData.Root + file);
    private Texture2D _portraits = null!, _heroAtlas = null!;
    private Texture2D _frame = null!, _menuPanel = null!, _blankButton = null!;
    private OriginalFont _font = null!, _red = null!;
    private InterfaceAtlas? _cursor;
    private Texture2D? _cursorTexture;
    private Input.MouseModeEnum? _previousMouseMode;
    private CursorAnimation _cursorAnimation;
    private double _cursorTime;
    public uint CursorFrame => _cursorAnimation.Frame;

    public override void _Ready()
    {
        TextureFilter = TextureFilterEnum.Nearest;
        var data = InterfaceData.Load();
        foreach (var (index, rgb) in data.UiColors) _uiColors[index] = new Color(rgb[0] / 255f, rgb[1] / 255f, rgb[2] / 255f);
        _cursor = data.WorkCursors ?? data.ArrowCursor;
        if (_cursor != null)
        {
            _cursorTexture = GD.Load<Texture2D>(InterfaceData.Root + _cursor.Atlas);
            if (DisplayServer.GetName() != "headless")
            { _previousMouseMode = Input.MouseMode; Input.MouseMode = Input.MouseModeEnum.Hidden; }
        }
        _frame = InterfaceData.Screen("game_frame"); _menuPanel = InterfaceData.Screen("panel_menu"); _blankButton = InterfaceData.Screen("button_blank");
        foreach (var army in data.Armies) { _armies[army.Army] = army; foreach (var template in army.Templates) { template.Army = army.Army; foreach (var slot in template.Slots) slot.Army = army.Army; } }
        Army = _armies[2]; _heroes = data.HeroPortraits; _pictures = data.ItemPictures;
        _portraits = Atlas(Army.Portraits.Atlas);
        _heroAtlas = GD.Load<Texture2D>(InterfaceData.Root + _heroes.Atlas);
        _font = OriginalFont.Load(data, "FONT_01.FNT"); _red = OriginalFont.Load(data, "FONT_01.FNT", "font_font_01_red.png");
    }

    public override void _Process(double delta)
    {
        if (_cursor == null || Game?.Battle == null) return;
        _cursorTime += Math.Max(0, delta) * OriginalCursorRules.TimerHz;
        if (!Game.Battle.Paused)
            _cursorAnimation = OriginalCursorRules.Step(_cursorAnimation, unchecked((byte)(ulong)_cursorTime),
                Game.CursorFamily.First, Game.CursorFamily.Last);
        QueueRedraw();
    }

    public override void _ExitTree()
    {
        if (_previousMouseMode is { } previous && Input.MouseMode == Input.MouseModeEnum.Hidden) Input.MouseMode = previous;
    }

    public override void _Draw()
    {
        if (PanelHidden) { DrawOverForeignPanel(); return; }
        // Letterbox: everything outside the logical screen stays black.
        DrawRect(new Rect2(-4000, -4000, Width + 8000, 4000), Colors.Black); DrawRect(new Rect2(-4000, 480, Width + 8000, 4000), Colors.Black);
        DrawRect(new Rect2(-4000, 0, 4000, 480), Colors.Black); DrawRect(new Rect2(Width, 0, 4000, 480), Colors.Black);
        DrawFrame();
        if (Game?.Battle == null) return;
        var b = Game.Battle;
        _font.Draw(this, new Vector2(CounterX[0], 0), b.Metal.ToString());
        _font.Draw(this, new Vector2(CounterX[1], 0), b.Gold.ToString());
        _font.Draw(this, new Vector2(CounterX[2], 0), b.Wood.ToString());
        _red.Draw(this, new Vector2(CounterX[3], 0), b.FreePeople.ToString());
        DrawSetTransform(new Vector2(Shift, 0));
        if (MenuOpen) DrawMenuPanel();
        else { DrawMinimap(); DrawSelection(); }
        DrawSetTransform(Vector2.Zero);
        DrawBuildList();
        DrawPauseAndCursor(b);
    }
    private void DrawMenuPanel()
    {
        DrawTexture(_menuPanel, new Vector2(464, 0)); DrawSlider(103, Game.Pan, 16); DrawSlider(151, Game.GameSpeed - 0xef, 15);
        DrawTexture(_blankButton, ScreenButton.Position);
        _font.Draw(this, new Vector2(ScreenButton.GetCenter().X - _font.Width("Экран") / 2f, ScreenButton.Position.Y + 7), "Экран");
    }
    /// <summary>What is left of the screen with <see cref="PanelHidden"/>.</summary>
    private void DrawOverForeignPanel()
    {
        if (Game?.Battle == null) return;
        if (MenuOpen) { DrawSetTransform(new Vector2(Shift, 0)); DrawMenuPanel(); DrawSetTransform(Vector2.Zero); }
        DrawBuildList(); DrawPauseAndCursor(Game.Battle);
    }
    private void DrawPauseAndCursor(Skirmish b)
    {
        if (b.Paused)
        {
            var at = new Vector2(MapRect.GetCenter().X - 79, 224);
            DrawRect(new Rect2(at, 158, 24), new Color(0, 0, 0, .85f));
            _font.Draw(this, at + new Vector2(8, 4), "ПАУЗА (Esc)");
        }
        if (!PointerElsewhere && !DisplaySettings.WindowOpen && GetViewport().GetVisibleRect().HasPoint(GetViewport().GetMousePosition())) DrawPointer(this, GetLocalMousePosition());
    }
    /// <summary>For a game with windows of its own (docs/remake.md): the pointer is drawn by it, over everything. Off in the port.</summary>
    public bool PointerElsewhere { get; set; }
    /// <summary>One frame of the cursors of the game, its corner at the place.</summary>
    public void DrawCursorFrame(CanvasItem on, Vector2 at, int frame) { if (_cursor != null && _cursorTexture != null) on.DrawTextureRectRegion(_cursorTexture, new Rect2(at, new Vector2(32, 32)), _cursor.Region(frame - _cursor.FirstSprite)); }
    public void DrawPointer(CanvasItem on, Vector2 at, bool arrow = false)
    {
        if (_cursor == null || _cursorTexture == null) return;
        on.DrawTextureRectRegion(_cursorTexture, new Rect2(at - Vector2.One * (arrow ? 0 : Game?.CursorHotSpot ?? 0), new Vector2(32, 32)),
            _cursor.Region((arrow ? OriginalScrollRules.Arrow.First : (int)CursorFrame) - _cursor.FirstSprite));
    }

    /// <summary>Frame SCREENS.SCR #0: its left part 0..463, the right part 464..639 at the right edge, and for wider screens the
    /// gap of the top and bottom borders filled with copies of the plain stretch 384..463 (no icons there).</summary>
    private void DrawFrame()
    {
        DrawTextureRectRegion(_frame, new Rect2(0, 0, 464, 480), new Rect2(0, 0, 464, 480));
        for (float x = 464; x < 464 + Shift; x += 80)
        {
            float w = Math.Min(80, 464 + Shift - x);
            DrawTextureRectRegion(_frame, new Rect2(x, 0, w, 16), new Rect2(384, 0, w, 16));
            DrawTextureRectRegion(_frame, new Rect2(x, 464, w, 16), new Rect2(384, 464, w, 16));
        }
        DrawTextureRectRegion(_frame, new Rect2(464 + Shift, 0, 176, 480), new Rect2(464, 0, 176, 480));
    }

    /// <summary>Slider of the menu panel as seen on DOSBox screenshots: two 1-px lines at y and y + 5 from x = 491 over a 124-px track,
    /// gold (186,146,12) for round(value · 124 / max) pixels, black for the rest (measured; the drawing routine is not found yet).</summary>
    private void DrawSlider(int y, int value, int maximum)
    {
        int lit = (int)Math.Round(Math.Clamp(value, 0, maximum) * 124.0 / maximum, MidpointRounding.AwayFromZero);
        var gold = new Color(186 / 255f, 146 / 255f, 12 / 255f);
        foreach (int row in new[] { y, y + 5 })
        {
            DrawRect(new Rect2(491, row, 124, 1), Colors.Black);
            if (lit > 0) DrawRect(new Rect2(491, row, lit, 1), gold);
        }
    }

    /// <summary>The visible part of the row <paramref name="k"/> of the open list «Выбор» (<see cref="OriginalBuildPanel"/>) in the logical screen; empty when it is rolled out of the map window.</summary>
    public Rect2 BuildItemRect(int k) => Game.BuildPanel is { } panel && k < panel.Rows.Count && OriginalGroupPanel.Visible(panel.Rows[k]) is { } r ? new(r.X + Shift, r.Y, r.Width, r.Height) : new();
    /// <summary>The template of the row of the open list under the point.</summary>
    public int? BuildItemAt(Vector2 logical)
    {
        if (Game?.Battle == null || PanelHidden || MenuOpen || Game.LabDialog != null || Game.BuildPanel is not { } panel) return null;
        for (int k = panel.Rows.Count - 1; k >= 0; k--) if (BuildItemRect(k).HasPoint(logical)) return panel.Rows[k][2];
        return null;
    }

    /// <summary>The laboratory's research list: a status row, then one row per researchable item (text of the TRE record and its cost).</summary>
    public Rect2 LabRowRect(int k) => new(460 + Shift - LabWidth, 105 + 22 * k, LabWidth, 20);
    /// <summary>The list of the laboratory (the port's own) is as wide as its longest line and grows to the left, away from the small map.</summary>
    private float LabWidth => Math.Max(198, 8 + LabLines().Max(_font.Width));
    internal IEnumerable<string> LabLines() => Game.LabRows().Select(row => $"{row.Text} {row.Cost}").Prepend(LabTitle);
    private string LabTitle => Game.SelectedLab is { } lab && Game.Battle.Researching(lab) is { } r ? $"{r.Text}: {r.Remaining}" : "Лаборатория: выберите исследование";
    public Skirmish.ResearchRow? LabRowAt(Vector2 logical)
    {
        if (Game?.Battle == null || Game.SelectedLab == null || Game.LabDialog != null || MenuOpen || PanelHidden) return null;
        var rows = Game.LabRows();
        for (int k = 0; k < rows.Count; k++) if (LabRowRect(k + 1).HasPoint(logical)) return rows[k];
        return null;
    }
    private LabScreenData? _labScreen;
    private Texture2D? _labPicture;
    private readonly Dictionary<string, Texture2D> _labAtlases = [];
    /// <summary>The map window that 54B4 covers with the picture of army__02.pic (14E51 at 16, 16).</summary>
    public Rect2 LabScreenRect => _labScreen is { } d ? new(d.Origin[0], d.Origin[1], d.Size[0], d.Size[1]) : new(16, 16, 448, 448);
    /// <summary>The screen «Вход»: the picture in the map window and every widget's frame +17 at +4/+8 (E08B, type 0, +10 = 8: the opaque blit 1DF08).</summary>
    /// <summary>The rows of the group panel (type 5: 1E153 draws the picture +15 of the army +14 at the row point + 10h, clipped to the 1C0h × 1C0h view) through
    /// the colour table +10, and the name of the hovered kind (5CD9) (FADE_COL.TAB; the fade of E571/E5AB: 4 over the row, 0Ch pressed, 8 at rest, by steps of one).</summary>
    private void DrawGroupPanel()
    {
        if (Game.GroupPanel is not { } panel) return;
        for (int k = 0; k < panel.Rows.Count && k < Game.GroupPanelActors.Count; k++)
        {
            if (OriginalGroupPanel.Visible(panel.Rows[k]) is not { } r || Template(Game.GroupPanelActors[k]) is not { } template) continue;
            // E28F: the row is drawn through the table [19F6] + 100h * +10 (FADE_COL.TAB); +10 walks 4..0Ch by E571/E5AB.
            var army = _armies[template.Army];
            var faded = army.FadedPortraits.Region(template.Portrait, panel.Rows[k][0x10]);
            var cell = faded ?? army.Portraits.Region(template.Portrait);
            var atlas = Atlas(faded != null ? army.FadedPortraits.Atlas : army.Portraits.Atlas);
            DrawTextureRectRegion(atlas, new Rect2(r.X, r.Y, r.Width, r.Height), new Rect2(cell.Position + new Vector2(r.SourceX, r.SourceY), r.Width, r.Height));
        }
        // 5CD9 of the record 2A0 (queued by 59DE): the name of the hovered kind on the line under the map (6C66 at 14h, 1D0h; 674F clears it when the pointer leaves).
        if (panel.Shown is { } shown)
            for (int k = 0; k < panel.Rows.Count && k < Game.GroupPanelActors.Count; k++)
                if (panel.Rows[k][2] == shown.Template && panel.Rows[k][0x14] == shown.Army)
                { _font.Draw(this, new Vector2(OriginalGroupPanel.NameX - Shift, OriginalGroupPanel.NameY), Game.GroupPanelActors[k].Source.TemplateName); break; }   // the line starts at the left edge of the map window, which a wide screen does not move
    }
    /// <summary>The row of the group panel under the point, if any.</summary>
    public int? GroupRowAt(Vector2 point)
    {
        if (Game?.GroupPanel is not { } panel) return null;
        for (int k = 0; k < panel.Rows.Count; k++)
            if (OriginalGroupPanel.Visible(panel.Rows[k]) is { } r && new Rect2(r.X + Shift, r.Y, r.Width, r.Height).HasPoint(point)) return k;
        return null;
    }
    private void DrawLabScreen()
    {
        _labScreen ??= InterfaceData.Load().LabScreen;
        if (_labScreen == null || Game.LabDialog is not { } dialog) return;
        _labPicture ??= GD.Load<Texture2D>(InterfaceData.Root + _labScreen.Screen);
        DrawRect(MapRect, Colors.Black);   // port: on a screen wider than 640 the map window is wider than the 448 px of the picture; the rest stays black, the map is covered as in the original
        DrawTexture(_labPicture, LabScreenRect.Position);
        for (int k = 0; k < dialog.Widgets.Length && k < _labScreen.Widgets.Count; k++)
        {
            var w = _labScreen.Widgets[k];
            if (w.Region(dialog.Frame(k)) is not { } region) continue;   // a frame outside the exported ones (rate 0 = 69Ah is no raw frame of this size) is not drawn
            if (!_labAtlases.TryGetValue(w.Atlas, out var atlas)) _labAtlases[w.Atlas] = atlas = GD.Load<Texture2D>(InterfaceData.Root + w.Atlas);
            DrawTextureRectRegion(atlas, new Rect2(w.X, w.Y, w.Width, w.Height), region);
        }
    }
    private void DrawLabList(SkirmishActor lab)
    {
        var running = Game.Battle.Researching(lab);
        DrawRect(LabRowRect(0), new Color(.12f, .07f, .03f, .9f));
        _font.Draw(this, LabRowRect(0).Position + new Vector2(4, 3), LabTitle);
        var rows = Game.LabRows();
        for (int k = 0; k < rows.Count; k++)
        {
            var rect = LabRowRect(k + 1);
            DrawRect(rect, running == null ? new Color(.25f, .15f, .07f, .9f) : new Color(.14f, .1f, .07f, .9f));
            _font.Draw(this, rect.Position + new Vector2(4, 3), $"{rows[k].Text} {rows[k].Cost}");
        }
    }

    /// <summary>The inventory window of the original (<see cref="OriginalInventoryWindow"/>): every row is a type 5 widget (+14 = FFh) that E28F draws from the sprite file
    /// [191A] = WORK.SPR (frame +15 = the word [4191h + 19h · code]) through the table FADE_COL.TAB + 100h · +10, like the group rows; 127AD writes the name of the hovered
    /// item on the line under the map (6C66 at 14h, 1D0h).</summary>
    private void DrawInventory()
    {
        if (Game.InventoryWindow is not { } window || MenuOpen) return;
        var pictures = _pictures;
        foreach (var w in window.Widgets())
        {
            if ((w[0] & 0x7f) != 5 || pictures == null || OriginalInventoryWindow.Visible(w) is not { } r) continue;
            int index = Array.IndexOf(pictures.Sprites, (int)BinaryPrimitives.ReadUInt16LittleEndian(w.AsSpan(0x15)));
            if (index < 0 || pictures.Region(index, w[0x10]) is not { } cell) continue;
            _itemPictures ??= GD.Load<Texture2D>(InterfaceData.Root + pictures.Atlas);
            DrawTextureRectRegion(_itemPictures, InventoryRowRect(r), new Rect2(cell.Position + new Vector2(r.SourceX, r.SourceY), r.Width, r.Height));
        }
        if (window.Shown is { } code && !PanelHidden) _font.Draw(this, new Vector2(OriginalInventoryWindow.NameX, OriginalInventoryWindow.NameY), Game.Battle.ItemName(code));   // the line under the map; a foreign panel stands there and writes the name itself
    }
    /// <summary>Where a visible part of a row stands: at the right edge of the map window, which a wide screen moves by <see cref="Shift"/>. The picture and the mouse go by the same place.</summary>
    private Rect2 InventoryRowRect((int X, int Y, int Width, int Height, int SourceX, int SourceY) r) => new(r.X + Shift, r.Y, r.Width, r.Height);
    /// <summary>The visible rows of the inventory window with their codes.</summary>
    public IEnumerable<(byte Code, Rect2 Rect)> InventoryRows()
    {
        if (Game?.InventoryWindow is not { } window) yield break;
        foreach (var w in window.Widgets())
            if ((w[0] & 0x7f) == 5 && OriginalInventoryWindow.Visible(w) is { } r) yield return (w[2], InventoryRowRect(r));
    }
    private Texture2D? _itemPictures; private InterfaceFadedAtlas? _pictures;
    /// <summary>A row of the inventory window under the point.</summary>
    public bool InventoryRowAt(Vector2 point) => InventoryRows().Any(r => r.Rect.HasPoint(point));

    private void DrawBuildList()
    {
        if (Game.LabDialog != null) DrawLabScreen();   // under the dialogs and the inventory, like the map it replaces
        DrawMessages();
        if (Game.ManuscriptOpen) DrawManuscript();   // its parts come after the rows of the inventory in the queue
        else DrawInventory();
        if (Game.LabDialog != null || Game.ManuscriptOpen) return;
        if (Game.SelectedLab is { } lab && !MenuOpen && !PanelHidden) { DrawLabList(lab); return; }
        if (PanelHidden || MenuOpen || Game.BuildPanel is not { } panel) return;
        foreach (var row in panel.Rows)
        {
            if (OriginalGroupPanel.Visible(row) is not { } r) continue;
            // E28F: through the table [19F6] + 100h * +10 (FADE_COL.TAB): 8 at rest, 4 under the pointer, 1Ah (grey) for a building that cannot be paid for (6294).
            int portrait = Army.Templates[row[2]].Portrait; var faded = Army.FadedPortraits.Region(portrait, row[0x10]);
            var cell = faded ?? Army.Portraits.Region(portrait);
            DrawTextureRectRegion(faded != null ? Atlas(Army.FadedPortraits.Atlas) : _portraits, new Rect2(r.X + Shift, r.Y, r.Width, r.Height), new Rect2(cell.Position + new Vector2(r.SourceX, r.SourceY), r.Width, r.Height));
        }
        if (panel.Shown is { } shown) DrawPrice(Game.Battle.TemplateOf(shown));
    }

    /// <summary>5CD9: the name at (14h, 1D0h) and the prices that are not zero, one after another from x = AAh: the icon and, 28h further, the figure; the next one stands 46h further (DOSBox screenshot of the hovered barracks).</summary>
    private void DrawPrice(TemplateEntry template)
    {
        var price = Skirmish.Price(template); int x = 0xaa;
        _font.Draw(this, new Vector2(20, 464), template.Name);
        foreach (var (src, inset, value) in new[] { (38, 2, price.First), (132, 3, price.Third), (224, -4, price.Second), (326, -4, price.Fourth) })   // the icons are cut from the top bar of the frame
        {
            if (value == 0) continue;
            int width = src is 38 or 132 ? 28 : 38;
            DrawTextureRectRegion(_frame, new Rect2(x + inset, 464, width, 16), new Rect2(src, 0, width, 16));
            _font.Draw(this, new Vector2(x + 0x28, 464), value.ToString()); x += 0x46;
        }
    }

    /// <summary>The queue of the selected building on the panel (64AD, the block L3:216h): the pictures of the slots +22..+26 at y = F2h, the first at x = 1E4h, every next one 0Fh to the right and under the previous;
    /// the name of the first order at (1E2h, E2h) and the bar of its progress +27 of the template's +45 at (1E2h, 12Ah), 50h × 9.</summary>
    public static Rect2 QueueRect(int slot) => new(0x1e4 + 0xf * slot, 0xf2, 80, 50);
    public static readonly Rect2 QueueBar = new(0x1e2, 0x12a, 80, 9);
    /// <summary>The templates of the five slots the panel shows (FFh — empty). A building being placed stands in the first slot alone (6342..634E).</summary>
    public byte[] QueueSlots()
    {
        if (Game.PlacingTemplate is { } placing) return [(byte)placing.TemplateIndex, 0xff, 0xff, 0xff, 0xff];
        if (Game.PlacingBridge) return [(byte)Game.Battle.LineIndex, 0xff, 0xff, 0xff, 0xff];
        return SingleUnit() is { } unit && Skirmish.ScriptProducer(unit) && unit.Alive ? unit.Record.AsSpan(0x22, 5).ToArray() : [0xff, 0xff, 0xff, 0xff, 0xff];
    }
    private void DrawQueue()
    {
        var slots = QueueSlots();
        for (int k = 4; k >= 0; k--)
            if (slots[k] < Army.Templates.Count) DrawTextureRectRegion(_portraits, QueueRect(k), Army.Portraits.Region(Army.Templates[slots[k]].Portrait));
        if (slots[0] >= Army.Templates.Count) return;
        var first = Game.Battle.TemplateOf(slots[0]); _font.Draw(this, new Vector2(0x1e2, 0xe2), first.Name);
        byte maximum = (byte)first.InitialCondition, progress = !Game.PlacingBuilding && !Game.PlacingBridge && SingleUnit() is { } unit ? unit.Record[0x27] : (byte)0;
        if ((progress == 0 || progress > maximum) && SingleUnit() is not { Record: [_, _, _, _, _, _, _, _, _, _, _, _, _, _, _, 1, ..] }) return;   // 6423 marks the bar for drawing only when +27 changes: orders that wait for «Построить» show none
        DrawBar(QueueBar, progress <= maximum ? progress : (byte)0, maximum, 0x94);   // 6423 keeps the bar when +27 is above +45
    }

    private void DrawMinimap()
    {
        DrawTextureRect(Game.SmallMap(), Minimap, false);
        var world = new Vector2(Game.Battle.Map.Width, Game.Battle.Map.Height) * 32;
        var view = Game.VisibleWorld();
        DrawRect(new Rect2(Minimap.Position + view.Position / world * Minimap.Size, view.Size / world * Minimap.Size), Colors.White, false, 1);
    }

    private SkirmishActor? SingleUnit()
    {
        var units = Game.Selection.Select(Game.Battle.Find).OfType<SkirmishActor>().ToArray();
        return units.Length == 1 ? units[0] : null;
    }

    /// <summary>5744..576F: a template with DAT[41] &amp; 0Fh = 0Fh is a leader: the panel shows the name +A4 of its participant and its own picture, 64 × 70, WORK.SPR C3h + [+B8]
    /// (Игорь 195, Олег 196, Эйрик 197, then the other rulers); null for every other object.</summary>
    public (string Name, int Sprite)? Leader(SkirmishActor unit)
    {
        if ((unit.Parameters[0x41] & 15) != 15 || unit.Record[3] >= Skirmish.ParticipantCapacity) return null;
        var part = Game.Battle.ParticipantRecord(unit.Record[3]); int sprite = 0xc3 + part[0xb8];
        if (part[0xb8] > 31) return null;   // the atlas holds C3h..E2h
        System.Text.Encoding.RegisterProvider(System.Text.CodePagesEncodingProvider.Instance);
        string name = System.Text.Encoding.GetEncoding(866).GetString(part.Slice(0xa4, 20)).Trim('\0', '\u00a0', ' ');
        return (name.Length > 0 ? name : unit.Source.TemplateName, sprite);
    }
    private void DrawSelection()
    {
        if (SingleUnit() is { } unit)
        {
            var leader = Leader(unit);
            _font.Draw(this, new Vector2(482, 160), leader?.Name ?? unit.Source.TemplateName);
            if (leader is { } face) DrawTextureRectRegion(_heroAtlas, new Rect2(PortraitAt, 64, 70), _heroes.Region(face.Sprite - _heroes.FirstSprite));
            else if (Template(unit) is { } template)
                DrawTextureRectRegion(Atlas(_armies[template.Army].Portraits.Atlas), new Rect2(PortraitAt, 80, 50), _armies[template.Army].Portraits.Region(template.Portrait));
            byte maximum = unit.Parameters[0x45], condition = (byte)Math.Clamp(unit.Health, 0, maximum);
            DrawBar(HealthBar, condition, maximum, OriginalStatusBarRules.HealthColor(condition, maximum));
            // +16 is experience for living units; buildings use it as a maintenance counter.
            DrawBar(ExperienceBar, unit.Structure ? (byte)0 : (byte)Math.Min(127, (int)unit.Record[0x16]), 127, 0x94);
        }
        else if (Game.Selection.Count > 1) { _font.Draw(this, new Vector2(482, 160), $"Выбрано: {Game.Selection.Count}"); DrawGroupPanel(); }
        var commands = Commands();
        for (int k = 0; k < commands.Length; k++)
            if (commands[k] is { Present: true, Button: { } button } command)
            {
                DrawTextureRectRegion(Atlas(_armies[command.Army].Buttons.Atlas), Slot(k), _armies[command.Army].Buttons.Region(button));
                if ((Game.PendingOrder, command.Mode, command.RawGroup) is (2, 1, 2) or (3, 2, 3) or (4, 4, 4) or (6, 6, 6) or (8, 8, 7))
                    DrawRect(Slot(k).Grow(-1), new Color("d5b85c"), false, 1);
            }
        var hover = CommandAt(ToClassic(GetLocalMousePosition()));
        string hint = hover != null ? OriginalCommandKeys.Hint(hover) : Game.PendingOrder switch
        {
            2 => "Укажите место", 3 => "Укажите врага", 4 => "Укажите лес", 8 => "Укажите шахту", _ => "",
        };
        DrawQueue();
        if (hover != null) _font.Draw(this, new Vector2(0x1c0 - _font.Width(hint), 0x1d0), hint);   // 5B9B..5BAC: the text of the button ends at x = 1C0h on the line under the map
        else if (QueueSlots()[0] == 0xff) DrawHint(hint);
    }

    // Placement and pending-order outlines are UI feedback of the port, not a recovered DOS drawing routine.
    private void DrawHint(string hint)
    {
        string line = ""; int y = 256;
        foreach (string word in hint.Split(' ', StringSplitOptions.RemoveEmptyEntries))
        {
            if (y >= 304) break;
            string next = line.Length == 0 ? word : line + " " + word;
            if (_font.Width(next) > 142 && line.Length != 0)
            { _font.Draw(this, new Vector2(482, y), line); y += 16; line = word; }
            else line = next;
        }
        if (line.Length != 0 && y < 304) _font.Draw(this, new Vector2(482, y), line);
    }

    public InterfaceSlot? CommandAt(Vector2 point)
    {
        if (MenuOpen) return null;
        var commands = Commands();
        for (int k = 0; k < commands.Length; k++)
            if (Slot(k).HasPoint(point) && commands[k] is { Present: true, Button: not null } command) return command;
        return null;
    }

    public bool Hotkey(Key key)
    {
        if (MenuOpen || Game.Battle.Paused || Game.Battle.Outcome != "") return false;
        int scan = OriginalCommandKeys.Scan(key);
        if (scan < 0) return false;
        var command = Commands().FirstOrDefault(c => c is { Present: true, Button: not null } && c.HotkeyScanCode == scan);
        var unit = Game.Battle.Actors.FirstOrDefault(a => Game.Selection.Contains(a.Id));
        if (command == null || unit == null) return false;
        Game.OrderSlot(unit, command); QueueRedraw(); return true;
    }

    /// <summary>Selection order follows the scene's owner/object list, rather than mouse insertion order.</summary>
    public InterfaceSlot?[] Commands()
    {
        var members = new List<CommandPanelMember>();
        foreach (var unit in Game.Battle.Actors.Where(a => Game.Selection.Contains(a.Id)))
        {
            if (!unit.Alive || unit.Team != 0 || Template(unit) is not { } template) return new InterfaceSlot?[6];
            members.Add(new(unit.Record[0x0f], template));
        }
        return OriginalCommandPanel.Compose(members);
    }

    /// <summary>The picture and the order slots of the unit's DAT template (the armies 1..3).</summary>
    public InterfaceTemplate? Template(SkirmishActor unit) =>
        unit.Source.TemplateFile is ['A', 'R', 'M', 'Y', '_', '_', '0', var digit, '.', ..] && _armies.TryGetValue(digit - '0', out var army) && unit.Source.TemplateIndex < army.Templates.Count
            ? army.Templates[unit.Source.TemplateIndex] : null;

    private void DrawBar(Rect2 rect, byte current, byte maximum, byte color)
    {
        DrawRect(rect, _uiColors[0]);
        if (rect.Size.Y > rect.Size.X)
        {
            // The health and experience gauges beside the portrait stand upright and fill from the bottom (user, 22.11); the length is the height.
            int rows = OriginalStatusBarRules.FilledColumns((int)rect.Size.Y, current, maximum);
            if (rows > 0) DrawRect(new Rect2(rect.Position.X + 1, rect.End.Y - 1 - rows, rect.Size.X - 2, rows), _uiColors[color]);
        }
        else
        {
            int filled = OriginalStatusBarRules.FilledColumns((int)rect.Size.X, current, maximum);
            if (filled > 0) DrawRect(new Rect2(rect.Position + Vector2.One, new Vector2(filled, rect.Size.Y - 2)), _uiColors[color]);
        }
        var border = _uiColors[0x44];
        DrawRect(new Rect2(rect.Position, new Vector2(rect.Size.X, 1)), border);
        DrawRect(new Rect2(rect.Position.X, rect.End.Y - 1, rect.Size.X, 1), border);
        DrawRect(new Rect2(rect.Position, new Vector2(1, rect.Size.Y)), border);
        DrawRect(new Rect2(rect.End.X - 1, rect.Position.Y, 1, rect.Size.Y), border);
    }

    /// <summary>Handles a click in screen coordinates of the 640×480 frame; returns true when the interface consumed it.</summary>
    public bool Click(Vector2 point, MouseButton button)
    {
        if (Game.Battle.Paused) return true;
        if (Game.ManuscriptOpen && MapRect.HasPoint(point)) return true;   // 486D: L3[0] = 31h, the map does not hear the mouse
        if (Game.MessageTakesClick(point)) return true;   // the windows read the mouse themselves on every pass
        if (Game.InventoryActive && MapRect.HasPoint(point) || InventoryRowAt(point)) return true;   // the window reads the mouse itself on every pass (12729 / 486D / E08B)
        if (Game.LabDialog != null && LabScreenRect.HasPoint(point)) return true;   // the screen reads the mouse itself on every pass (114E8 / E08B)
        if (GroupRowAt(point) != null) return true;   // the group panel reads the mouse itself on every pass (608E / E08B)
        if (button == MouseButton.Left && LabRowAt(point) is { } row) { Game.StartLabResearch(row); QueueRedraw(); return true; }
        if (button == MouseButton.Left && BuildItemAt(point) != null) { Game.ClickBuildPanel(point - new Vector2(Shift, 0)); QueueRedraw(); return true; }
        if (MapRect.HasPoint(point) || PanelHidden && !MenuOpen) return false;
        point = ToClassic(point);
        if (!MenuOpen && Minimap.HasPoint(point))
        {
            Game.ClickMinimap((point - Minimap.Position) / Minimap.Size * new Vector2(Game.Battle.Map.Width, Game.Battle.Map.Height) * 32, button == MouseButton.Right);
            QueueRedraw(); return true;
        }
        if (button != MouseButton.Left) return true;
        if (MenuOpen)
        {
            if (BackButton.HasPoint(point)) MenuOpen = false;
            else if (PauseButton.HasPoint(point)) Game.TogglePause();
            else if (ExitButton.HasPoint(point)) Game.ExitMission();
            else if (ScreenButton.HasPoint(point)) DisplaySettings.Open();
            else if (GameSlower.HasPoint(point)) Game.ChangeSpeed(-1);
            else if (GameFaster.HasPoint(point)) Game.ChangeSpeed(+1);
            else if (ScrollSlower.HasPoint(point)) Game.ChangeScrollSpeed(-1);
            else if (ScrollFaster.HasPoint(point)) Game.ChangeScrollSpeed(+1);
        }
        else if (MenuButton.HasPoint(point)) MenuOpen = true;
        else if (Game.Battle.Actors.FirstOrDefault(a => Game.Selection.Contains(a.Id)) is { } unit)
        {
            if (CommandAt(point) is { } command) Game.OrderSlot(unit, command);
            else if (QueueRect(0).HasPoint(point) && Game.PlacingTemplate == null && !Game.PlacingBridge && SingleUnit() is { } producer) Game.Battle.ClearWaitingQueue(producer);   // 6562
        }
        QueueRedraw();
        return true;
    }
}
