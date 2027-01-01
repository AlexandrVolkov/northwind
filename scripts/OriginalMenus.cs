using Godot;
namespace Northwind;

/// <summary>Screens before a mission, drawn in the original 640×480 coordinates and pillarboxed on wide screens
/// (docs/interface.md «Экраны до миссии»): scrolling history, main menu, save chest with hero name entry, campaign map, loading.</summary>
public partial class OriginalMenus : Node2D
{
    public enum Screen { History, Main, Slots, Campaign, Loading, Defeat, Victory, Credits }
    public static readonly Vector2 Size = new(640, 480);
    public const int Slots = 8;
    // Measured on DOSBox screenshots (docs/reference): sign hit areas, chest rows, the ball «Выход», campaign buttons.
    public static readonly Rect2 SignGame = new(288, 149, 105, 33), SignExit = new(238, 177, 105, 31), SignAuthors = new(260, 268, 117, 43);
    public static Rect2 SlotRow(int k) => new(152, 175 + 25 * k, 334, 24);
    public static readonly Rect2 Ball = new(196, 40, 97, 89);
    /// <summary>Port addition: «Экран» on the main menu (screen settings).</summary>
    public static readonly Rect2 ScreenButton = new(504, 444, 128, 28);
    public static readonly Rect2 CampaignStart = new(0, 0, 90, 25), CampaignExit = new(0, 30, 90, 25);
    /// <summary>Port addition (the test mode the user asked for, docs/test-mode.md): the switch of the test mode and the start map on the campaign screen.</summary>
    public static readonly Rect2 TestButton = new(504, 410, 128, 28), MapButton = new(504, 444, 128, 28);
    /// <summary>NOT the original: the survival of the remake (docs/remake.md, «Выживание волнами»), shown only when a game built on the port adds its rules.</summary>
    public static readonly Rect2 SurvivalButton = new(504, 376, 128, 28);
    private static bool SurvivalOffered => SkirmishMain.ExtraRules != null;
    /// <summary>Port addition: the right half of a row of the chest loads the save of the slot (its autosave or F5 save, the newer one).</summary>
    public static Rect2 LoadArea(int k) => new(320, 175 + 25 * k, 166, 24);
    /// <summary>The maps of the grid of the campaign (GAME.EPI) the test mode can start on.</summary>
    public static int[] TestMaps => [.. MapAssets.Available().Where(m => CampaignEpisode.Load().PlaceOf(m) != null)];
    /// <summary>The newest save of the slot (F5 or the autosave), or null.</summary>
    public static string? SlotSave(int slot)
    {
        var files = new[] { SkirmishMain.SlotFile("game", slot), SkirmishMain.SlotFile("auto", slot) }.Where(System.IO.File.Exists).ToArray();
        return files.Length == 0 ? null : files.OrderByDescending(System.IO.File.GetLastWriteTimeUtc).First();
    }
    private readonly Dictionary<int, string> _slotTitles = [];
    public const double LoadingSeconds = 0.8;

    public Screen Current { get; private set; } = Screen.History;
    public string Message { get; private set; } = "";
    public string TypedName { get; private set; } = "";
    public int EditingSlot { get; private set; } = -1;
    public double Ticks => _ticks;
    public IReadOnlyList<string> HeroNames => _data.HeroNames;
    public float Scale { get; private set; } = 1;
    public Vector2 Origin { get; private set; }
    /// <summary>Scene opened by «Старт»; tests replace it.</summary>
    public string MissionScene { get; set; } = "res://scenes/skirmish.tscn";

    private InterfaceData _data = null!;
    private readonly Dictionary<string, Texture2D> _textures = [];
    private OriginalFont _introFont = null!, _menuFont = null!, _gameFont = null!, _hudFont = null!;
    private double _ticks, _screenTicks;
    private Vector2 _mouse;
    /// <summary>The music of the screens (1CBF7/1CC32, docs/campaign-audio.md).</summary>
    public OriginalMenuMusic Music { get; } = new();
    private AudioStreamPlayer? _musicPlayer, _clickPlayer;

    public override void _Ready()
    {
        TextureFilter = TextureFilterEnum.Nearest;
        _data = InterfaceData.Load();
        // Fonts identified on screenshots (docs/interface.md): SCROLL.FNT (loaded by LE:1 18A50) for the history, MENU.FNT on the chest,
        // MENU2.FNT for the hero name on the campaign map; all with one pixel between glyphs.
        _introFont = OriginalFont.Load(_data, "SCROLL.FNT");
        _menuFont = OriginalFont.Load(_data, "MENU.FNT", "font_menu_menu2.png"); _gameFont = OriginalFont.Load(_data, "MENU2.FNT", "font_menu2_color1.png");
        _hudFont = OriginalFont.Load(_data, "FONT_01.FNT");
        if (DisplayServer.GetName() != "headless") Input.MouseMode = Input.MouseModeEnum.Hidden;
        // 18780: 19D06 shows the history only once ([A06E]); then 18785..18797 show 19C6E for [1EC6] = 2 before the main menu.
        if (GameSession.HistoryShown) Current = GameSession.Ending switch { 2 => Screen.Defeat, 3 when VictorySaved() => Screen.Victory, _ => Screen.Main };
        if (Current == Screen.Main) GameSession.Ending = 0;
        if (Current == Screen.Victory) { StartVictory(); StepVictoryFade(); }
        GameSession.HistoryShown = true;
        if (Current != Screen.Victory) PlayMusic(Current);   // 1CF40: the victory music starts after the fade-in
    }

    private void PlayMusic(Screen screen)
    {
        if (OriginalMenuMusic.Track(screen) is not { } track || !Music.Request(track)) return;
        _musicPlayer ??= AddSound();
        Replace(_musicPlayer, OriginalMenuMusic.Stream(track, loop: true));
    }

    /// <summary>1CC32: MENU.FX 1 once («Игра», «От авторов»).</summary>
    private void PlayClick()
    {
        _clickPlayer ??= AddSound();
        Replace(_clickPlayer, OriginalMenuMusic.Stream(OriginalMenuMusic.Click, loop: false));
    }

    private static void Replace(AudioStreamPlayer player, AudioStream? stream)
    {
        var old = player.Stream; player.Stop(); player.Stream = stream; if (old != stream) old?.Dispose();
        if (stream != null) player.Play();
    }

    private AudioStreamPlayer AddSound() { var p = new AudioStreamPlayer(); AddChild(p); return p; }

    public override void _ExitTree()
    {
        if (Input.MouseMode == Input.MouseModeEnum.Hidden) Input.MouseMode = Input.MouseModeEnum.Visible;
        foreach (var p in new[] { _musicPlayer, _clickPlayer })
            if (p != null) Replace(p, null);   // the managed wrappers keep the WAVs alive until disposed
    }

    private Texture2D Tex(string file) => _textures.TryGetValue(file, out var t) ? t : _textures[file] = GD.Load<Texture2D>(InterfaceData.Root + file);

    public void Show(Screen screen)
    {
        Current = screen; _screenTicks = 0; Message = ""; EditingSlot = -1; TypedName = ""; QueueRedraw();
        if (screen == Screen.Slots) ReadSlotTitles();
        PlayMusic(screen);
    }

    public override void _Process(double delta)
    {
        var size = GetViewportRect().Size;
        Scale = Math.Max(.25f, Math.Min(size.X / Size.X, size.Y / Size.Y)); Origin = ((size - Size * Scale) / 2).Floor();
        double step = Math.Max(0, delta) * _data.IntroText.TimerHz;
        _ticks += step; _screenTicks += step; StepOwl(); StepLeaving(step); StepCredits(); StepVictoryFade();
        _mouse = (GetViewport().GetMousePosition() - Origin) / Scale;
        if (Current == Screen.History && HistoryFinished()) Show(Screen.Main);
        if (Current == Screen.Loading && _screenTicks >= LoadingSeconds * _data.IntroText.TimerHz) StartMission();
        QueueRedraw();
    }

    /// <summary>LE:1 1B1B7: every 7 timer ticks every line moves up one pixel.</summary>
    public int HistoryOffset() => (int)(_screenTicks / _data.IntroText.StepTicks);
    /// <summary>1B1F3..1B242: the history ends once the last line is 30 px above the top.</summary>
    public bool HistoryFinished() => _data.IntroText.Lines[^1].Y - HistoryOffset() + 0x1e < 0;

    /// <summary>The raven of the main menu (widget LE:3 AE7C, MENU.SPR 122..172, callback 190ED): it sits on frame 0 while the phase [A0AA] is 0. «Игра» (19279) sets the phase 1, where the raven
    /// takes a frame every 3 ticks of the timer [19E4] (18ED4 with DL = 3); after the 51st frame 190ED sets the phase 2 and 192EA opens the chest of the saves.</summary>
    public bool OwlFlying { get; private set; }
    public int OwlFrame { get; private set; }
    private byte _owlLast;
    public const int OwlFirstSprite = 122, OwlFrames = 51;
    private void StartOwl() { OwlFlying = true; OwlFrame = 0; _owlLast = unchecked((byte)(OwlTimer - 3)); }   // the record's last timer is stale from the phase 0: the first frame comes at once
    private byte OwlTimer => unchecked((byte)(long)Math.Floor(_ticks));
    private void StepOwl()
    {
        if (!OwlFlying || Current != Screen.Main) { OwlFlying = false; return; }
        var tick = OriginalMenuWidgetRules.Tick(2, OwlFirstSprite, OwlFrames, (uint)(OwlFirstSprite + OwlFrame), _owlLast, OwlTimer, 1, true);
        OwlFrame = (int)tick.Frame - OwlFirstSprite; _owlLast = tick.LastTimer;
        if (tick.Phase == 2) { OwlFlying = false; OwlFrame = 0; Show(Screen.Slots); }
    }

    /// <summary>Advance the timer by original ticks (tests).</summary>
    public void AdvanceTicks(double ticks) { _ticks += ticks; _screenTicks += ticks; StepOwl(); StepLeaving(ticks); StepCredits(); StepVictoryFade(); if (Current == Screen.History && HistoryFinished()) Show(Screen.Main); }

    public override void _Draw()
    {
        DrawSetTransform(Origin, 0, Vector2.One * Scale);
        DrawRect(new Rect2(-4000, -4000, 8640, 8480), Colors.Black);
        switch (Current)
        {
            case Screen.History:
                DrawTexture(InterfaceData.Screen("intro_map"), Vector2.Zero);
                int offset = HistoryOffset();
                foreach (var line in _data.IntroText.Lines)
                {
                    int y = line.Y - offset;
                    if (y >= 0 && y < _data.IntroText.ClipBottom) _introFont.Draw(this, new Vector2(line.X, y), line.Text);
                }
                // Lines are drawn while y < 1D0h but no pixel below row 463 is shown (checked on the screenshot).
                int clip = _data.IntroText.ClipBottom;
                DrawTextureRectRegion(InterfaceData.Screen("intro_map"), new Rect2(0, clip, 640, 480 - clip), new Rect2(0, clip, 640, 480 - clip));
                break;
            case Screen.Defeat:
                DrawTexture(InterfaceData.Screen(DefeatScreen(GameSession.HeroRecord)), Vector2.Zero);
                break;
            case Screen.Victory:
                DrawVictory();
                break;
            case Screen.Credits:
                DrawCredits();
                break;
            case Screen.Main:
                DrawTexture(InterfaceData.Screen("main_menu"), Vector2.Zero);
                // The widgets in the order of their list LE:3 ADBC..AF38 (1C42C..475): the three signs, the bush, then the raven over them (its frame covers the sign «Игра»).
                if (!OwlFlying)
                {
                    if (SignGame.HasPoint(_mouse)) DrawGroup("menu_sign_game", 1);
                    else if (SignExit.HasPoint(_mouse)) DrawGroup("menu_sign_exit", 1);
                    else if (SignAuthors.HasPoint(_mouse)) DrawGroup("menu_sign_authors", 1);
                }
                DrawGroup("menu_bush", PingPong(_ticks / 3, Group("menu_bush").Frames));
                DrawGroup("menu_owl", OwlFrame);
                DrawTexture(Tex("button_blank.png"), ScreenButton.Position);
                _hudFont.Draw(this, new Vector2(ScreenButton.GetCenter().X - _hudFont.Width("Экран") / 2f, ScreenButton.Position.Y + 7), "Экран");
                if (Message != "") _hudFont.Draw(this, new Vector2(12, 458), Message);
                break;
            case Screen.Slots:
                DrawTexture(InterfaceData.Screen("save_slots"), Vector2.Zero);
                DrawGroup("menu_candles", (int)(_ticks / 3) % Group("menu_candles").Frames);
                DrawGroup("menu_ball", 1);
                if (EditingSlot >= 0) { _menuFont.Draw(this, new Vector2(156, 148), "Введите имя"); _menuFont.Draw(this, new Vector2(326, 148), "Один игрок"); }
                for (int k = 0; k < Slots; k++)
                {
                    bool hot = EditingSlot == k || (EditingSlot < 0 && SlotRow(k).HasPoint(_mouse));
                    if (hot) DrawRect(SlotRow(k), new Color(1, .8f, .3f, .12f));   // highlight colour not recovered, approximation
                    _menuFont.Draw(this, new Vector2(156, 173 + 25 * k), "Новая игра");
                    if (EditingSlot != k && _slotTitles.TryGetValue(k, out var title))
                    {
                        if (LoadArea(k).HasPoint(_mouse)) DrawRect(LoadArea(k), new Color(.4f, 1, .4f, .15f));
                        var (above, below) = SlotLines(title, _hudFont.Width);
                        _hudFont.Draw(this, new Vector2(326, 174 + 25 * k), above);
                        _hudFont.Draw(this, new Vector2(326, 187 + 25 * k), below);
                    }
                    if (EditingSlot == k) _menuFont.Draw(this, new Vector2(326, 173 + 25 * k), TypedName + (((int)(_ticks / 18) & 1) == 0 ? "_" : ""));
                }
                if (Message != "") _menuFont.Draw(this, new Vector2(100, 20), Message);
                break;
            case Screen.Campaign:
                DrawTexture(InterfaceData.Screen("campaign_map"), Vector2.Zero);
                DrawCampaignButton("campaign_start", CampaignStart); DrawCampaignButton("campaign_exit", CampaignExit);
                var flags = _data.CampaignSprites["campaign_flags"];
                DrawTextureRectRegion(Tex(flags.Atlas), new Rect2(106, 30, 16, 16), flags.Region(32 - flags.FirstSprite));
                _gameFont.Draw(this, new Vector2(109, 50), GameSession.HeroName);
                if (SurvivalOffered)
                {
                    DrawTexture(Tex("button_blank.png"), SurvivalButton.Position); string survival = GameSession.Survival ? "Выживание: да" : "Выживание: нет";
                    _hudFont.Draw(this, new Vector2(SurvivalButton.GetCenter().X - _hudFont.Width(survival) / 2f, SurvivalButton.Position.Y + 7), survival);
                    if (GameSession.Survival) { string[] lines = ["Выживание: волны орды идут на замок,", "каждая сильнее прошлой.", "Соседи спят, карту покинуть нельзя."]; for (int i = 0; i < lines.Length; i++) _hudFont.Draw(this, new Vector2(250, 336 + 12 * i), lines[i]); }
                }
                DrawTexture(Tex("button_blank.png"), TestButton.Position);
                string test = GameSession.TestMode ? "Тест: да" : "Тест: нет";
                _hudFont.Draw(this, new Vector2(TestButton.GetCenter().X - _hudFont.Width(test) / 2f, TestButton.Position.Y + 7), test);
                if (GameSession.TestMode)
                {
                    DrawTexture(Tex("button_blank.png"), MapButton.Position);
                    string map = $"Карта {GameSession.StartMap}";
                    _hudFont.Draw(this, new Vector2(MapButton.GetCenter().X - _hudFont.Width(map) / 2f, MapButton.Position.Y + 7), map);
                    string[] hint = ["Тест: ресурсы и люди без конца,", "герой бессмертен,", "автосохранение 5 мин (F8),", "все карты открыты (F2)."];
                    for (int i = 0; i < hint.Length; i++) _hudFont.Draw(this, new Vector2(250, 384 + 12 * i), hint[i]);
                }
                break;
            case Screen.Loading:
                DrawTexture(InterfaceData.Screen("loading"), Vector2.Zero);
                _hudFont.Draw(this, new Vector2(6, 464), "Загрузка эпизода_");   // FONT_01, matched on the screenshot (colour error 4)
                break;
        }
        var cursor = Group("menu_cursor");
        if (Current != Screen.History && !DisplaySettings.WindowOpen && DisplayServer.GetName() != "headless")
            if (Current == Screen.Credits) DrawCreditsCursor(); else DrawTextureRectRegion(Tex(cursor.Atlas), new Rect2(_mouse, 32, 32), cursor.Region(0));
    }

    /// <summary>The title of a save in two lines of the slot: the name (cut when it is too long), then the map and the time.</summary>
    internal static (string Above, string Below) SlotLines(string title, Func<string, int> width)
    {
        const int Room = 158; int at = title.LastIndexOf(" к.", StringComparison.Ordinal);
        string Cut(string text) { if (width(text) <= Room) return text; while (text.Length > 1 && width(text + "...") > Room) text = text[..^1]; return text + "..."; }
        return at < 0 ? ("Загрузить:", Cut(title)) : (Cut("Загрузить: " + title[..at]), Cut(title[(at + 1)..]));
    }
    /// <summary>The titles of the saves in the slots (the text of the slot record 0x99 is not read: the title kept in the record of the port).</summary>
    private void ReadSlotTitles()
    {
        _slotTitles.Clear();
        for (int k = 0; k < Slots; k++)
        {
            if (SlotSave(k) is not { } save) continue;
            try { _slotTitles[k] = SkirmishSave.Read(save).Title; }
            catch (Exception e) when (e is System.IO.IOException or System.IO.InvalidDataException or UnauthorizedAccessException or System.IO.EndOfStreamException) { }
        }
    }
    private InterfaceSpriteGroup Group(string name) => _data.MenuSprites[name];
    private static int PingPong(double t, int frames) { int period = 2 * (frames - 1); int p = (int)t % period; return p < frames ? p : period - p; }

    private void DrawGroup(string name, int frame)
    {
        var g = Group(name);
        DrawTextureRectRegion(Tex(g.Atlas), new Rect2(g.Position![0], g.Position[1], g.Cell[0], g.Cell[1]), g.Region(frame));
    }

    private void DrawCampaignButton(string name, Rect2 at)
    {
        var g = _data.CampaignSprites[name];
        DrawTextureRectRegion(Tex(g.Atlas), at, g.Region(at.HasPoint(_mouse) ? 1 : 0));
    }

    /// <summary>19C9F..19CAE: the background of the defeat is SCREENS 10 + [90CB] (the stones, palette [A073] = menu1.pal).</summary>
    public static string DefeatScreen(int heroRecord) => "stone_" + (char)('a' + Math.Clamp(heroRecord, 0, 2));

    /// <summary>19CD5..19CD3: any key ([1C35]) or click ([193A]) ends the screen; 14201 stops the music, [1EC6] = 0, then 1879C requests MENU.FX 5.</summary>
    private void LeaveDefeat() { GameSession.Ending = 0; Show(Screen.Main); }

    /// <summary>The save file of the mission (SkirmishMain.SavePath); tests replace it.</summary>
    public static string VictorySavePath { get => _victorySavePath ?? SkirmishMain.CampaignPath; set => _victorySavePath = value; }
    private static string? _victorySavePath;
    private static bool VictorySaved()
    {
        if (!System.IO.File.Exists(ProjectSettings.GlobalizePath(VictorySavePath))) return false;
        var dos = new FileSaveDos(VictorySavePath); bool found = CampaignState.HasSlot(dos); dos.Close(); return found;
    }

    private readonly List<(int X, int Y, string Text)> _victoryLines = [];
    private OriginalFont? _victoryFont;
    public IReadOnlyList<(int X, int Y, string Text)> VictoryLines => _victoryLines;

    /// <summary>1CE9A: SCREENS 13 with [A083] = victory.pal, MENU.FX 4, the font [A093] = scrollv.fnt; 1CFEF(0) puts the 22 lines of DS:DDDC at their start (data/original_victory_scroll.json),
    /// whose texts E25E.. 1CCCD has filled from the totals of the summary record.</summary>
    private void StartVictory()
    {
        _victoryFont ??= OriginalFont.Load(_data, "SCROLLV.FNT");
        using var file = Godot.FileAccess.Open("res://data/original_victory_scroll.json", Godot.FileAccess.ModeFlags.Read);
        using var json = System.Text.Json.JsonDocument.Parse(file.GetAsText());
        var texts = OriginalVictoryText.Texts(GameSession.VictoryTotals ?? new byte[0x22]);
        _victoryLines.Clear();
        foreach (var r in json.RootElement.GetProperty("records").EnumerateArray())
        {
            int at = r.GetProperty("text_le3").GetInt32(), filled = Array.FindIndex(OriginalVictoryText.Lines, l => l.Buffer == at);
            _victoryLines.Add((r.GetProperty("initial_x").GetInt32(), r.GetProperty("initial_y").GetInt32(), filled >= 0 ? texts[filled] : r.GetProperty("text").GetString()!));
        }
    }

    /// <summary>1D094: every 5 ticks of [19E4] every line moves up one pixel. 1CFA1: the loop goes on while the line 8 ([DF00]) is below 100 (unsigned); the frame drawn before the
    /// step that reaches 100 stays on the screen (the wait 1CFB6 does not draw).</summary>
    public int VictoryOffset() => _victoryLines.Count <= 8 ? 0 : Math.Min((int)(ScrollTicks / 5), _victoryLines[8].Y - 100 - 1);
    public bool VictoryScrolling => _victoryLines.Count > 8 && (int)(ScrollTicks / 5) < _victoryLines[8].Y - 100;
    /// <summary>The timer ticks since the scroll began (after the fade-in).</summary>
    private double ScrollTicks => Math.Max(0, _screenTicks - FadeInTicks);

    /// <summary>The refresh that 19518 waits for (port 3DAh bit 3, once per step); 60 Hz assumed, as for 3C61.</summary>
    public const double RetraceHz = 60;
    /// <summary>The length of the fade-in in timer ticks: 64 retraces.</summary>
    public double FadeInTicks => 64 / RetraceHz * _data.IntroText.TimerHz;
    /// <summary>The value subtracted from every six-bit component by 19518 now: 63 first, one less at every retrace, 0 at the end (−1 once it is done).</summary>
    public int VictoryFadeLevel => Current != Screen.Victory ? -1 : _screenTicks >= FadeInTicks ? -1 : 63 - Math.Min(63, (int)(_screenTicks / _data.IntroText.TimerHz * RetraceHz));
    private CanvasLayer? _fadeLayer; private ColorRect? _fadeRect;

    /// <summary>19518 (1CF30): the palette is set to black, the screen is shown (3DF2), then 64 steps at the vertical retrace set every component to max(0, palette − [B8BA]) with
    /// [B8BA] = 3Fh, 3Eh, … 0; 3C39 sets the palette itself; only then 1CF40 starts MENU.FX 4 and the scroll begins. The port subtracts [B8BA]/63 over the screen (subtractive blending).</summary>
    private void StepVictoryFade()
    {
        int level = Current == Screen.Victory ? VictoryFadeLevel : LeavingLevel;
        if (Current != Screen.Victory && _leaving == null) { if (_fadeLayer != null) { _fadeLayer.QueueFree(); _fadeLayer = null; _fadeRect = null; } return; }
        if (level < 0)
        {
            if (_fadeLayer != null) { _fadeLayer.QueueFree(); _fadeLayer = null; _fadeRect = null; }
            PlayMusic(Screen.Victory);   // 1CBF7 does nothing on a repeated number
            return;
        }
        if (_fadeLayer == null)
        {
            _fadeLayer = new CanvasLayer { Layer = 100 }; AddChild(_fadeLayer);
            _fadeRect = new ColorRect { MouseFilter = Control.MouseFilterEnum.Ignore, Material = new CanvasItemMaterial { BlendMode = CanvasItemMaterial.BlendModeEnum.Sub } };
            _fadeRect.SetAnchorsPreset(Control.LayoutPreset.FullRect); _fadeLayer.AddChild(_fadeRect);
        }
        float v = level / 63f; _fadeRect!.Color = new Color(v, v, v, 1);
    }

    /// <summary>1D029: a line is drawn while 0 ≤ y &lt; 1D0h (1B258, 6C66); 1CF62/1CF75 (186F7) put the background back over the strips 0..15 and 464..479.</summary>
    private void DrawVictory()
    {
        var back = InterfaceData.Screen("victory");
        DrawTexture(back, Vector2.Zero);
        int offset = VictoryOffset();
        foreach (var (x, y0, text) in _victoryLines)
        {
            int y = y0 - offset;
            if (y >= 0 && y < 0x1d0 && text != "") _victoryFont!.Draw(this, new Vector2(x, y), text);
        }
        DrawTextureRectRegion(back, new Rect2(0, 0, 640, 16), new Rect2(0, 0, 640, 16));
        DrawTextureRectRegion(back, new Rect2(0, 0x1d0, 640, 16), new Rect2(0, 0x1d0, 640, 16));
    }

    /// <summary>1CFAA/1CFB6: a key ([1C35]) ends the screen; 14201 stops the music, [1EC6] = 0 (19C7D), then 1879C requests MENU.FX 5.</summary>
    private void LeaveVictory() { GameSession.Ending = 0; GameSession.VictoryTotals = null; Show(Screen.Main); }

    public override void _UnhandledInput(InputEvent e)
    {
        if (_leaving != null) return;
        if (Current == Screen.Credits) { CreditsInput(e); return; }
        if (Current == Screen.Victory) { if (e is InputEventKey { Pressed: true }) LeaveVictory(); return; }
        if (Current == Screen.Defeat && e is InputEventMouseButton { Pressed: true } or InputEventKey { Pressed: true }) { LeaveDefeat(); return; }
        if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } b) Click((b.Position - Origin) / Scale);
        else if (e is InputEventKey { Pressed: true } key) Key(key.Keycode, (char)key.Unicode);
    }

    /// <summary>Click in 640×480 coordinates.</summary>
    public void Click(Vector2 p)
    {
        if (_leaving != null) return;
        switch (Current)
        {
            case Screen.History: Show(Screen.Main); break;
            case Screen.Defeat: LeaveDefeat(); break;
            case Screen.Main:
                if (OwlFlying) break;   // phase 1: the signs (flags 9) take no input until the raven has landed on the chest
                if (SignGame.HasPoint(p)) { PlayClick(); StartOwl(); }   // 19279: [A0AA] = 1, MENU.FX 1 (1CC32)
                else if (SignExit.HasPoint(p)) GetTree().Quit();
                else if (SignAuthors.HasPoint(p)) { PlayClick(); Message = ""; FadeTo(Screen.Credits); }   // 193EB: the click, then 1C4B5
                else if (ScreenButton.HasPoint(p)) DisplaySettings.Open();
                break;
            case Screen.Slots:
                if (Ball.HasPoint(p)) { Show(Screen.Main); break; }
                for (int k = 0; k < Slots; k++)
                {
                    if (EditingSlot < 0 && _slotTitles.ContainsKey(k) && LoadArea(k).HasPoint(p) && SlotSave(k) is { } save)
                    { PlayClick(); GameSession.Slot = k; GameSession.LoadPath = save; GameSession.NewGame = false; Show(Screen.Loading); break; }
                    if (SlotRow(k).HasPoint(p)) { EditingSlot = k; TypedName = ""; Message = ""; }
                }
                break;
            case Screen.Campaign:
                if (SurvivalOffered && SurvivalButton.HasPoint(p)) { PlayClick(); GameSession.Survival = !GameSession.Survival; }
                else if (TestButton.HasPoint(p)) { PlayClick(); GameSession.TestMode = !GameSession.TestMode; }
                else if (GameSession.TestMode && MapButton.HasPoint(p))
                {
                    PlayClick(); var maps = TestMaps; int at = Array.IndexOf(maps, GameSession.StartMap);
                    GameSession.StartMap = maps.Length == 0 ? 1 : maps[(at + 1) % maps.Length];
                }
                else if (CampaignStart.HasPoint(p)) { GameSession.NewGame = true; GameSession.LoadPath = null; if (!GameSession.TestMode) GameSession.StartMap = StartMapOf(GameSession.HeroRecord); Show(Screen.Loading); }
                else if (CampaignExit.HasPoint(p)) Show(Screen.Slots);
                break;
        }
        QueueRedraw();
    }

    public void Key(Key key, char ch)
    {
        if (Current == Screen.History) { if (key is Godot.Key.Escape or Godot.Key.Space or Godot.Key.Enter) Show(Screen.Main); return; }
        if (Current == Screen.Defeat) { LeaveDefeat(); return; }
        if (Current == Screen.Victory) { LeaveVictory(); return; }
        if (key == Godot.Key.Escape)
        {
            if (Current == Screen.Slots && EditingSlot >= 0) { EditingSlot = -1; TypedName = ""; }
            else if (Current is Screen.Slots) Show(Screen.Main);
            else if (Current is Screen.Campaign) Show(Screen.Slots);
            return;
        }
        if (Current != Screen.Slots || EditingSlot < 0) return;
        if (key == Godot.Key.Backspace) { if (TypedName.Length > 0) TypedName = TypedName[..^1]; }
        else if (key is Godot.Key.Enter or Godot.Key.KpEnter) SubmitName();
        else if (ch >= ' ' && AcceptsLetter(TypedName, _menuFont.Width(TypedName))) TypedName += ch;
        QueueRedraw();
    }

    /// <summary>1BDE1 (OriginalScreenPlayers.Edit, verified in Unicorn by Codex, C33): a letter is taken while the width of the name typed so far (156C5) is at most 138 pixels
    /// and it has fewer than 18 letters.</summary>
    public static bool AcceptsLetter(string typed, int width) => width <= 138 && typed.Length < 18;

    /// <summary>Accepting the name (1BDE1 → 1BAA7 → 19799, C33): the original looks the typed name up in the pages of 195C4. Their pattern at DS:9FA9 is «game.epi», so the one page is the first
    /// 8 bytes of the file name and 160h bytes of GAME.EPI from offset 6 (8 records of 16h bytes, the name ends with FFh). Every letter must be equal to the one of the record or its other case
    /// (table DS:ACBC = OriginalSoundEnvironment.OtherCase); nothing is trimmed. An empty field is not checked (1BAA7 returns at once). Unknown: the message at DS:DC3A.</summary>
    public void SubmitName()
    {
        if (TypedName.Length == 0) return;
        int record = HeroRecord(TypedName, CampaignEpisode.Load().Raw);
        if (record < 0) { Message = "Такого персонажа в игре нет, смотри от авторов"; return; }
        GameSession.HeroName = RecordName(CampaignEpisode.Load().Raw, record); GameSession.HeroRecord = record; GameSession.StartMap = StartMapOf(record); GameSession.Slot = EditingSlot; Show(Screen.Campaign);
    }

    /// <summary>The map the hero starts the campaign on (his place in GAME.EPI).</summary>
    private static int StartMapOf(int hero) { var episode = CampaignEpisode.Load(); var (x, y) = episode.HeroPlace(hero); return episode.MapAt(x, y); }

    private const int PageAt = 0xb000, NameAt = 0xc000;
    private static System.Text.Encoding Cp866 { get { System.Text.Encoding.RegisterProvider(System.Text.CodePagesEncodingProvider.Instance); return System.Text.Encoding.GetEncoding(866); } }

    /// <summary>The number of the GAME.EPI record whose name is <paramref name="typed"/> (195C4 page and 19799 search), or −1.</summary>
    public static int HeroRecord(string typed, byte[] episode)
    {
        var m = new byte[0x10000];
        for (int c = 0; c < 256; c++) m[0xacbc + c] = OriginalSoundEnvironment.OtherCase((byte)c);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(m.AsSpan(0x9fa1), PageAt);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(m.AsSpan(0x9fa5), 1);
        "GAME.EPI"u8.CopyTo(m.AsSpan(PageAt));
        episode.AsSpan(6, Math.Min(0x160, episode.Length - 6)).CopyTo(m.AsSpan(PageAt + 8));
        var name = Cp866.GetBytes(typed); name.CopyTo(m, NameAt); m[NameAt + name.Length] = 0xff;
        uint eax = 0, esi = NameAt;
        return OriginalNameLookup.Find(m, ref eax, ref esi) ? -1 : (int)eax;
    }

    /// <summary>The name of the GAME.EPI record (20 bytes from 6 + 16h·n, up to FFh).</summary>
    public static string RecordName(byte[] episode, int record)
    {
        var raw = episode.AsSpan(6 + 0x16 * record, 20); int end = raw.IndexOf((byte)0xff);
        return Cp866.GetString(end < 0 ? raw : raw[..end]);
    }

    private void StartMission()
    {
        Current = Screen.Campaign;   // do not restart while the scene changes
        if (MissionScene != "") GetTree().ChangeSceneToFile(MissionScene);
    }
}
