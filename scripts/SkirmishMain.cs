using Godot;
using System.Buffers.Binary;
namespace Northwind;

public sealed class TerrainColorsData { public int[][] Colors { get; set; } = []; }
public sealed class BattleFramesData { public int[] TeamTables { get; set; } = []; public BattleFrame[] Frames { get; set; } = []; }
public sealed class BattleFrame
{
    public string TemplateFile { get; set; } = "";
    public int TemplateIndex { get; set; }
    public int Frame { get; set; }
    public int X { get; set; }
    public int Y { get; set; }
    public int Width { get; set; }
    public int Height { get; set; }
    /// <summary>Slot in the owner-colour sheets (battle_frames_team_NN.png, 64×64 cells); −1 when the frame has no owner colour.</summary>
    public int TeamSlot { get; set; } = -1;
    /// <summary>0 = battle_frames.png, 1 = battle_frames_horde.png (the horde's ARMY__01 frames).</summary>
    public int Page { get; set; }
}

public partial class SkirmishMain : Node2D
{
    /// <summary>Name shown for the hero; the original only accepts the heroes Олег, Игорь and Эйрик.</summary>
    public string HeroName { get; set; } = GameSession.HeroName;
    public OriginalHud Hud { get; } = new();
    private readonly CanvasLayer _hudLayer = new() { Layer = 2 };
    /// <summary>«Панорама» [908F] (1..16).</summary>
    public byte Pan { get; private set; } = OriginalScrollRules.DefaultPan;
    public (ushort First, ushort Last) CursorFamily { get; private set; } = OriginalScrollRules.Arrow;
    public int CursorHotSpot { get; private set; }
    /// <summary>For a game with signs of its own (docs/remake.md): the cursor in place of the plain arrow, and a note of every order given on the map (the place and the mode of the original: 1 a walk, 2 a strike, 4 timber). Null in the port.</summary>
    public Func<(ushort First, ushort Last)?>? CursorHint { get; set; }
    public Action<Vector2, int>? OrderNoted { get; set; }
    /// <summary>WASD scrolling speed in original pixels per second (port convenience).</summary>
    public const float WasdSpeed = 560;
    /// <summary>Wheel zoom limits relative to one original pixel per interface pixel (port convenience).</summary>
    public const float MinZoom = .5f, MaxZoom = 2.5f;
    private double _scrollTicks; private byte _scrollLast;
    public Skirmish Battle { get; private set; } = null!;
    public HashSet<uint> Selection { get; } = [];
    public Camera2D Camera { get; } = new();
    public float Speed { get; private set; } = 1;
    /// <summary>The clock stands, everything else works: orders are taken. Never set by the port, whose pause (<see cref="Skirmish.Paused"/>) takes none.</summary>
    public bool TimeStopped { get; set; }
    private Texture2D _terrain = null!, _sprites = null!, _spritesHorde = null!;
    private readonly Dictionary<(string, int, int), BattleFrame> _frames = [];
    private readonly Dictionary<int, Texture2D> _teamSheets = [];
    private Label _status = null!, _selection = null!, _events = null!;
    private Label _economy = null!, _recruitment = null!;
    private Button _cancelRecruitment = null!;
    private Button _hire = null!, _buildMill = null!, _hireMilitia = null!, _buildFarm = null!, _buildBarracks = null!, _buildMine = null!;
    public bool PlacingBarracks { get; private set; }
    public bool PlacingMine { get; private set; }
    public bool PlacingFactory { get; private set; }
    /// <summary>ARMY__02 index of the building placed from the castle's or the factory's list (15 factory, 13 tower).</summary>
    private int _placingIndex { get; set { field = value; _moving = 0; } } = 15;
    private uint _moving;
    /// <summary>The building in the hand is not a new one but this one, which moves (<see cref="Skirmish.MoveBuilding"/>); never in the port.</summary>
    public SkirmishActor? MovingBuilding => PlacingFactory && _moving != 0 ? Battle.Find(_moving) : null;
    public void BeginMove(SkirmishActor house)
    {
        if (Battle.Paused || Battle.Outcome != "" || !Battle.CanMove(house)) return;
        EndPlacement(); PlacingTower = house.TowerKind; _placingIndex = house.Smithy ? SmithyIndex : house.Index02; _moving = house.Id; PlacingFactory = true; RefreshUi();
    }
    /// <summary>The bridge takes two clicks: the first end, then the second (docs/bridges.md).</summary>
    public bool PlacingBridge { get; private set; }
    private Vector2I? _bridgeStart;
    public bool PlacingMill { get; private set; }
    public bool PlacingFarm { get; private set; }
    /// <summary>LE:1 51AC: the mode 5 of the leader («Построить», slot 4) previews the castle of its script at the pointer until 520B takes a valid place.</summary>
    public bool PlacingLeader { get; private set; }
    private uint _placingLeader;
    public bool PlacingBuilding => PlacingMill || PlacingFarm || PlacingBarracks || PlacingMine || PlacingFactory || PlacingLeader;
    private Button _pause = null!, _speed = null!;
    private TextureRect _minimap = null!;
    private int[][] _terrainColors = [];
    private Control _markers = null!;
    private CanvasLayer _ui = null!;
    private bool _ready, _drag, _pan;
    public bool ReadyToPlay => _ready;
    private Vector2 _dragStart, _dragEnd;
    private Vector2? _orderMark;
    private double _markUntil;
    private int _hover;
    public override void _Ready()
    {
        TextureFilter = TextureFilterEnum.Nearest;
        AddChild(Camera); Camera.Enabled = true;
        BuildUi(); _ui.Visible = false;   // the former debug panel: F1
        _testLayer.AddChild(_testLabel); AddChild(_testLayer);
        _testLabel.Position = new Vector2(8, 4); _testLabel.AddThemeColorOverride("font_color", new Color(1, .9f, .5f)); _testLabel.AddThemeColorOverride("font_outline_color", Colors.Black);
        _testLabel.AddThemeConstantOverride("outline_size", 4); _testLabel.AddThemeFontSizeOverride("font_size", 14);
        BuildFog();
        AddChild(_hudLayer); Hud.Game = this; _hudLayer.AddChild(Hud); Layout(); Camera.Zoom = Vector2.One * HudScale;
        try
        {
            if (GameSession.NewGame) StartCampaign(GameSession.HeroRecord);
            LoadMapTextures();
            _sprites = GD.Load<Texture2D>("res://assets/imported/battle_frames.png");
            _spritesHorde = GD.Load<Texture2D>("res://assets/imported/battle_frames_horde.png");
            if (_terrain == null || _sprites == null || _spritesHorde == null) throw new InvalidDataException("Bundled textures are missing");
            var framesData = GameData.Read<BattleFramesData>("res://assets/imported/battle_frames.json");
            foreach (var frame in framesData.Frames) _frames[(frame.TemplateFile, frame.TemplateIndex, frame.Frame)] = frame;
            if (ExtraFrames != null) foreach (var frame in ExtraFrames(framesData.Frames)) _frames.TryAdd((frame.TemplateFile, frame.TemplateIndex, frame.Frame), frame);
            foreach (int table in framesData.TeamTables) _teamSheets[table] = GD.Load<Texture2D>($"res://assets/imported/battle_frames_team_{table:00}.png");
            Restart(); _ready = true;
            if (GameSession.NewGame && GameSession.Survival && GameSession.LoadPath == null) Battle.TakeSurvival();   // NOT the original: the order of the journal keeps the survival in the saves
            if (GameSession.LoadPath is { } load) LoadGame(load);
            else if (GameSession.NewGame && GameSession.TestMode && !Battle.Survival) { if (GameSession.StartMap == MapAssets.Current || !TravelTo(GameSession.StartMap)) AutoSave(); }
            else if (GameSession.NewGame) Checkpoint();
            GameSession.NewGame = false; GameSession.LoadPath = null;
        }
        catch (Exception error) { GD.PushError(error.ToString()); _status.Text = "Не удалось загрузить схватку.\nСкачайте проект целиком."; }
    }
    /// <summary>[1972]: the participant of the player, the number of the hero's record of GAME.EPI (18863). A new game takes it from the chosen hero, a save from its own rules (the saves made
    /// before 21.12 play the slot 0 for every hero), and it stays the same on every map of the campaign.</summary>
    public int PlayerSlot { get; private set; }
    /// <summary>A new campaign: the hero's own participant, place of the grid and map (docs/campaign-start.md: Олег 0 on the map 1, Игорь 1 on the map 7, Эйрик 2 on the map 9); the files of the slot are cleared.</summary>
    private void StartCampaign(int hero)
    {
        var episode = CampaignEpisode.Load(); var (x, y) = episode.HeroPlace(hero);
        ForgetLeft(); PlayerSlot = hero; Campaign.PlaceX = (byte)x; Campaign.PlaceY = (byte)y; MapAssets.Current = episode.MapAt(x, y);
        foreach (var file in Enumerable.Range(0, CheckpointCount).Select(CheckpointPath).Append(CampaignPath).Append(BackupPath)) if (System.IO.File.Exists(file)) System.IO.File.Delete(file);
    }
    /// <summary>The textures that belong to the map (docs/campaign-plan.md): the terrain tiles, their colours and the minimap.</summary>
    private void LoadMapTextures()
    {
        _terrain = GD.Load<Texture2D>(MapAssets.Path("terrain.png"));
        _terrainColors = GameData.Read<TerrainColorsData>(MapAssets.Path("terrain_colors.json")).Colors;
    }
    /// <summary>The file of the record of the transfer between the maps (the container of the saves of the original); the checks put their own.</summary>
    /// <summary>The state of the campaign layer (regions, state byte, place): the mission is written into its region when the leader leaves.</summary>
    public CampaignState Campaign { get; private set; } = new();
    public string CampaignSavePath { get; set; } = CampaignPath;
    /// <summary>The leader of the player reaches the edge of the map: he goes to the next map of the campaign through the record (place, 0x22) of the save file (<see cref="Skirmish.SendToMap"/>, <see cref="Skirmish.ReceiveFromMap"/>,
    /// docs/campaign-transition.md). The direction and the arrival position are the original's (<see cref="OriginalCampaignExit"/>); adapters: no terrain-class check (D12C), a neighbour whose map is not imported does not count.</summary>
    /// <summary>[1CC7]/[1CC8]: the place of the running mission. A map can fill several cells of the grid (map 10 is the whole column x = 3), so the place the leader came to is kept
    /// (<see cref="CampaignState.PlaceX"/>, set on the arrival); the first cell of the map only when the kept place is not on this map (a new game, a skirmish).</summary>
    public (int X, int Y)? CurrentPlace()
    {
        var episode = CampaignEpisode.Load();
        return episode.MapAt(Campaign.PlaceX, Campaign.PlaceY) == MapAssets.Current ? (Campaign.PlaceX, Campaign.PlaceY) : episode.PlaceOf(MapAssets.Current);
    }
    public bool CheckBorderCrossing()
    {
        if (Battle.Survival) return false;   // NOT the original: the survival is played on one map
        if (Battle.TakeLeaderSent() is var (tx, ty) && CurrentPlace() is { } left) return Travel(CampaignEpisode.Load().MapAt(tx, ty), tx, ty, 0, 0, (left.X, left.Y), true);
        if (!Battle.HasPlayer || !Battle.Hero.Alive || Battle.Outcome != "") return false;
        var episode = CampaignEpisode.Load(); var here = CurrentPlace(); if (here == null) return false;
        var at = Battle.Hero.Position; float width = Battle.Map.Width * 32, height = Battle.Map.Height * 32;
        int direction = OriginalCampaignExit.Direction((int)(at.X / 32), (int)(at.Y / 32), Battle.Map.Width, Battle.Map.Height); if (direction < 0) return false;   // 9302..932C
        if ((Battle.TerrainByte(new Vector2I((int)(at.X / 32), (int)(at.Y / 32))) & 7) == 1) return false;   // D12C: the terrain class 1 under the leader forbids the exit (932C..9335)
        var arrival = OriginalCampaignExit.Arrival(direction, here.Value.X, here.Value.Y, (uint)at.X, (uint)at.Y);        // 10799..107D7
        int nx = arrival.PlaceX, ny = arrival.PlaceY, next = episode.MapAt(nx, ny);
        if (next == 0 || !MapAssets.Exists(next)) return false;   // outside the grid the send fails (AL = FF); a map that is not imported yet is an adapter
        return Travel(next, nx, ny, arrival.X, arrival.Y, (here.Value.X, here.Value.Y));
    }
    /// <summary>The leader leaves this map for the place (nx, ny) of the map <paramref name="next"/> at (px, py) (103EC with the record 0x22, then the next mission receives him, 10802).</summary>
    private bool Travel(int next, int nx, int ny, uint px, uint py, (int X, int Y) here, bool gone = false)
    {
        var dos = new FileSaveDos(CampaignSavePath);
        bool sent = gone || Battle.Depart((byte)nx, (byte)ny, px, py, dos); dos.Close();
        if (!sent) { Battle.Log("Переход на следующую карту не удался."); return false; }
        Campaign.Snapshot(Battle.CampaignParticipants(), Battle.CampaignArmyStates(), (byte)here.X, (byte)here.Y, Battle.CampaignObjects); Campaign.State = 1;   // [1EC6] = 1, then FAB4 of the loop (3282) calls 10CA0: the stores are already halved
        int map = MapAssets.Current; var items = Battle.ItemState(); var forged = Battle.SmithyState(); var taught = Battle.SkillState(); int tribute = Battle.TributeWait; byte gift = Battle.GiftChosen;   // the item table is one for all maps
        var clock = Battle.Clock; bool simulated = _left.TryGetValue((nx, ny), out var parked) && (parked.World == null || clock.Time > parked.World.Clock.Time);   // 3361: time has passed there
        void Arrive()
        {
            StopAmbient();   // 14201 (327D)
            string? extra = KeepMapExtra?.Invoke();
            bool newClock = Battle.ArrivalClock != null || Battle.ArrivalFile == null;   // false: a save of the version 5, the map he leaves began its time anew
            _left[here] = new LeftWorld(Battle, new(here.X, here.Y, Campaign.Counter, SkirmishSave.Pack(SkirmishSave.Capture(Battle, "", map, image: true) with { Extra = extra })), extra); Battle = null!;   // the record (place, 0x11) of FAB4
            MapAssets.Current = next; Campaign.PlaceX = (byte)nx; Campaign.PlaceY = (byte)ny; LoadMapTextures();
            if (_left.Remove((nx, ny), out var known)) { ComeBack(known, nx, ny, items, forged, taught, tribute, gift, newClock ? clock.Time : null); return; }   // 3353: the record 0x11 of the place is found
            Restart();
            var saving = new FileSaveDos(CampaignSavePath); Campaign.Write(saving); saving.Close();
            Battle.ArrivalFile = System.IO.File.ReadAllBytes(ProjectSettings.GlobalizePath(CampaignSavePath)); Battle.ArrivalPlace = ((byte)nx, (byte)ny);   // a save of this map repeats the arrival
            var receiving = new FileSaveDos(CampaignSavePath); var arrived = Battle.FirstArrival((byte)nx, (byte)ny, receiving, clock); receiving.Close(); StartClock(2); Battle.TakeItemState(items); Battle.TakeSmithyState(forged); Battle.TakeSkillState(taught); Battle.TakeTributeWait(tribute); Battle.TakeGift(gift);
            Selection.Clear(); foreach (var actor in arrived.Where(a => a.Hero)) Selection.Add(actor.Id);
            if (arrived.Count > 0) Focus(arrived[0].Position); Battle.Log($"Карта {next}: предводитель пришёл по записи переноса.");
            if (Battle.Rules.TestMode) AutoSave(); else Checkpoint();
        }
        // The loop of [1EC6] = 1 (3180..): 3C61 darkens the screen before the next mission is loaded (3321). Only as the game's scene: a nested skirmish (the tests) loads at once.
        CrossingMessages = simulated ? [0x4b, 0x4d] : [0x4b];
        // 15501(4Bh): « Переход на новую карту...», and 336A, when the map has to catch up (10E19): 4Dh, « Имитация изменений на карте...».
        if (GetTree().CurrentScene == this) FadeOut(Arrive, CrossingMessages); else Arrive();
        return true;
    }
    /// <summary>The messages of the last way to another map.</summary>
    public byte[] CrossingMessages { get; private set; } = [];
    /// <summary>The maps the leader has left, by their places: the world itself and its save (null world: known only from a loaded save, replayed on the return).</summary>
    private readonly Dictionary<(int X, int Y), LeftWorld> _left = [];
    private sealed record LeftWorld(Skirmish? World, SkirmishSave.LeftMap Save, string? Extra = null);
    /// <summary>The places whose worlds are kept.</summary>
    public IReadOnlyCollection<(int X, int Y)> LeftPlaces => _left.Keys;
    /// <summary>The world of a place the leader has left; null: it is known only from a loaded save.</summary>
    public Skirmish? LeftWorldAt((int X, int Y) place) => _left.TryGetValue(place, out var left) ? left.World : null;
    private void ForgetLeft() { foreach (var left in _left.Values) left.World?.Dispose(); _left.Clear(); }
    /// <summary>The leader returns to a map he has left (3353..338E, 10802): its world goes on from where it was, after the time that passed elsewhere (<see cref="Skirmish.Return"/>).</summary>
    private void ComeBack(LeftWorld left, int nx, int ny, byte[] items, byte[] forged, byte[] taught, int tribute, byte gift, uint? now)
    {
        var kept = left.World == null ? SkirmishSave.Unpack(left.Save.Saved) : null; Battle = left.World ?? RestoreSkirmish(kept!); _leaderRecorded = false; WorldReopened?.Invoke(Battle);
        Battle.TakeFreeRegions(Campaign.Regions); Battle.CampaignFile = CampaignSavePath; Battle.CampaignPlace = ((byte)nx, (byte)ny);
        var saving = new FileSaveDos(CampaignSavePath); Campaign.Write(saving); saving.Close();
        var known = Battle.SmithyState(); Battle.TakeItemState(items); Battle.TakeSmithyState(forged); Battle.TakeSkillState(taught); Battle.DropOutrun(known); Battle.TakeTributeWait(tribute); Battle.TakeGift(gift);
        // 335B..3361: [1CA9] kept over the loading less the one of the map; nothing when it is not above it. A save of the version 5 has no common clock: there the campaign counts the updates, two world steps each.
        uint saved = Battle.Clock.Time, away = now is { } time ? time > saved ? time - saved : 0 : 2 * unchecked(Campaign.Counter - left.Save.Counter);
        int region = (ny * CampaignState.Columns + nx) * OriginalCampaignRegions.Region;
        var arrived = Battle.Return((byte)nx, (byte)ny, away, Campaign.Regions.AsSpan(region, OriginalCampaignRegions.Region).ToArray(), ProjectSettings.GlobalizePath(CampaignSavePath));
        Battle.TakeTributeWait(tribute);   // the collections of the time away have been counted on the other map
        BeginBattle(); MapExtraLoaded?.Invoke(left.Extra ?? kept?.Extra);
        Selection.Clear(); foreach (var actor in arrived.Where(a => a.Hero)) Selection.Add(actor.Id);
        if (arrived.Count > 0) Focus(arrived[0].Position); Battle.Log($"Карта {MapAssets.Current}: предводитель вернулся.");
        if (Battle.Rules.TestMode) AutoSave(); else Checkpoint();
    }
    internal static Skirmish RestoreSkirmish(SkirmishSave.Data data) => SkirmishSave.Restore(data, GameData.Read<MapData>(MapAssets.Path("map.json")), GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")),
        GameData.Read<TemplatesData>("res://assets/imported/templates.json"), StartTweaks);
    /// <summary>F2: the next map of the campaign the files of which are in the project (docs/campaign-plan.md, step 2); the second one is watched without the player.</summary>
    /// <summary>The state 3 of the campaign ([1EC6], 32AA): the record 66h is written into the file of the campaign and the victory is announced; the original then leaves the game to its menu (adapter: the port goes on).</summary>
    private bool _leaderRecorded;
    /// <summary>44C0 on the death of the leader: the entry of his participant in the episode block gets FFh and the state is written into the file of the campaign (the original does it with FEC6 on its exit).</summary>
    public void CampaignLeaderLost()
    {
        _leaderRecorded = true; Campaign.LeaderLost((byte)Battle.Rules.PlayerSlot);
        var dos = new FileSaveDos(CampaignSavePath); Campaign.Write(dos); dos.Close();
        Battle.Log("Предводитель потерян: запись участника в файле стёрта (FFh).");
    }
    /// <summary>8A54 writes [1CCB + 16h · owner] = FFh in the episode block when a leader dies (<see cref="Skirmish.LostLeaderEntries"/>): the entries go into the campaign at once, as the DS image of
    /// the original holds them (written into the file with the next record of the campaign). The test mode keeps the player's own entry (the user's exception, docs/test-mode.md).</summary>
    public void ApplyLostLeaders()
    {
        foreach (byte owner in Battle.LostLeaderEntries)
            if (!(Battle.Rules.TestMode && owner == Battle.Rules.PlayerSlot) && !Campaign.IsLost(owner)) Campaign.LeaderLost(owner);
    }
    /// <summary>[1EC6] = 2 (319F loop): the mission leaves for the menu (3C61 fade not ported), which shows the defeat screen 19C6E. Only when the skirmish runs as the
    /// game's scene: a skirmish placed inside another scene (the tests) keeps it.</summary>
    private void LeaveForDefeat()
    {
        GameSession.Ending = 2;
        if (GetTree().CurrentScene == this) ExitMission();
    }
    public void CampaignWon()
    {
        var dos = new FileSaveDos(CampaignSavePath); CampaignState.WriteVictory(dos); dos.Close();
        Battle.Log("Кампания выиграна ([1EC6] = 3): запись 66h в файле."); QueueRedraw();
        // 1CE9A rebuilds the list of the marks (1A0DD) with [1972] = [90CB]; 1CCCD reads the totals of its summary record ([B1C0] + 22h).
        byte player = (byte)Battle.Rules.PlayerSlot;
        var marks = CampaignMapFlags.Build(Campaign.Regions, Campaign.EpisodeArmies, player).ToArray();
        GameSession.VictoryTotals = marks.Length > 0 ? CampaignMapWindow.SummaryMark(Campaign.Regions, marks[0], player, Campaign.EpisodeArmies)[0x22..0x44] : null;
        GameSession.Ending = 3;
        if (GetTree().CurrentScene == this)
        {
            // The exit of [1EC6] = 3 after the record 66h is that of 2: FEC6 writes the slot record 0x99, which 1CE9A looks for.
            var slot = new FileSaveDos(CampaignSavePath); Campaign.Write(slot); slot.Close();
            ExitMission();
        }
    }

    /// <summary>F2 in the test mode: the leader goes to the next map of the campaign that is on its grid.</summary>
    private void TestNextMap()
    {
        var maps = MapAssets.Available().Where(m => CampaignEpisode.Load().PlaceOf(m) != null).ToList(); if (maps.Count < 2) return;
        int next = maps[(maps.IndexOf(MapAssets.Current) + 1) % maps.Count];
        if (!TravelTo(next)) Battle.Log($"Перейти на карту {next} не удалось.");
    }
    public void NextMap()
    {
        var maps = MapAssets.Available().ToList(); if (maps.Count < 2) return;
        MapAssets.Current = maps[(maps.IndexOf(MapAssets.Current) + 1) % maps.Count];
        LoadMapTextures(); Restart(); Battle.Log($"Карта {MapAssets.Current}.");
    }
    public override void _ExitTree() { _playing--; StopAmbient(); if (Battle != null) Battle.Dispose(); ForgetLeft(); FreeFastDraw(); }   // G195
    /// <summary>What a game built on the port adds to the rules of a new map (docs/remake.md); null in the port.</summary>
    public static Action<SkirmishRules>? ExtraRules { get; set; }
    /// <summary>How many maps the leader has left behind when the rules of a new one are made.</summary>
    public static int MapsBehind { get; private set; }
    public void Restart()
    {
        if (Battle != null) Battle.Dispose();
        _leaderRecorded = false;
        var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
        var rules = CampaignRules(scenario, PlayerSlot);
        MapsBehind = _left.Count; ExtraRules?.Invoke(rules);
        rules.TestMode = GameSession.TestMode;   // the test mode of the new game (docs/test-mode.md)
        Battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario,
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        StartTweaks(Battle); StartClock(1); Battle.Recording = true;   // the journal of the orders is the save (docs/port-saves.md)
        BeginBattle();
    }
    /// <summary>The rules of the game on a map for the participant [1972] = <paramref name="player"/>.</summary>
    internal static SkirmishRules CampaignRules(ScenarioData scenario, int player)
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        rules.PlayerSlot = player;
        rules.Pits = true;   // pit traps of the first map (docs/campaign-items.md)
        rules.Fauna = true;   // wolves and bears of slots 6 and 7 (docs/fauna.md)
        rules.HordeSlot = 4;   // the horde of Teymur (docs/horde.md): camps found a tent at random
        // The second AI settlement of the scenario (map 2 Alexander, 5 Mikhail, 7 Igor, 8 Ignaty, 9 Eirik; for Игорь and Эйрик also Oleg's on the map 1), none where the scenario has none: together with the slots 3 and 4
        // these are the roles of data/campaign_map_roles.json on every map for every hero (CampaignSettlementsChecks). The observation copy of the slot 1 on the map 1 is only in the checks (rules.RivalSlot = 1).
        rules.RivalSlot = Skirmish.ScenarioRivalSlot(scenario, rules.PlayerSlot, rules.EnemySlot, rules.HordeSlot);
        return rules;
    }
    /// <summary>What the game does to a new skirmish before the first update (the same for a loaded one).</summary>
    internal static void StartTweaks(Skirmish battle)
    {
        // The idle castle shows «Выбор» and «Разрушить» (WorkFlags 24h) although its scenario record holds 0: the ported castle script sets them (Skirmish.TickBuildingScripts).
        battle.LocalVictory = false;   // the game is the campaign: no local victory of the test skirmish (docs/campaign-blockers.md B03)
    }
    /// <summary>The files of the slot of the chest (<see cref="GameSession.Slot"/>): the save of F5, the autosave of the test mode and the file of the campaign (the records 0x99, 0x7002, 0x22, 66h).</summary>
    public static string SavePath => SlotFile("game");
    public static string AutoSavePath => SlotFile("auto");
    public static string CampaignPath => SlotFile("campaign");
    public static string SlotFile(string kind, int slot = -1) => ProjectSettings.GlobalizePath($"user://save/{kind}_{(slot < 0 ? GameSession.Slot : slot):00}.sav");
    /// <summary>The autosave of the test mode: every <see cref="AutoSaveSeconds"/> of the game and after every arrival on a map.</summary>
    public const double AutoSaveSeconds = 300;
    private double _lastAutoSave;
    private readonly CanvasLayer _testLayer = new() { Layer = 6 };
    private readonly Label _testLabel = new();
    /// <summary>The line of the test mode over the map: the time to the next autosave, the keys and the last messages of the game (the port's log, otherwise seen only in the F1 panel).</summary>
    private void RefreshTestLine()
    {
        _testLabel.Visible = Battle.Rules.TestMode || NoticeText != "" && !Hud.PanelHidden;   // who hides the panel shows the line in his own place
        if (!Battle.Rules.TestMode) { _testLabel.Text = NoticeText; return; }
        int left = Math.Max(0, (int)(AutoSaveSeconds - (Battle.Elapsed - _lastAutoSave)));
        string head = Battle.Outcome.StartsWith("Поражение") || (Battle.HasPlayer && !Battle.Hero.Alive) ? "ПРЕДВОДИТЕЛЬ ПОГИБ — F8: загрузить автосохранение, F9: сохранение (F5)"
            : $"ТЕСТ · карта {MapAssets.Current} · автосохранение через {left / 60}:{left % 60:00} · F5 сохранить · F9 загрузить · F8 автосохранение · F2 следующая карта";
        _testLabel.Text = head + "\n" + string.Join("\n", Battle.Events.TakeLast(3));
    }
    public void AutoSave() { SaveGame(AutoSavePath, "Автосохранение"); _lastAutoSave = Battle.Elapsed; }
    /// <summary>Test mode (F2 or the start on a chosen map): the leader is sent to the map <paramref name="map"/> through the record of the transfer, entering it from the west edge (all maps are open). In the test mode a later map is also checked: the scene check walks the leader to every map of the grid.</summary>
    /// <summary>The entry of the test travel: the middle of the east edge (a probe of 20.12 over the maps 2..10 found a free place there for the leader on every one; the west middle is blocked on 2, 6, 8, 10).</summary>
    public static readonly (uint X, uint Y) TestEntry = (0xfd0, 0x800);
    public bool TravelTo(int map)
    {
        if (!Battle.HasPlayer || !Battle.Hero.Alive || map == MapAssets.Current || !MapAssets.Exists(map)) return false;
        var episode = CampaignEpisode.Load(); var here = CurrentPlace(); var there = episode.PlaceOf(map);
        if (there == null) { Battle.Log($"Карты {map} нет на сетке кампании."); return false; }
        var from = here ?? there.Value;
        return Travel(map, there.Value.X, there.Value.Y, TestEntry.X, TestEntry.Y, (from.X, from.Y));
    }
    /// <summary>F5: the save of the skirmish (the journal) in the file of the container of the original: user://save/game_NN.sav.</summary>
    public void SaveGame() { if (SaveGame(SavePath, "Игра")) Notice("Игра сохранена. F9: загрузить."); }
    /// <summary>A line kept in every save of F5, F8 and the autosaves, and the same line after a load (null: the save has none). Both are null in the port.</summary>
    public Func<string>? KeepExtra { get; set; }
    public Action<string?>? ExtraLoaded { get; set; }
    /// <summary>The same for the save of a map the leader leaves, and when he is back there. Null in the port.</summary>
    public Func<string>? KeepMapExtra { get; set; }
    public Action<string?>? MapExtraLoaded { get; set; }
    /// <summary>The world of a map the leader comes back to, before it catches up with the time that passed elsewhere. Null in the port.</summary>
    public Action<Skirmish>? WorldReopened { get; set; }
    /// <summary>The line of the last load: the scene may load a save before anybody listens.</summary>
    public string? LoadedExtra { get; private set; }
    /// <summary>False: the file could not be written, and the player is told why.</summary>
    public bool SaveGame(string path, string kind)
    {
        try
        {
            System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path)!);
            string campaignFile = ProjectSettings.GlobalizePath(CampaignSavePath);
            var table = new FileSaveDos(CampaignSavePath); Campaign.Write(table); table.Close();   // FEC6 writes the table of the regions and the time as they are now, not as they were at the arrival
            var data = SkirmishSave.Capture(Battle, $"{GameSession.HeroName} к.{MapAssets.Current} {(int)Battle.Elapsed / 60}:{(int)Battle.Elapsed % 60:00}{(kind == "Игра" ? "" : " авто")}", image: true) with
                { Campaign = System.IO.File.Exists(campaignFile) ? System.IO.File.ReadAllBytes(campaignFile) : null, Hero = GameSession.HeroName, HeroRecord = GameSession.HeroRecord, Left = [.. _left.Values.Select(l => l.Save)], Extra = KeepExtra?.Invoke() };
            SkirmishSave.Write(path, data, Battle, ViewCorner(), (Campaign.PlaceX, Campaign.PlaceY)); Battle.Log(kind == "Игра" ? "Игра сохранена (F5)." : $"{kind}: игра сохранена."); return true;
        }
        catch (Exception e) when (e is System.IO.IOException or UnauthorizedAccessException) { Battle.Log($"Сохранить не удалось: {e.Message}"); Notice($"Сохранить не удалось: {e.Message}", 10); return false; }
    }
    /// <summary>F9: the load of the save: the same rules, the orders and the updates of the journal run again.</summary>
    public void LoadGame() { if (LoadGame(SavePath)) Notice("Игра загружена."); }
    /// <summary>The load of a save of any map: the map of the save and the file of the campaign it kept are put back, then the arrival (if the leader came from another map) and the journal run again.</summary>
    public bool LoadGame(string path)
    {
        SkirmishSave.Data data;
        try { data = SkirmishSave.Read(path); }
        catch (Exception e) when (e is System.IO.IOException or System.IO.InvalidDataException or UnauthorizedAccessException) { Battle.Log($"Загрузить не удалось: {e.Message}"); Notice(System.IO.File.Exists(path) ? $"Загрузить не удалось: {e.Message}" : "Такого сохранения ещё нет."); return false; }
        if (!MapAssets.Exists(data.MapNumber)) { Battle.Log($"Сохранение с карты {data.MapNumber}: её файлов нет в проекте."); return false; }
        if (data.Campaign != null)
        {
            System.IO.File.WriteAllBytes(ProjectSettings.GlobalizePath(CampaignSavePath), data.Campaign);
            var campaign = new CampaignState(); var dos = new FileSaveDos(CampaignSavePath); bool read = campaign.Read(dos); dos.Close();
            Campaign = read ? campaign : new CampaignState();
        }
        if (data.Hero != "") { GameSession.HeroName = data.Hero; GameSession.HeroRecord = data.HeroRecord; HeroName = data.Hero; }
        if (data.MapNumber != MapAssets.Current) { MapAssets.Current = data.MapNumber; LoadMapTextures(); }
        var loaded = RestoreSkirmish(data); ForgetLeft(); foreach (var left in data.Left ?? []) _left[(left.X, left.Y)] = new LeftWorld(null, left);
        GameSession.TestMode = loaded.Rules.TestMode; PlayerSlot = loaded.Rules.PlayerSlot;
        var differ = SkirmishSave.VerifyState(path, loaded, (Campaign.PlaceX, Campaign.PlaceY));
        if (loaded.LoadedFromImage && differ is not { Length: 0 })
        {   // the record 0x11 does not agree with the image: the journal is the source of truth
            loaded.Dispose(); loaded = RestoreSkirmish(data with { Image = null }); differ = SkirmishSave.VerifyState(path, loaded, (Campaign.PlaceX, Campaign.PlaceY));
        }
        Battle.Dispose(); Battle = loaded; _leaderRecorded = false; _lastAutoSave = Battle.Elapsed; BeginBattle(); LoadedExtra = data.Extra; ExtraLoaded?.Invoke(data.Extra); Battle.Log(path == AutoSavePath ? "Автосохранение загружено (F8)." : "Игра загружена (F9).");
        if (!Battle.LoadedFromImage) Battle.Log("Образ мира в сохранении не подошёл этой версии игры: партия повторена по журналу.");
        Battle.Log(differ == null ? "Запись состояния 0x11 в файле не найдена или не сошлись размеры." : differ.Length == 0 ? "Состояние 0x11 сошлось с сохранённым побайтно." : $"Состояние 0x11 расходится в областях: {string.Join(", ", differ)}.");
        return true;
    }
    private void BeginBattle()
    {
        Campaign.Player = (byte)Battle.Rules.PlayerSlot; Campaign.Participants = Battle.ParticipantCount;
        Battle.CampaignFile = CampaignSavePath;   // FS:18F (103EC) of the object scripts writes the sent objects (the switches of the hermits) into the file of the campaign
        Battle.CampaignPlace = CurrentPlace() is { } place ? ((byte)place.X, (byte)place.Y) : null;   // [1CC7]/[1CC8]: the beacons of the horde, the place left in the record 0x22
        Battle.TakeFreeRegions(Campaign.Regions);   // no snapshot here: a new mission has made the five steps 11087(5) (3384) before the first 9D39
        _lastAutoSave = Battle.Elapsed;
        Battle.FrameBudgetMs = 14; Battle.SearchTimeLimitMs = 5;   // keep the frame rate when a large army makes the world step slow
        Selection.Clear(); Selection.Add(Battle.Hero.Id); _orderMark = null; _drag = _pan = PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = PlacingBridge = false; _bridgeStart = null;
        PendingOrder = 0; Hud.MenuOpen = false; InventoryWindow = null; Manuscript = null; _heardPanel = null; Battle.ItemWindowRequested -= OpenPickedItem; Battle.ItemWindowRequested += OpenPickedItem; Battle.ManuscriptRequested -= OpenManuscript; Battle.ManuscriptRequested += OpenManuscript; ResetMessages(); ResetSquads();   // once, also for a map come back to
        _smallMapUpdate = -1; FocusHero(); RefreshUi(); RedrawWorld();
    }
    public void SelectArmy()
    {
        Take(Battle.FormSquad(Battle.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker).Select(a => a.Id)));
    }
    public void SelectCastle()
    {
        if (!Battle.PlayerCastle.Alive) return;
        Selection.Clear(); Selection.Add(Battle.PlayerCastle.Id); PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = false;
        Focus(Battle.PlayerCastle.Position); RefreshUi(); InterfaceSound(SelectSound);
    }
    /// <summary>The tool state 7 of the selected producer («Выбор», the «eye» button, 538D): its list is open. The state stays through the placing of a chosen building (0Ah), while <see cref="BuildMenuVisible"/> hides the
    /// list, and ends with the selection, Esc or the right button (53A8), or with a button of the mode 0 (622F → 4938: «Построить» starts the production and closes the list).</summary>
    public bool BuildMenuOpen { get { SyncBuildMenu(); return _buildMenuOpen; } set { SyncBuildMenu(); _buildMenuOpen = value; if (!value) _buildPanel = null; } }
    private bool _buildMenuOpen;
    private uint? _buildMenuOf;
    /// <summary>The selected building of the player whose list «Выбор» can be open.</summary>
    private SkirmishActor? BuildMenuProducer => SelectedProducer ?? (Selection.Count == 1 && Battle.PlayerCastle.Alive && Selection.Contains(Battle.PlayerCastle.Id) ? Battle.PlayerCastle : null);
    private void SyncBuildMenu()
    {
        var producer = BuildMenuProducer; if (producer?.Id == _buildMenuOf) return;
        _buildMenuOf = producer?.Id; _buildPanel = null; _buildMenuOpen = false;
    }
    private OriginalBuildPanel? _buildPanel;
    private BuildItem[] _buildItems = [];
    /// <summary>The open list (58CA): laid out when it opens, with the lines the development tree accepts at that moment; null while it is hidden.</summary>
    public OriginalBuildPanel? BuildPanel
    {
        get
        {
            if (!BuildMenuVisible) { _buildPanel = null; return null; }
            if (_buildPanel != null) return _buildPanel;
            _buildItems = BuildItems();
            return _buildPanel = new OriginalBuildPanel([.. _buildItems.Select(i => (byte)i.TemplateIndex)], BuildMenuProducer!.Record[0], t => Convert.FromHexString(Battle.TemplateOf(t).RawRecordHex));
        }
    }
    private OriginalBuildPanel.Stocks BuildStocks() { var r = Battle.Resources; return new(r.First, r.Second, r.Third, r.Fourth); }
    private OriginalBuildPanel? _heardPanel;
    private void BuildPanelPass()
    {
        var open = BuildPanel; if (_heardPanel != null && _heardPanel != open) InterfaceSound(CloseSound); _heardPanel = open;   // 5C2E → 5CC2: the pass that finds the tool state not 7 any more closes the list
        if (open is not { } panel) return;
        bool live = DisplayServer.GetName() != "headless" && !Hud.MenuOpen;
        var mouse = live ? ToHud(GetViewport().GetMousePosition()) - new Vector2(Hud.Shift, 0) : Vector2.Zero;
        panel.Pass(BuildMenuProducer!.Record, BuildStocks(), _clock[0x19e7], 0, (ushort)Math.Clamp(mouse.X, 0, 639), (ushort)Math.Clamp(mouse.Y, 0, 479));   // the choice comes from the press event: ClickBuildPanel
    }
    /// <summary>A left click on a row of the list at a point of the original frame; 6294 decides what it does.</summary>
    public void ClickBuildPanel(Vector2 classic)
    {
        if (Battle.Paused || Battle.Outcome != "" || BuildPanel is not { } panel) return;
        var choice = panel.Click(BuildMenuProducer!.Record, BuildStocks(), (ushort)Math.Clamp(classic.X, 0, 639), (ushort)Math.Clamp(classic.Y, 0, 479));
        if (choice.Kind != OriginalBuildPanel.Choice.None) _buildItems[choice.Row].Start();
        if (!BuildMenuVisible) _buildPanel = null;
    }
    /// <summary>The screen «Вход» of the player's laboratory (its slot 2, mode 9 = 54B4). The original leaves it by 5DA5 (Esc, the right button, the health of
    /// the laboratory at +46 of its template or below, <see cref="OriginalLabDialog.Stays"/>); closing on another selection is the port's (the screen covers the map,
    /// but the port keeps its keyboard selection).</summary>
    public OriginalLabDialog? LabDialog { get; private set; }
    public SkirmishActor? LabDialogLab { get; private set; }
    private byte _fs13d;
    public void OpenLabDialog(SkirmishActor lab)
    {
        if (LabDialogLab == lab) return;
        LabDialog = new OriginalLabDialog(Convert.FromHexString(InterfaceData.Load().LabScreen!.BlockHex), lab.Record[0]); LabDialogLab = lab;
    }
    public void CloseLabDialog() { LabDialog = null; LabDialogLab = null; }
    /// <summary>One pass of the open laboratory screen with the mouse of the logical screen (left button = bit 0, right = bit 1 of INT 33h).</summary>
    private void LabDialogPass()
    {
        if (LabDialog == null || LabDialogLab == null) return;
        if (!Skirmish.IsPlayerLab(LabDialogLab) || Selection.Count != 1 || !Selection.Contains(LabDialogLab.Id)) { CloseLabDialog(); return; }
        bool live = DisplayServer.GetName() != "headless";
        var mouse = live ? ToHud(GetViewport().GetMousePosition()) : Vector2.Zero;
        uint buttons = live ? (uint)((Input.IsMouseButtonPressed(MouseButton.Left) ? 1 : 0) | (Input.IsMouseButtonPressed(MouseButton.Right) ? 2 : 0)) : 0;
        if (!Battle.LabScreenPass(LabDialog, LabDialogLab, _fs13d, buttons, (ushort)Math.Clamp(mouse.X, 0, 639), (ushort)Math.Clamp(mouse.Y, 0, 479), HeldKey)) CloseLabDialog();
    }
    /// <summary>The group panel of the original (59DE, <see cref="OriginalGroupPanel"/>) while more than one of the player's units is selected; rebuilt when the selection changes
    /// (the port's selection stands for the group +1B = [1C87]; what makes the original call 59DE again is not traced). <see cref="GroupPanelActors"/>: a member of each row's kind.</summary>
    public OriginalGroupPanel? GroupPanel { get; private set; }
    public List<SkirmishActor> GroupPanelActors { get; } = [];
    private readonly HashSet<uint> _groupPanelFor = [];
    private void GroupPanelPass()
    {
        var members = Battle.Actors.Where(a => a.Team == 0 && a.Alive && Selection.Contains(a.Id)).ToList();
        if (members.Count < 2 || LabDialog != null || Hud.PanelHidden) { GroupPanel = null; GroupPanelActors.Clear(); _groupPanelFor.Clear(); return; }
        var group = members.Select(a => new OriginalGroupPanel.Member(a.Id, a.Record)).ToList();
        if (GroupPanel == null || !_groupPanelFor.SetEquals(Selection))
        {
            GroupPanel = new OriginalGroupPanel(group, (army, template) => members.First(a => a.Record[0] == army && a.Record[0xe] == template).Parameters is { Length: > 6 } t ? BinaryPrimitives.ReadUInt16LittleEndian(t.AsSpan(5)) : (ushort)0);
            GroupPanelActors.Clear(); GroupPanelActors.AddRange(GroupPanel.Rows.Select(r => members.First(a => a.Record[0] == r[0x14] && a.Record[0xe] == r[2])));
            _groupPanelFor.Clear(); _groupPanelFor.UnionWith(Selection);
        }
        bool live = DisplayServer.GetName() != "headless";
        var mouse = live ? ToHud(GetViewport().GetMousePosition()) - new Vector2(Hud.Shift, 0) : Vector2.Zero;   // the rows lie at the right edge of the map window, which a wide screen moves by Shift
        uint buttons = live ? (uint)((Input.IsMouseButtonPressed(MouseButton.Left) ? 1 : 0) | (Input.IsMouseButtonPressed(MouseButton.Right) ? 2 : 0)) : 0;
        var removed = GroupPanel.Pass(group, _clock[0x19e7], buttons, (ushort)Math.Clamp(mouse.X, 0, 639), (ushort)Math.Clamp(mouse.Y, 0, 479));
        if (removed.Count > 0)
        {
            byte squad = SelectedSquad; if (squad != 0) Battle.LeaveSquad(removed);
            Selection.ExceptWith(removed); if (squad != 0) SelectSquad(squad); RefreshUi();
        }
    }
    /// <summary>A line of the list and what its choice starts.</summary>
    public sealed record BuildItem(TemplateEntry Template, int TemplateIndex, Action Start);
    /// <summary>The lines of the producer's WRK table (AH = 6, data/original_production.json) in their order that the development tree of the player accepts (A5F4); the others are not in the list.</summary>
    private BuildItem[] TableItems(SkirmishActor producer) =>
        [.. OriginalBuildPanel.Accepted(Battle.ProductionTemplates(producer), Battle.TreeOf(Battle.Rules.PlayerSlot)).Select(t => new BuildItem(Battle.TemplateOf(t), t, () => StartItem(producer, t)))];
    public BuildItem[] CastleBuildItems() => TableItems(Battle.PlayerCastle);
    private void StartItem(SkirmishActor producer, int index)
    {
        bool castle = producer.Id == Battle.PlayerCastle.Id;
        switch (index)
        {
            case 3 when castle: BeginBarracksPlacement(); break;
            case 4 when castle: BeginMillPlacement(); break;
            case 6 when castle: BeginMinePlacement(); break;
            case 9 when castle: BeginFarmPlacement(); break;
            case var _ when castle && index != 10: BeginCastlePlacement(index); break;
            case 5: BeginFencePlacement(); break;
            case 7: BeginBridgePlacement(); break;
            case 13: BeginTowerPlacement(); break;
            case 14: BeginCastlePlacementFactory(14); break;
            default: Battle.OrderUnit(producer, index); RefreshUi(); break;   // 6330: into the queue; the production waits for «Построить»
        }
    }
    /// <summary>The castle's list: a building of any index of the list is placed like the factory (near the castle, paid up front).</summary>
    public void BeginCastlePlacement(int index)
    {
        if (Battle.Paused || Battle.Outcome != "" || !Selection.Contains(Battle.PlayerCastle.Id) || !Battle.PlayerCastle.Alive) return;
        _placingIndex = index; PlacingFactory = true; PlacingLeader = false; PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingBridge = false; RefreshUi();
    }
    /// <summary>The smithy (<see cref="SkirmishRules.Smithy"/>) is placed: the building of the laboratory under the index −12, so that no other placing is taken for it.</summary>
    public bool PlacingSmithy => PlacingFactory && _placingIndex == SmithyIndex;
    private const int SmithyIndex = -12;
    public void BeginSmithyPlacement() { if (Battle.KnowsSmithy(Battle.Rules.PlayerSlot)) BeginCastlePlacement(SmithyIndex); }
    internal void EndPlacingForTest() => PlacingFactory = false;
    /// <summary>The picture of a smithy in the place of the laboratory's; null in the port, which has none. False: the frame of the laboratory is drawn.</summary>
    public static Func<SkirmishMain, SkirmishActor, bool>? SmithyLook { get; set; }
    /// <summary>Drawn over a building with a level (<see cref="SkirmishActor.Grade"/>, never in the port): the picture of the building and its left upper corner.</summary>
    public static Action<SkirmishMain, SkirmishActor, BattleFrame, Vector2>? GradeLook { get; set; }
    /// <summary>A finished barracks, stable or factory of the player is selected: its list hires the units of its production row.</summary>
    public SkirmishActor? SelectedProducer => Selection.Count == 1 && Battle.Find(Selection.Single()) is { } p && Skirmish.IsPlayerProducer(p) ? p : null;
    /// <summary>A finished factory of the player is selected: its list offers the line buildings (the bridge; fence, gate, tower and the siege engines are not offered yet).</summary>
    public SkirmishActor? SelectedFactory => Selection.Count == 1 && Battle.Find(Selection.Single()) is { } f && Skirmish.IsFactory(f) ? f : null;
    /// <summary>A finished laboratory of the player is selected: its list offers the researchable items (cost in gold, paid while the research runs).</summary>
    public SkirmishActor? SelectedLab => Selection.Count == 1 && Battle.Find(Selection.Single()) is { } l && Skirmish.IsPlayerLab(l) ? l : null;
    public IReadOnlyList<Skirmish.ResearchRow> LabRows() => SelectedLab == null ? [] : Battle.ResearchRows();
    public void StartLabResearch(Skirmish.ResearchRow row) { if (SelectedLab is { } lab) { Battle.StartResearch(lab, row); RefreshUi(); } }
    public BuildItem[] BuildItems() => BuildMenuProducer is { } p ? TableItems(p) : [];
    /// <summary>The list is on the screen: a chosen building closes it (5C2E: the state is 0Ah, 5CC2), the end of the placing brings it back (5580 → 538D).</summary>
    public bool BuildMenuVisible => BuildMenuOpen && BuildMenuProducer != null && !PlacingBuilding && !PlacingBridge;
    /// <summary>The chosen building may be placed with its middle at the cell: the ground, the fog and the money.</summary>
    public bool PlacementClear(Vector2I cell) => _moving != 0 && PlacingFactory ? !Battle.Paused && Explored(cell) && MovingBuilding is { } house && Battle.CanAfford(Battle.MovePrice(house)) && Battle.MoveFits(house, cell) : !Battle.Paused && Explored(cell) && (PlacingLeader || (PlacingSmithy ? Battle.CanAfford(Skirmish.SmithyPrice) : PlacingFactory && _placingIndex == 13 ? Battle.CanAfford(Battle.TowerPrice(PlacingTower)) : Battle.CanAfford(PlacingTemplate ?? Battle.MillTemplate))) && (PlacingLeader ? (Battle.Find(_placingLeader) is { } builder ? Battle.ProbePlaceable(builder, cell) : new(ConstructionPlacementStatus.Rejected)) : PlacingFarm ? Battle.ProbeFarm(cell) : PlacingFactory ? Battle.ProbeIndex(Math.Abs(_placingIndex), cell) : PlacingBarracks ? Battle.ProbeBarracks(cell) : PlacingMine ? Battle.ProbeMine(cell) : Battle.ProbeMill(cell)).Status == ConstructionPlacementStatus.Clear;
    public TemplateEntry? PlacingTemplate => PlacingLeader ? (Battle.Find(_placingLeader) is { } leader ? Battle.PlaceableOf(leader) : null) : PlacingFactory ? Battle.TemplateOf(Math.Abs(_placingIndex)) : PlacingBarracks ? Battle.BarracksTemplate : PlacingMill ? Battle.MillTemplate : PlacingMine ? Battle.MineTemplate : PlacingFarm ? Battle.FarmTemplate : null;
    public void HireWorker()
    {
        if (!Selection.Contains(Battle.PlayerCastle.Id)) return;
        Battle.QueueWorker();
        RefreshUi();
    }
    public void HireMilitia()
    {
        if (Selection.Count != 1 || Battle.Find(Selection.Single()) is not { } barracks || !Skirmish.IsBarracks(barracks) || barracks.Team != 0) return;
        Battle.QueueBarracksMilitia(barracks);
        RefreshUi();
    }
    public void CancelRecruitment()
    {
        if (Selection.Contains(Battle.PlayerCastle.Id)) Battle.CancelRecruitment();
        else if (Selection.Count == 1 && Battle.Find(Selection.Single()) is { } barracks && Skirmish.IsBarracks(barracks) && barracks.Team == 0) Battle.CancelBarracksRecruitment(barracks);
        RefreshUi();
    }
    public void BeginBarracksPlacement()
    {
        if (Battle.Paused || Battle.Outcome != "" || !Selection.Contains(Battle.PlayerCastle.Id) || !Battle.PlayerCastle.Alive) return;
        PlacingBarracks = true; PlacingMill = PlacingFarm = PlacingMine = PlacingFactory = PlacingLeader = false; RefreshUi();
    }
    public void BeginBridgePlacement() => BeginLinePlacement(7);
    public void BeginFencePlacement() => BeginLinePlacement(5);
    private void BeginLinePlacement(int index)
    {
        if (Battle.Paused || Battle.Outcome != "" || SelectedFactory == null) return;
        Battle.LineIndex = index; PlacingBridge = true; _bridgeStart = null; PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = false; RefreshUi();
    }
    public void BeginFactoryPlacement()
    {
        if (Battle.Paused || Battle.Outcome != "" || !Selection.Contains(Battle.PlayerCastle.Id) || !Battle.PlayerCastle.Alive) return;
        _placingIndex = 15; PlacingFactory = true; PlacingLeader = false; PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = false; RefreshUi();
    }
    /// <summary>The pictures of the towers of another kind (<see cref="SkirmishRules.TowerKinds"/>): the frame of the building and what is drawn over it. Null in the port, which has no such towers.</summary>
    public static (Func<SkirmishActor, int> Frame, Action<SkirmishMain, SkirmishActor> Draw)? TowerLook { get; set; }
    /// <summary>The kind of the tower that is being placed (<see cref="PlacingFactory"/> with the template 13).</summary>
    public TowerKind PlacingTower { get; private set; }
    public void BeginTowerPlacement(TowerKind kind = TowerKind.Plain)
    {
        if (Battle.Paused || Battle.Outcome != "" || SelectedFactory == null) return;
        PlacingTower = kind; _placingIndex = 13; PlacingFactory = true; PlacingLeader = false; PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingBridge = false; RefreshUi();
    }
    public void BeginCastlePlacementFactory(int index)
    {
        if (Battle.Paused || Battle.Outcome != "" || SelectedFactory == null) return;
        _placingIndex = index; PlacingFactory = true; PlacingLeader = false; PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingBridge = false; RefreshUi();
    }
    public void BeginMinePlacement()
    {
        if (Battle.Paused || Battle.Outcome != "" || !Selection.Contains(Battle.PlayerCastle.Id) || !Battle.PlayerCastle.Alive) return;
        PlacingMine = true; PlacingMill = PlacingFarm = PlacingBarracks = PlacingFactory = PlacingLeader = false; RefreshUi();
    }
    public void BeginFarmPlacement()
    {
        if (Battle.Paused || Battle.Outcome != "" || !Selection.Contains(Battle.PlayerCastle.Id) || !Battle.PlayerCastle.Alive) return;
        PlacingFarm = true; PlacingMill = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = false; RefreshUi();
    }
    public void BeginMillPlacement()
    {
        if (Battle.Paused || Battle.Outcome != "" || !Selection.Contains(Battle.PlayerCastle.Id) || !Battle.PlayerCastle.Alive) return;
        PlacingMill = true; PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = false; RefreshUi();
    }
    private Vector2 _pausePointer;
    public void TogglePause()
    {
        if (!_ready || Battle.Outcome != "") return;
        Battle.Paused = !Battle.Paused;
        if (Battle.Paused) { _drag = _pan = false; _pausePointer = GetViewport().GetMousePosition(); }
        RefreshUi(); Hud.QueueRedraw();
    }
    public void ChangeSpeed() { Speed = Speed == 1 ? 2 : Speed == 2 ? 4 : 1; RefreshUi(); }
    /// <summary>A speed the button does not have; the port never asks for one.</summary>
    public void TakeSpeed(float speed) { Speed = speed; RefreshUi(); }
    public void FocusHero() => Focus(Battle.Hero.Position - new Vector2(0, 100));
    /// <summary>49F5..4A27, the space bar of the original (F and End here, the space pauses): the leader is selected with the sound 4 and shown; nothing more if he is the one selected already.</summary>
    public void ShowHero()
    {
        FocusHero(); if (!Battle.Hero.Alive || SelectedSquad == 0 && Selection.Count == 1 && Selection.Contains(Battle.Hero.Id)) return;
        SelectOne(Battle.Hero.Id); InterfaceSound(SelectSound);
    }
    public void FocusObjective()
    {
        var target = Battle.Objective.Standing ? Battle.Objective : Battle.Actors.FirstOrDefault(a => a.Team == 1 && a.Alive && !a.Structure);
        if (target != null) Focus(target.Position);
    }
    internal void FocusForTest(Vector2 at) => Focus(at);
    private void Focus(Vector2 point) => FocusWorld(point);
    /// <summary>Scale and origin of the 640×480 interface in the window.</summary>
    public float HudScale { get; private set; } = 1;
    public Vector2 HudOrigin { get; private set; }
    private void Layout()
    {
        var size = GetViewportRect().Size;
        // 4:3 keeps the original 640 width; 16:10 gives 768, 16:9 about 853; wider screens are pillarboxed at 16:9.
        float width = DisplaySettings.ClassicLayout ? 640 : Mathf.Clamp(MathF.Floor(480 * size.X / size.Y), 640, MathF.Floor(480 * 16 / 9f));
        Hud.Width = width;
        float old = HudScale;
        HudScale = Math.Max(.25f, Math.Min(size.X / width, size.Y / OriginalHud.Size.Y));
        HudOrigin = ((size - new Vector2(width, OriginalHud.Size.Y) * HudScale) / 2).Floor();
        _hudLayer.Transform = new Transform2D(0, Vector2.One * HudScale, 0, HudOrigin);
        if (Camera.Zoom.X == old && old != HudScale) Camera.Zoom = Vector2.One * HudScale;   // window resized: keep 1 original pixel per HUD pixel
    }
    /// <summary>The map window of a game with a panel of its own (<see cref="OriginalHud.PanelHidden"/>) in screen points; null in the port: the window of the original frame.</summary>
    public Rect2? MapArea { get; set; }
    /// <summary>With <see cref="MapArea"/>: how far (screen points) the view may go over the upper and the lower edge of the map, so that the corners of the foreign panel hide nothing.</summary>
    public Vector2 MapSlack { get; set; }
    /// <summary>The port scrolls with W, A, S, D; a panel with these letters turns it off.</summary>
    public bool LetterScrolling { get; set; } = true;
    /// <summary>Screen rectangle of the map window.</summary>
    public Rect2 MapScreenRect => MapArea ?? new(HudOrigin + Hud.MapRect.Position * HudScale, Hud.MapRect.Size * HudScale);
    /// <summary>Screen point of a point given in the original 640×480 frame (panel points follow the panel to the right edge).</summary>
    public Vector2 ClassicToScreen(Vector2 point) => HudOrigin + Hud.FromClassic(point) * HudScale;
    public Vector2 ToHud(Vector2 screen) => (screen - HudOrigin) / HudScale;
    /// <summary>World rectangle visible through the map window.</summary>
    public Rect2 VisibleWorld()
    {
        var inverse = GetViewport().GetCanvasTransform().AffineInverse(); var rect = MapScreenRect;
        var a = inverse * rect.Position; return new Rect2(a, inverse * rect.End - a);
    }
    /// <summary>Center the map window on a world point.</summary>
    public void FocusWorld(Vector2 point)
    {
        _glide = Vector2.Zero;
        Camera.Position = point - (MapScreenRect.GetCenter() - GetViewportRect().Size / 2) / Camera.Zoom; ClampCamera();
    }
    /// <summary>The corner of the view in cells (A320: [1906]/[190A]), for the state record.</summary>
    private (uint X, uint Y) ViewCorner()
    {
        var shift = (MapScreenRect.GetCenter() - GetViewportRect().Size / 2) / Camera.Zoom; var half = MapScreenRect.Size / Camera.Zoom / 2;
        var corner = Camera.Position + shift - half;
        return ((uint)Math.Max(0, Mathf.FloorToInt(corner.X / 32)), (uint)Math.Max(0, Mathf.FloorToInt(corner.Y / 32)));
    }
    private void ClampCamera()
    {
        if (Battle == null) return;
        var shift = (MapScreenRect.GetCenter() - GetViewportRect().Size / 2) / Camera.Zoom;
        var half = MapScreenRect.Size / Camera.Zoom / 2;
        var size = new Vector2(Battle.Map.Width, Battle.Map.Height) * 32;
        var center = Camera.Position + shift;
        center = new Vector2(Mathf.Clamp(center.X, half.X, Math.Max(half.X, size.X - half.X)), Mathf.Clamp(center.Y, half.Y - MapSlack.X / Camera.Zoom.Y, Math.Max(half.Y, size.Y - half.Y + MapSlack.Y / Camera.Zoom.Y)));
        Camera.Position = center - shift;
    }
    /// <summary>The timer of the original: channel 0 of the PIT with the divisor 4000h (418A), so the counter [19E4] runs at 1193182 / 16384 Hz (41C6).</summary>
    public const double TimerHz = 1193182.0 / 16384;
    /// <summary>The cells of the data segment the clock uses: [19E4] the timer counter, [19E5]/[19E6]/[19E7] the 5- and 2-tick flags, [1C35] the key held down,
    /// [1C4D]/[1C4E] the last step and the step permission, [908E] «Игра», [4169] (zero: the gate runs).</summary>
    private readonly byte[] _clock = NewClock();
    private static byte[] NewClock() { var ds = new byte[0x10000]; ds[0x908e] = 0xfd; return ds; }   // 11293/112BB: the default FDh
    private readonly ActionRegs _clockRegs = new();
    private double _timerTicks;
    private int _objectCountdown = 2;   // [1C4F] of 42BB
    /// <summary>2568, 2577 of the loading 2D9E: [1C4D] = 0 and [1C4F] = 1, so the first pass of 319F over a new map makes a step and walks the objects before anything is drawn (the fog is closed until then). [19E4] has gone on during
    /// the loading, so A10B lets the step through; after the five steps of an arrival [1C4F] is 2. ADAPTER: how far [19E4] went during the loading is not known (the port loads on another machine); any distance of FFh − [908E] ticks or more gives the same
    /// first step, 80h stands for it, and the first pass comes with the first frame, whatever its length.</summary>
    private void StartClock(int countdown) { _objectCountdown = countdown; _clock[0x1c4d] = (byte)(_clock[0x19e4] - 0x80); _timerTicks = Math.Max(_timerTicks, 1); }
    /// <summary>«Игра» [908E]: F0h..FEh, default FDh; the world steps every FFh − [908E] timer ticks (A10B), the objects every second step (42BB).
    /// The keys 4Ah / 4Eh held down ([1C35]) lower / raise it once per five ticks (A10B); the buttons of the menu by one (LE:1 11364).</summary>
    public byte GameSpeed => _clock[0x908e];
    /// <summary>The scan code the clock sees in [1C35] (40EE keeps the key held down): 4Ah numpad −, 4Eh numpad +, 0 none.</summary>
    public ushort HeldKey { get => BitConverter.ToUInt16(_clock, 0x1c35); set => BitConverter.TryWriteBytes(_clock.AsSpan(0x1c35), value); }
    public void ChangeSpeed(int step)
    {
        int next = GameSpeed + step;
        if (next is >= 0xf0 and <= 0xfe) _clock[0x908e] = (byte)next;
        RefreshUi();
    }
    private readonly OriginalPaletteFades _paletteFades = new();
    /// <summary>A colour of the screen palette: FDh..FFh as C06E has set them last, the others as in the file.</summary>
    public Color PaletteColour(int index)
    {
        if (_paletteFades.Colour(index) is { } c) return Color.Color8((byte)(c.R << 2 | c.R >> 4), (byte)(c.G << 2 | c.G >> 4), (byte)(c.B << 2 | c.B >> 4));
        var palette = FogLayer.Graphics.Palette; return Color.Color8(palette[3 * index], palette[3 * index + 1], palette[3 * index + 2]);
    }
    /// <summary>Runs the timer for <paramref name="seconds"/>: each tick raises [19E4] and runs the speed gate A10B (<see cref="OriginalUnitActions.SpeedGate"/>); a permitted
    /// world step ([1C4E]) counts down [1C4F] of 42BB, and every second one is an update of the objects. Returns the number of object updates.</summary>
    public int RunClock(double seconds)
    {
        _timerTicks += Math.Max(0, seconds) * TimerHz;
        int updates = 0;
        while (_timerTicks >= 1)
        {
            _timerTicks -= 1; _clock[0x19e4]++;
            if (OriginalUnitActions.SpeedGate(_clock, _clockRegs) is byte fs13d) _fs13d = fs13d;
            _paletteFades.Pass(_clock[0x19e4]);   // 9C33: C06E
            LabDialogPass(); SquadPass(); GroupPanelPass(); BuildPanelPass(); InventoryPass(); MessagePass();   // the mission loop: A10B, then (after 114E8) the widget callbacks E559 of 44C0 and the mouse state of E08B
            if (_clock[0x1c4e] != 0 && !TimeStopped && --_objectCountdown == 0) { _objectCountdown = 2; updates++; }
        }
        return updates;
    }
    public void ChangeScrollSpeed(int step) => Pan = OriginalScrollRules.ChangePan(Pan, step);
    /// <summary>Pending targeting: 2 move, 3 attack, 4 forestry, 8 mine; UI adapter to the supported world commands.</summary>
    public int PendingOrder { get; private set; }
    private uint _orderUnit;   // [1969]: the object whose slot armed the pending mode
    public void CancelOrder() => PendingOrder = 0;
    /// <summary>The next click on the map gives this order (2 move, 3 attack) to the selection, as after a button of the panel.</summary>
    public void ArmOrder(int order) { if (!Battle.Paused && Battle.Outcome == "" && Selection.Count > 0) PendingOrder = order; }
    /// <summary>The building in the hand is put away, as with the right button.</summary>
    public void EndPlacement() { PlacingBridge = false; _bridgeStart = null; PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = false; RefreshUi(); }
    /// <summary>Use the decoded DAT mode/group pair, shared by differently drawn worker and soldier buttons.</summary>
    public void OrderSlot(SkirmishActor unit, InterfaceSlot slot)
    {
        if (Battle.Paused || Battle.Outcome != "" || unit.Team != 0 || !unit.Alive || !Selection.Contains(unit.Id)) return;
        switch (slot.Mode, slot.RawGroup)
        {
            case (0, 1): Battle.Stop(Selection); PendingOrder = 0; break;
            case (1, 2): PendingOrder = 2; break;
            case (2, 3): PendingOrder = 3; break;
            case (4, 4) when unit.Worker: PendingOrder = 4; break;
            case (8, 7) when unit.Worker: PendingOrder = 8; break;
            case (0, 5) when unit.Worker: Battle.CarryLoad(Selection); PendingOrder = 0; break;   // «Отнести мешок», «Отнести бревно»
            case (6, 6): PendingOrder = 6; _orderUnit = unit.Id; break;   // «Захватить»: 5297 arms the mode 6, the map click goes to 52A6
            case (7, _) when BuildMenuProducer?.Id == unit.Id: BuildMenuOpen = true; break;   // 538D; a second press keeps the started button (6267)
            case (9, _) when Skirmish.IsPlayerLab(unit): OpenLabDialog(unit); break;
            case (5, _) when Battle.PlaceableOf(unit) != null: _placingLeader = unit.Id; PlacingLeader = true; PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingBridge = false; PendingOrder = 0; RefreshUi(); break;   // 61C7 → 51AC: [2849] = the castle of the leader, the pit of the worker («Вырыть яму»), [2] = 5
            case (11, _) when unit.Hero: OpenInventory(); break;   // «Выбор» of the leader (ARMY__02 template 20): 61C7 dispatches the mode 0Bh to 5593   // «Вход»: 54B4 opens the screen of the block of the AH = 6 table
            case var _ when slot.Label == "Ремонт" && unit.Structure: Battle.StartRepair(unit); break;
            case (0, _) when slot.Label == "Построить" && Skirmish.ScriptProducer(unit): if (Battle.StartProduction(unit)) BuildMenuOpen = false; break;   // slot 4: 622F → 4938 closes the list, 623D the next action 4, the script produces (FS:49)
            case (0, _) when slot.Label == "Отмена" && unit.Structure: Battle.StopProduction(unit); break;   // slot 0: the next action 0, A879 gives the price back (AA65) and keeps the queue
            case var _ when slot.Label is "Открыть" or "Закрыть" or "Автомат" && unit.Source.TemplateName == "Ворота": Battle.SetGateMode(unit, slot.Label == "Открыть" ? 1 : slot.Label == "Закрыть" ? 0 : 2); break;
            case var _ when slot.Label == "Разрушить" && unit.Structure: Battle.Demolish(unit); break;
            default: Battle.Log($"Приказ «{slot.Label}» ещё не перенесён."); break;
        }
    }
    private void ApplyPanelOrder(Vector2 point)
    {
        if (Battle.Paused || Battle.Outcome != "") return;
        var cell = new Vector2I((int)MathF.Floor(point.X / 32), (int)MathF.Floor(point.Y / 32));
        var target = Pick(point);
        bool accepted = PendingOrder switch
        {
            2 => OrderMove(cell),
            3 => target != null && Battle.Attackable(target) && OrderAttack(target),   // 4E40: any object of another owner without the bit 8 of [0D]
            4 => OrderTimber(cell),
            8 => target != null && Skirmish.IsMine(target) && OrderMine(target),   // 53D3: DAT[40] & F00h = 400h, whoever owns it
            6 when SelectedSquad is not 0 and var squad => target != null && Battle.SquadCapture(squad, target.Id),   // 52A6 for a group: 1FB9C
            6 => target != null && Battle.Find(_orderUnit) is { } unit && Battle.OrderCapture(unit, target.Id),
            _ => false,
        };
        // 4DA1, 4EF4, 5128, 5315, 543E: the confirmed click, for the strike before the question about the war 4F04. 4D50 and 50F4 take any place of the map and end the tool (4938), whatever comes of the walk.
        accepted |= PendingOrder is 2 or 4 && Battle.Inside(cell) || PendingOrder == 6 && target != null && Battle.PlayerObjectClass(target) is var cl && (cl & 0x10) != 0 && (cl & 3) != 2;
        if (accepted || PendingOrder == 3 && target != null && Battle.Attackable(target)) InterfaceSound(OrderSound);
        if (accepted) { OrderNoted?.Invoke(point, PendingOrder switch { 3 => 2, 4 => 4, _ => 1 }); PendingOrder = 0; _orderMark = point; _markUntil = Battle.Elapsed + 2; }
    }
    /// <summary>LE:1 3FA1 (OriginalScrollRules): whole-cell steps at the screen edge or with the arrow keys.</summary>
    public void ScrollMap(double delta)
    {
        _scrollTicks += Math.Max(0, delta) * OriginalCursorRules.TimerHz;
        if (ManuscriptOpen) { CursorFamily = OriginalScrollRules.Arrow; CursorHotSpot = 0; return; }   // 3FA1 returns at once while [19C2] = 0 (1286A)
        bool keys = !Input.IsKeyPressed(Key.Ctrl);
        var mouse = ToHud(GetViewport().GetMousePosition());
        bool pointer = EdgeScrolling && DisplayServer.GetName() != "headless" && DisplayServer.WindowIsFocused();
        var input = new ScrollInput(pointer ? Math.Clamp(mouse.X, 0, Hud.Width - 1) : Hud.Width / 2, pointer ? Math.Clamp(mouse.Y, 0, 479) : 240, Hud.Width, 480,
            keys && Input.IsKeyPressed(Key.Left), keys && Input.IsKeyPressed(Key.Right), keys && Input.IsKeyPressed(Key.Up), keys && Input.IsKeyPressed(Key.Down));
        var step = OriginalScrollRules.Step(input, unchecked((byte)(ulong)_scrollTicks), _scrollLast, Pan);
        _scrollLast = step.LastTimer; CursorFamily = (step.CursorFirst, step.CursorLast); CursorHotSpot = 0;
        var logical = ToHud(GetViewport().GetMousePosition());
        if (CursorFamily == OriginalScrollRules.Arrow && Hud.BuildItemAt(logical) != null) CursorFamily = OriginalOrderCursor.Select;   // sickle over the list
        else if (CursorFamily == OriginalScrollRules.Arrow && PlacingBuilding && MapScreenRect.HasPoint(GetViewport().GetMousePosition()))
        { CursorFamily = OriginalOrderCursor.Place; CursorHotSpot = OriginalOrderCursor.HotSpot; }
        else if (CursorFamily == OriginalScrollRules.Arrow && PendingOrder is 2 or 3 or 4 && MapScreenRect.HasPoint(GetViewport().GetMousePosition()))
        {
            // Port pending orders 2 (move) and 3 (attack) correspond to the original modes 1 and 2, 4 (timber) to the mode 4 (50F4).
            var hovered = Pick(GetGlobalMousePosition());
            byte? cls = hovered == null ? null : Battle.PlayerObjectClass(hovered);
            CursorFamily = OriginalOrderCursor.For(PendingOrder switch { 2 => 1, 4 => 4, _ => 2 }, cls); CursorHotSpot = OriginalOrderCursor.HotSpot;
        }
        if (_flagCursor && CursorFamily == OriginalScrollRules.Arrow) CursorFamily = OriginalOrderCursor.Select;
        if (CursorFamily == OriginalScrollRules.Arrow && MapScreenRect.HasPoint(GetViewport().GetMousePosition()) && CursorHint?.Invoke() is { } hint) { CursorFamily = hint; CursorHotSpot = OriginalOrderCursor.HotSpot; }
        if (MessagesShown && Messages!.Cursor != 0) { CursorFamily = ((ushort)Messages.Cursor, (ushort)(Messages.Cursor >> 16)); CursorHotSpot = 0; }   // E5AB over a line: [1946], [1965] = 0
        if (InventoryWindow is { } inventory && inventory.Cursor != 0)   // E5AB over a row, 55E0 / 5679 over the map: [1946] = the frames, [1965] = the hot spot
        {
            CursorFamily = ((ushort)inventory.Cursor, (ushort)(inventory.Cursor >> 16));
            CursorHotSpot = BinaryPrimitives.ReadUInt16LittleEndian(inventory.Ds.AsSpan(0x1965));
        }
        if (GlideScroll) Glide(new Vector2(step.Dx, step.Dy) * 32, delta);
        else if (step.Dx != 0 || step.Dy != 0) { Camera.Position += new Vector2(step.Dx, step.Dy) * 32; ClampCamera(); }
        // Port convenience (requested): WASD scrolls smoothly in addition to the original arrow keys.
        var wasd = Vector2.Zero;
        if (keys && LetterScrolling)
        {
            if (Input.IsPhysicalKeyPressed(Key.A)) wasd.X--;
            if (Input.IsPhysicalKeyPressed(Key.D)) wasd.X++;
            if (Input.IsPhysicalKeyPressed(Key.W)) wasd.Y--;
            if (Input.IsPhysicalKeyPressed(Key.S)) wasd.Y++;
        }
        if (wasd != Vector2.Zero) { Camera.Position += wasd.Normalized() * (float)delta * WasdSpeed / Camera.Zoom.X * HudScale; ClampCamera(); }
    }
    /// <summary>The steps of 32 px of the scroll are spread over the frames. Off in the port: the original moves the map by whole cells.</summary>
    public bool GlideScroll { get; set; }
    private Vector2 _glide;
    private void Glide(Vector2 step, double delta)
    {
        _glide += step; if (_glide == Vector2.Zero) return;
        var part = _glide.LengthSquared() < .25f ? _glide : _glide * (float)Math.Min(1, delta * 14); var before = Camera.Position + part; Camera.Position = before; ClampCamera(); _glide -= part;
        if (Camera.Position.X != before.X) _glide.X = 0; if (Camera.Position.Y != before.Y) _glide.Y = 0;   // the edge of the map
    }
    /// <summary>Pointer scrolling at the screen edge (can be turned off for tests).</summary>
    public bool EdgeScrolling { get; set; } = true;
    /// <summary>The exit to the menu (states 2, 3, FFh): 3C61 first darkens the screen (also before the next map, state 1).</summary>
    public void ExitMission() { Checkpoint(); FadeOut(() => GetTree().ChangeSceneToFile("res://scenes/menus.tscn")); }   // 32E0: FEC6 on the way out

    private CanvasLayer? _fadeLayer; private ColorRect? _fade; private double _fadeTime; private System.Action? _afterFade;
    /// <summary>The refresh of the 640×480 mode that 3C61 waits for (port 3DAh bit 3, once per step); 60 Hz assumed.</summary>
    public const double RetraceHz = 60;
    public bool Fading => _fade != null;
    /// <summary>The steps of 3C61 done so far (0..64).</summary>
    public int FadeStep => _fade == null ? 0 : System.Math.Min(64, (int)(_fadeTime * RetraceHz));
    /// <summary>3C61 (<see cref="OriginalScreenExit.Fade"/>): 64 steps, one per vertical retrace, each lowering every six-bit DAC component by 1 (not below 0); the game loop waits meanwhile.
    /// The port subtracts step/63 from every channel over the frame (subtractive blending), which is the same on the six-bit values. Then 15501 writes the <paramref name="messages"/> one under the other on the screen 14CFA has cleared, and <paramref name="then"/> runs.</summary>
    public void FadeOut(System.Action then, params byte[] messages)
    {
        if (_fade != null) return;
        _fadeLines.Clear(); foreach (byte code in messages) if (LoadingMessage(code) is { } line) _fadeLines.Enqueue(line); _messageFrames = 0;
        _fadeLayer = new CanvasLayer { Layer = 100 }; AddChild(_fadeLayer);
        _fade = new ColorRect { Color = Colors.Black, MouseFilter = Control.MouseFilterEnum.Ignore, Material = new CanvasItemMaterial { BlendMode = CanvasItemMaterial.BlendModeEnum.Sub } };
        _fade.SetAnchorsPreset(Control.LayoutPreset.FullRect); _fadeLayer.AddChild(_fade);
        _fadeTime = 0; _afterFade = then;
    }
    private bool StepFade(double delta)
    {
        if (_fade == null) return false;
        _fadeTime += delta;
        if (FadeStep < 64) { float v = FadeStep / 63f; _fade.Color = new Color(v, v, v, 1); return true; }
        if (_fadeLines.Count > 0 && _messageFrames is 0 or 3)
        {
            // 15501: on the screen cleared by 14CFA (the palette back), 1553E moves the rows 272..479 up by 16 and 6C66 writes the message at (0, 1D0h) in the font [19EE] (FONT_01.FNT).
            if (_messageFrames == 0) { _fade.Material = null; _fade.Color = Colors.Black; MessageShown = ""; StopAmbient(); }   // 14201 after the first message (327D)
            foreach (var above in _fadeLayer!.GetChildren().OfType<Node2D>()) above.Position -= new Vector2(0, 16) * HudScale;
            var text = new Node2D { Position = HudOrigin, Scale = Vector2.One * HudScale }; _fadeLayer.AddChild(text);
            var font = OriginalFont.Load(InterfaceData.Load(), "FONT_01.FNT"); string message = _fadeLines.Dequeue();
            text.Draw += () => font.Draw(text, new Vector2(0, 0x1d0), message);
            text.QueueRedraw(); MessageShown += (MessageShown == "" ? "" : "\n") + message; _messageFrames = 1; return true;
        }
        if (_messageFrames is > 0 and < 3) { _messageFrames++; return true; }   // let the message reach the screen before the next map loads
        var after = _afterFade; _afterFade = null; _messageFrames = 0;
        _fadeLayer!.QueueFree(); _fadeLayer = null; _fade = null;   // 3C61 ends by restoring the palette ([686]) over the cleared screen (14CFA)
        after?.Invoke();
        return true;
    }
    private readonly Queue<string> _fadeLines = []; private int _messageFrames;
    /// <summary>The messages written by 15501 after the last fade, a line each (tests).</summary>
    public string MessageShown { get; private set; } = "";
    /// <summary>15501(AL): when [908D] ≠ 0 (1 in the data of the EXE; 0 only without MESSAGES.TXT or for the slot of a hot seat, FF43) the message AL of MESSAGES.TXT.</summary>
    public static string? LoadingMessage(byte code) => OriginalMessageCatalog.Load().Find(code)?.Text;
    /// <summary>Colours of the sides: the player green, the red settlement red, the observed rival blue.</summary>
    public static Color TeamColor(int team) => new(team switch { 0 => "63e3bd", 2 => "6fa8f5", _ => "f37769" });
    /// <summary>Milliseconds spent in <see cref="_Process"/> (world steps included) and <see cref="_Draw"/>, summed over frames (profiling).</summary>
    public double ProcessMs, DrawMs, StepsMs, ProcessMaxMs; public int ProfiledFrames;
    public override void _Process(double delta)
    {
        if (StepFade(delta)) return;
        long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
        ProcessBody(delta);
        double ms = (System.Diagnostics.Stopwatch.GetTimestamp() - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency; ProcessMs += ms; ProcessMaxMs = Math.Max(ProcessMaxMs, ms); ProfiledFrames++;
    }
    private void ProcessBody(double delta)
    {
        if (!_ready) return;
        _noticeLeft = Math.Max(0, _noticeLeft - delta);
        Layout();
        if (CampaignMapOpen) return;   // 199B9 is a loop of its own: 319F, the step of the world, does not run while the map is shown
        if (Battle.Paused) { RefreshTestLine(); RefreshUi(); RedrawWorld(); _markers.QueueRedraw(); Hud.QueueRedraw(); return; }
        long before = Battle.UpdatesRun; uint time = Battle.MessageTime; int updates = RunClock(delta * Speed); if (updates > 0) Battle.Advance(updates / Battle.Rules.TicksPerSecond);   // Speed: the debug multiplier of the port (×1/×2/×4)
        ApplyLostLeaders(); SendHeroHome(); ApplyViewRequest();
        Campaign.Count((int)(Battle.UpdatesRun - before));
        if (Battle.LoopState != 3) { if (Campaign.State == 3) Campaign.State = 0; }   // a campaign «won» by the regions in an older build goes on
        else if (Campaign.State != 3) { Campaign.State = 3; CampaignWon(); }   // the exit of map 10 (ARMY__00 24): FS:1A3 has set [1EC6] = 3, the loop writes the record 66h (FA79) and leaves
        if (Battle.MessageTime >> 12 != time >> 12) { RecordMission(); Checkpoint(); }   // 9D39, the end of the loop; ADAPTER: after the updates of the frame, and [1CA9] starts from 0 on every new map
        if (Battle.HasPlayer && !_leaderRecorded && Battle.Outcome.StartsWith("Поражение"))
        {
            // The test mode keeps the leader in the campaign file and stays on the map: the autosave (F8) or a save (F9) goes on from there.
            if (Battle.Rules.TestMode) { _leaderRecorded = true; Battle.Log("Предводитель погиб: F8 — загрузить автосохранение, F9 — сохранение."); }
            else if (ReturnFromDeath()) return;
            else { CampaignLeaderLost(); LeaveForDefeat(); }
        }
        if (Battle.Rules.TestMode && Battle.Outcome == "" && Battle.Hero.Alive && Battle.Elapsed - _lastAutoSave >= AutoSaveSeconds) AutoSave();
        if (Battle.TakeLeaderExit()) CheckBorderCrossing(); PlaySounds(); UpdateAmbient();
        if (_placesOf != Battle) { _selectedPlaces.Clear(); _placesOf = Battle; }
        DropMoved(Selection, _selectedPlaces, Battle);
        Selection.RemoveWhere(id => Battle.Find(id) == null); _squadUnits.RemoveWhere(id => Battle.Find(id) == null);
        DropHiddenSelection(); ScrollMap(delta);
        // While a building is being placed the castle also shows slot 4 «Построить» (bit 4), as on the screenshot: 634B has put the building into +22 (the port keeps it out of the record). With orders in +22 the script shows it (WRK 1F5).
        if (Battle.PlayerCastle.Alive && Battle.PlayerCastle.Record[0x22] == 0xff) Battle.PlayerCastle.Record[0x0f] = (byte)(PlacingBuilding && !PlacingLeader ? Battle.PlayerCastle.Record[0x0f] | 0x10 : Battle.PlayerCastle.Record[0x0f] & ~0x10);
        if (!FastDraw || _ui.Visible) _hover = (int)(Pick(GetGlobalMousePosition())?.Id ?? 0);   // G195
        RefreshTestLine(); RefreshUi(); RedrawWorld(); if (!FastDraw || _ui.Visible) _markers.QueueRedraw(); Hud.QueueRedraw();   // G195
    }
    private bool OrderMove(Vector2I cell) => SelectedSquad is not 0 and var squad ? Battle.SquadMove(squad, cell) : Battle.Move(Selection, cell) > 0;
    private bool OrderAttack(SkirmishActor target) => SelectedSquad is not 0 and var squad ? Battle.SquadAttack(squad, target.Id) : Battle.Attack(Selection, target.Id);
    /// <summary>50F4 / 53D3: a squad of workers gets the state 9 (1F62B) or 10 (1F71A). ADAPTER: a squad with other units too: only its workers go, each by itself (the original has no such button for it: B72D leaves the buttons all have).</summary>
    private bool OrderTimber(Vector2I cell) => WorkerSquad is not 0 and var squad && !Battle.Bush(cell) ? Battle.SquadTimber(squad, cell) : Each(() => Battle.GatherTimber(Selection, cell) > 0);
    private bool OrderMine(SkirmishActor mine) => WorkerSquad is not 0 and var squad ? Battle.SquadMine(squad, mine.Id) : Each(() => Battle.WorkMine(Selection, mine.Id));
    /// <summary>ADAPTER of the right button: 1F653 sends only idle workers (206D5: +14 = 1, or +14 = +15 = 0), so a squad that is felling would go on with the trees; the click gives it «Стоять» (B8A2) before the mine. The button of the panel (53D3) gives the bare order, as the original.</summary>
    private bool StopAndMine(SkirmishActor mine) { if (WorkerSquad != 0) Battle.Stop(Selection); return OrderMine(mine); }
    /// <summary>52A6 by the right button: the squad (1FB9C) or every selected unit.</summary>
    private bool OrderCapture(SkirmishActor target)
    {
        if (SelectedSquad is not 0 and var squad) return Battle.SquadCapture(squad, target.Id);
        bool any = false; foreach (var unit in Selection.Order().Select(Battle.Find).OfType<SkirmishActor>()) any |= Battle.OrderCapture(unit, target.Id);
        return any;
    }
    /// <summary>[197A + 0Ch·slot], [+4]: the button of the panel is there and has the mode (4C46 reads the slots 1..4).</summary>
    private bool HasButton(int slot, int mode) => Hud.Commands()[slot] is { Present: true } button && button.Mode == mode;
    private byte WorkerSquad => SelectedSquad is not 0 and var squad && Battle.SquadMembers(squad).All(a => a.Worker) ? squad : (byte)0;
    /// <summary>ADAPTER: an order the port gives to every selected unit by itself (items, the workers of a mixed squad).</summary>
    private bool Each(Func<bool> order) { if (SelectedSquad is not 0 and var squad) Battle.SquadIdle(squad); return order(); }
    public void IssueOrder(Vector2 point)
    {
        if (Battle.Paused || Battle.Outcome != "") return;
        if (Selection.Count == 0) { Battle.Log("Сначала выделите отряды: рамкой или Ctrl+A."); return; }
        var target = Pick(point); int mode = 1;
        var cell = new Vector2I((int)MathF.Floor(point.X / 32), (int)MathF.Floor(point.Y / 32));
        // 4CC2..4D3B: the buttons the selection has decide, first the mine (the slot 4, mode 8), then «Захватить» (the slot 3, mode 6), then «Атаковать».
        // ADAPTER: a mixed squad sends its workers into a mine of the player's own (the original has no common button for it).
        if (target != null && Skirmish.IsMine(target) && (HasButton(4, 8) || target.Team == 0 && Selection.Any(id => Battle.Find(id)?.Worker == true)) && StopAndMine(target)) InterfaceSound(OrderSound);   // 543E
        else if (target != null && (Battle.PlayerObjectClass(target) & 0x10) != 0 && HasButton(3, 6)) { bool taken = OrderCapture(target); if (taken || (Battle.PlayerObjectClass(target) & 3) != 2) InterfaceSound(OrderSound); if (!taken) return; }   // 4CF2 → 52A6: a building of a peaceful neighbour (class 12h) is no target, and no blow follows
        else if (target != null && Battle.Attackable(target)) { bool struck = OrderAttack(target); mode = 2; if (struck || HasButton(2, 2)) InterfaceSound(OrderSound); }   // 4EF4 comes before the question about the war 4F04
        else if (target != null && Selection.All(id => Battle.Find(id) is { Worker: true } unit && !Battle.CanFell(unit))) return;   // 4CF2..4D2E → 4B02: the carriers have neither «Захватить» nor «Атаковать», a click on an object is no order for them
        else if (target == null && Battle.Fellable(cell) && Selection.Any(id => Battle.Find(id) is { } unit && Battle.CanFell(unit))) { OrderTimber(cell); InterfaceSound(OrderSound); mode = 4; }   // 4C5F..4C95: the class of the tile is 1 (D101) and the slot 3 has the mode 4
        else { bool went = OrderMove(cell); if (went || HasButton(1, 1)) InterfaceSound(OrderSound); }   // 4DA1: the click is confirmed whatever comes of the walk; without the button «Идти» 4CA2 gives nothing
        _orderMark = point; _markUntil = Battle.Elapsed + 2; OrderNoted?.Invoke(point, mode);
    }
    public override void _Input(InputEvent e)
    {
        if (!_ready || CampaignMapOpen) return;
        if (Battle.Paused)
        {
            if (e is InputEventMouseMotion motion && DisplayServer.GetName() != "headless"
                && GetViewportRect().HasPoint(motion.Position) && motion.Position.DistanceSquaredTo(_pausePointer) > 1)
                Input.WarpMouse(_pausePointer);
            return;
        }
        // Release a drag even when the pointer finishes over a UI control.
        if (e is InputEventMouseButton { ButtonIndex: MouseButton.Middle, Pressed: false }) _pan = false;
        if (_flagDown != null && e is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: false } up) { _flagDown = null; ClickFlag(WorldAt(up.Position)); }
        if (_drag && e is InputEventMouseButton { ButtonIndex: MouseButton.Left, Pressed: false } button)
        {
            _dragEnd = WorldAt(ClampToMap(button.Position)); bool also = Input.IsKeyPressed(Key.Shift);
            if (_dragStart.DistanceTo(_dragEnd) * Camera.Zoom.X < 6)
            {
                // A click on an empty place keeps the selection (4AC8). An enemy or foreign object can be selected alone, to look at it; orders ignore it.
                if (Pick(_dragEnd) is { } actor)
                { if (also && actor.Team == 0 && !actor.Structure) SelectAlso([actor.Id], true); else { SelectOne(actor.Id); InterfaceSound(SelectSound); } }   // 4AE9..4AFD: a unit or a building, also the one selected already
            }
            else if (also)
            {
                var box = new Rect2(_dragStart, _dragEnd - _dragStart).Abs();
                SelectAlso(Battle.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && box.HasPoint(a.Position)).Select(a => a.Id), false);
            }
            else SelectBox(_dragStart, _dragEnd);
            _drag = false; RefreshUi();
        }
    }
    public override void _UnhandledInput(InputEvent e)
    {
        if (!_ready) return;
        if (CampaignMapOpen) { CampaignMapInput(e); return; }
        if (e is InputEventKey { Echo: false } held && (held.PhysicalKeycode is Key.KpSubtract or Key.KpAdd || (held.PhysicalKeycode == Key.Escape && (LabDialog != null || InventoryActive || ManuscriptOpen || Messages is { Open: true } || HeldKey == 1))))
        {
            ushort scan = held.PhysicalKeycode switch { Key.KpAdd => 0x4e, Key.KpSubtract => 0x4a, _ => 1 };   // 40EE: a press puts the scan code into [1C35], its release clears it
            if (held.Pressed) HeldKey = scan; else if (HeldKey == scan) HeldKey = 0;
            return;
        }
        if (Battle.Paused)
        {
            if (e is InputEventKey { Pressed: true, Echo: false } resume && resume.PhysicalKeycode is Key.Escape or Key.Space) TogglePause();
            return;
        }
        if (e is InputEventKey { Pressed: true, Echo: false } key)
        {
            if (!key.CtrlPressed && !key.AltPressed && !key.MetaPressed && !key.ShiftPressed && Hud.Hotkey(key.PhysicalKeycode)) return;
            if (key.CtrlPressed && key.PhysicalKeycode == Key.A) SelectArmy();
            else switch (key.PhysicalKeycode)
            {
                case Key.Enter or Key.End or Key.Home or Key.F or Key.T or Key.C when ManuscriptOpen: break;   // 49EC: the keys of the map (39h, 1Ch) are read only while L3[0] = 0
                case Key.Space: TogglePause(); break;
                case Key.Enter: { var view = VisibleWorld(); SelectBox(view.Position, view.End - Vector2.One); break; }   // 4A2C: Enter boxes the whole view
                case Key.F or Key.End: ShowHero(); break;
                case Key.T: FocusObjective(); break;
                case Key.C: SelectCastle(); break;
                case Key.Home: SelectCastle(); break;
                case Key.F5: if (!RefuseLost()) SaveGame(); break;
                case Key.F9: LoadGame(); break;
                case Key.F2: if (Battle.Rules.TestMode) TestNextMap(); else SaveBackup(); break;   // 9D72
                case Key.F3: LoadBackup(); break;   // 9D81
                case Key.F8: if (LoadGame(AutoSavePath)) Notice("Автосохранение загружено."); break;
                case Key.Tab or Key.M: if (!WindowOverMap) ToggleCampaignMap(); break;   // 9D4A: Tab; M is the key of the port
                case Key.X: Battle.Stop(Selection); break;
                case Key.Escape:
                    if (PendingOrder != 0) PendingOrder = 0;
                    else if (PlacingBridge) { PlacingBridge = false; _bridgeStart = null; RefreshUi(); }
                    else if (PlacingBuilding) { PlacingMill = false; PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = false; }
                    else if (Hud.MenuOpen) Hud.MenuOpen = false;
                    else if (BuildMenuVisible) BuildMenuOpen = false;   // 53A8: the key 1 (Esc)
                    else Selection.Clear();
                    break;
                case Key.F10: if (Battle.Rules.TestMode) GetTree().ChangeSceneToFile("res://scenes/main.tscn"); else SaveBySlotKey(); break;
                case Key.F1: _ui.Visible = !_ui.Visible; break;
                case Key.F4: ShowFog = !ShowFog; _smallMapUpdate = -1; RedrawWorld(); Hud.QueueRedraw(); break;
            }
        }
        if (e is InputEventMouseButton button)
        {
            if (button.ButtonIndex == MouseButton.Middle) _pan = button.Pressed && MapScreenRect.HasPoint(button.Position);
            if (!button.Pressed) return;
            if (button.ButtonIndex is MouseButton.Left or MouseButton.Right && Hud.Click(ToHud(button.Position), button.ButtonIndex)) return;
            if (!MapScreenRect.HasPoint(button.Position)) return;
            if (button.ButtonIndex == MouseButton.Right && PendingOrder != 0) { PendingOrder = 0; return; }
            if (PlacingBridge && button.ButtonIndex == MouseButton.Right) { if (_bridgeStart != null) _bridgeStart = null; else PlacingBridge = false; RefreshUi(); return; }
            if (PlacingBridge && button.ButtonIndex == MouseButton.Left)
            {
                var spot = GetViewport().GetCanvasTransform().AffineInverse() * button.Position;
                var at = new Vector2I((int)MathF.Floor(spot.X / 32), (int)MathF.Floor(spot.Y / 32));
                if (_bridgeStart is not { } first) _bridgeStart = at;
                else if (Battle.BridgeCells(first, at).All(Explored) && Battle.BuildBridge(first, at) > 0)   // AEE0: one refused place refuses the line
                { PlacingBridge = false; _bridgeStart = null; InterfaceSound(SiteSound); }   // 5084..50C4: the second point of a line (5058..5082: the first one is silent), then 4938 ends the tool
                RefreshUi(); return;
            }
            if (PlacingBuilding && button.ButtonIndex == MouseButton.Right) { PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = false; RefreshUi(); return; }
            if (PlacingBuilding && button.ButtonIndex == MouseButton.Left)
            {
                var point = GetViewport().GetCanvasTransform().AffineInverse() * button.Position;
                var cell = new Vector2I((int)MathF.Floor(point.X / 32), (int)MathF.Floor(point.Y / 32));
                if (PlacingLeader)
                {
                    // 520B: a valid place ([27F4]) and the click write the unit's +32/+33 and the request of its slot (4 of the leader, 5 of the worker); 4938 ends the mode.
                    if (Battle.Find(_placingLeader) is not { Alive: true } leader) PlacingLeader = false;
                    else if (leader.Hero ? Battle.OrderLeaderBuild(leader, cell) : Battle.OrderDig(leader, cell)) { PlacingLeader = false; _orderMark = point; _markUntil = Battle.Elapsed + 2; }
                    RefreshUi(); return;
                }
                if (!Explored(cell)) return;   // AFA6: nothing is built where the player has not been
                if (_moving != 0 && PlacingFactory && MovingBuilding == null) { EndPlacement(); return; }   // it has fallen meanwhile
                var mill = MovingBuilding is { } house ? Battle.MoveBuilding(house, cell) : PlacingFarm ? Battle.BuildFarm(cell) : PlacingSmithy ? Battle.BuildSmithy(cell) : PlacingFactory ? _placingIndex == 13 && PlacingTower != TowerKind.Plain ? Battle.BuildTower(PlacingTower, cell) : Battle.BuildIndex(_placingIndex, cell) : PlacingBarracks ? Battle.BuildBarracks(cell) : PlacingMine ? Battle.BuildMine(cell) : Battle.BuildMill(cell);
                // The original keeps the castle selected and brings its list back after placing (5580 → 538D).
                if (mill != null) InterfaceSound(SiteSound);   // 5084
                if (mill != null) { PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = false; if (!BuildMenuVisible) { Selection.Clear(); Selection.Add(mill.Id); } }
                RefreshUi(); return;
            }
            if (button.ButtonIndex == MouseButton.Right && BuildMenuVisible) { BuildMenuOpen = false; RefreshUi(); return; }   // 53A8: the right button closes the list and orders nothing
            if (button.ButtonIndex is MouseButton.WheelUp or MouseButton.WheelDown)
            {
                // Port convenience (requested): zoom around the pointer; the original had a fixed scale.
                var before = GetGlobalMousePosition();
                float factor = Mathf.Clamp(Camera.Zoom.X / HudScale * (button.ButtonIndex == MouseButton.WheelUp ? 1.15f : 1 / 1.15f), MinZoom, MaxZoom);
                Camera.Zoom = Vector2.One * HudScale * factor; Camera.ForceUpdateScroll();
                Camera.Position += before - GetGlobalMousePosition(); ClampCamera(); return;
            }
            if (button.ButtonIndex == MouseButton.Left && PendingOrder != 0)
                ApplyPanelOrder(GetViewport().GetCanvasTransform().AffineInverse() * button.Position);
            else if (button.ButtonIndex == MouseButton.Left && !Battle.Paused && Battle.Outcome == "")
            { if (!PressFlag(WorldAt(button.Position))) { _drag = true; _dragStart = _dragEnd = WorldAt(button.Position); } }
            else if (button.ButtonIndex == MouseButton.Right) IssueOrder(GetViewport().GetCanvasTransform().AffineInverse() * button.Position);
        }
        else if (e is InputEventMouseMotion motion)
        {
            if (_pan) { Camera.Position -= motion.Relative / Camera.Zoom; ClampCamera(); }
        }
    }
    private Vector2 WorldAt(Vector2 screen) => GetViewport().GetCanvasTransform().AffineInverse() * screen;
    private Vector2 ClampToMap(Vector2 point) { var r = MapScreenRect; return point.Clamp(r.Position, r.End); }
    public override void _Draw()
    {
        long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
        DrawBody();
        DrawMs += (System.Diagnostics.Stopwatch.GetTimestamp() - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
    }
    private void DrawBody()
    {
        if (!_ready) return;
        if (FastDraw) { DrawBodyFast(); return; } else ClearFastTerrain();   // G195
        var half = GetViewportRect().Size / Camera.Zoom / 2;
        var first = (Vector2I)((Camera.Position - half) / 32).Floor();
        Battle.ViewCorner = first;
        var last = (Vector2I)((Camera.Position + half) / 32).Ceil();
        for (int y = Math.Max(0, first.Y); y < Math.Min(Battle.Map.Height, last.Y); y++)
        for (int x = Math.Max(0, first.X); x < Math.Min(Battle.Map.Width, last.X); x++)
        {
            int tile = (int)(Battle.Map.Cells[y * Battle.Map.Width + x] & 65535);
            if (Pictures?.Tile(this, tile, new Vector2(x * 32, y * 32)) != true) DrawTextureRectRegion(_terrain, new Rect2(x * 32, y * 32, 32, 32), new Rect2(tile % 32 * 32, tile / 32 * 32, 32, 32));
        }
        foreach (var record in Battle.Sparks)
            if (_frames.TryGetValue(("ARMY__00.EFF", record[0], BinaryPrimitives.ReadUInt16LittleEndian(record.AsSpan(3))), out var spark))
                DrawFrame(spark, OriginalEffectAnchor(record, spark.Width, spark.Height));
        if (Battle.PoolEffects(2, 0x1a, 7) is { Count: > 0 } clouds)   // the dust of a dropped cargo (ARMY__02 type 1Ah, 62x62) and the dust at the sides of a finished gate (type 7, 7x70, frame 663h) in the effect pool
            foreach (var cloud in clouds)
                if (_frames.TryGetValue(("ARMY__02.EFF", cloud[0], BinaryPrimitives.ReadUInt16LittleEndian(cloud.AsSpan(3))), out var dustFrame))
                    DrawFrame(dustFrame, OriginalEffectAnchor(cloud, dustFrame.Width, dustFrame.Height));
        foreach (var pit in Battle.Pits)
        {
            var spot = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(pit.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(pit.AsSpan(8)));
            if (_frames.TryGetValue(("ARMY__03.DAT", 12, BinaryPrimitives.ReadUInt16LittleEndian(pit.AsSpan(1))), out var pitFrame))
                DrawFrame(pitFrame, spot - new Vector2(pitFrame.Width >> 1, (pitFrame.Height >> 1) + pit[0x0c]));
        }
        foreach (var actor in Battle.Actors.Where(a => (a.Alive || a.Collapsing) && a.Index02 == 7 || Skirmish.IsWorkerPit(a))) DrawActor(actor);   // the bridges and the pits (plane 0) lie under everything that walks
        if (RuinsUnder) DrawRuins();
        GroundDrawn?.Invoke();   // NOT the original: the marks of the remake on the ground (null in the port)
        // 1D616: the footprints of the walkers (ARMY__00 types 1, 10h, 17h; DAT+A2 of the template) go through 1D301 into the same list as the objects, sorted by Y and then X (1D1D0),
        // and 1D3A4 draws each at x − width / 2, y − height / 2 − the lift +11h (OriginalFootsteps.Anchor, the arithmetic of the verified OriginalFootsteps.Project without the camera).
        var layer = new List<(float Y, float X, SkirmishActor? Actor, byte[]? Print)>();
        // 1D227 skips the templates with 80000h in DAT+40 (docs/sprite-renderer.md): the wolves and the bear, the talking object, the generators, the switches, the rockfalls.
        foreach (var actor in DrawnObjects) layer.Add((actor.Position.Y, actor.Position.X, actor, null));
        foreach (var picture in Battle.DeathPictures.Where(r => (Battle.Fx.Types.Of(r[1], r[0]).Mode & 4) == 0)) layer.Add((BinaryPrimitives.ReadUInt32LittleEndian(picture.AsSpan(0xc)), BinaryPrimitives.ReadUInt32LittleEndian(picture.AsSpan(7)), null, picture));
        foreach (var print in Battle.PoolEffects(0, 1, 0x10, 0x17) ?? []) layer.Add((BinaryPrimitives.ReadUInt32LittleEndian(print.AsSpan(0xc)), BinaryPrimitives.ReadUInt32LittleEndian(print.AsSpan(7)), null, print));
        foreach (var (_, _, actor, print) in layer.OrderBy(e => e.Y).ThenBy(e => e.X))
        {
            if (actor != null) { Shift(actor); DrawActor(actor); Shift(null); continue; }
            if (print![0] is not (1 or 0x10 or 0x17) || print[1] != 0) { DrawDeathPicture(print); continue; }
            if (OriginalFootsteps.Anchor(print, Battle.Fx.Types) is { } at && _frames.TryGetValue(("ARMY__00.EFF", print![0], BinaryPrimitives.ReadUInt16LittleEndian(print.AsSpan(3))), out var footFrame))
                DrawFrame(footFrame, new Vector2(at.X, at.Y));
        }
        // 1D53F: after the sorted list, the effects whose type has the mode bit 4 are drawn over it (C55: the flags of finished buildings and their sparks, ARMY__02 types 1Ch/1Dh and ARMY__01 types 1Dh/1Eh, mode 6).
        foreach (var flag in (Battle.PoolEffects(2, 0x1c, 0x1d) ?? []).Concat(Battle.PoolEffects(1, 0x1d, 0x1e) ?? [])) DrawFlag(flag);
        var producer = Selection.Count == 1 && Battle.Find(Selection.Single()) is { } barracks && Skirmish.IsBarracks(barracks) && barracks.Team == 0
            ? barracks : Selection.Contains(Battle.PlayerCastle.Id) ? Battle.PlayerCastle : null;
        if (_ui.Visible && !PlacingBuilding && producer is { Alive: true })
        {
            var template = producer == Battle.PlayerCastle ? Battle.RecruitmentTemplate ?? Battle.WorkerTemplate : Battle.MilitiaTemplate;
            var exit = Battle.RecruitExit(producer, template);
            var point = new Vector2(exit.X, exit.Y); var color = new Color(producer == Battle.PlayerCastle ? Battle.RecruitmentBlocked ? "ef8272" : "e7cd82" : Battle.BarracksRecruitmentBlocked(producer) ? "ef8272" : "e7cd82");
            DrawArc(point, 10, 0, Mathf.Tau, 24, color, 2);
            DrawString(ThemeDB.FallbackFont, point + new Vector2(-22, 22), "Выход", HorizontalAlignment.Left, -1, 12, color);
        }
        if (_ui.Visible && !PlacingBuilding && Selection.Any(id => Battle.Find(id)?.Worker == true))
        {
            var point = GetGlobalMousePosition(); var cell = new Vector2I((int)MathF.Floor(point.X / 32), (int)MathF.Floor(point.Y / 32));
            if (Battle.Fellable(cell))
            {
                DrawRect(new Rect2((Vector2)(cell * 32), Vector2.One * 32), new Color("a0dfa0"), false, 2);
                DrawString(ThemeDB.FallbackFont, (Vector2)(cell * 32) - new Vector2(0, 4), Battle.Bush(cell) ? "Кусты · ПКМ — расчистить" : "Лес · ПКМ — рубить", HorizontalAlignment.Left, -1, 12, new Color("d9e8b5"));
            }
        }
        if (PlacingBridge)
        {
            var mouse = GetGlobalMousePosition(); var at = new Vector2I((int)MathF.Floor(mouse.X / 32), (int)MathF.Floor(mouse.Y / 32));
            var line = Battle.BridgeCells(_bridgeStart ?? at, at);
            bool affordable = !Battle.Paused && Battle.CanAffordBridge(line.Count);
            var c = affordable ? new Color(40 / 255f, 28 / 255f, 223 / 255f) : new Color(200 / 255f, 30 / 255f, 30 / 255f);
            var segment = Battle.LineTemplate.Construction; var halfFoot = new Vector2I(segment.FootprintWidth / 2, segment.FootprintHeight / 2);
            foreach (var cell in line)
            {
                var cc = Battle.Inside(cell) && Explored(cell) && Battle.BridgeCellFree(cell) ? c : new Color(200 / 255f, 30 / 255f, 30 / 255f);
                var r = new Rect2((Vector2)((cell - halfFoot) * 32), new Vector2(segment.FootprintWidth * 32, segment.FootprintHeight * 32)); DrawRect(r, new Color(cc, .25f)); DrawRect(r.Grow(-1), cc, false, 1);
            }
            if (_bridgeStart != null) DrawString(ThemeDB.FallbackFont, (Vector2)((line[^1] - halfFoot) * 32) + new Vector2(0, -5), $"Секций: {line.Count}", HorizontalAlignment.Left, -1, 12, c.Lightened(.5f));
        }
        if (PlacingBuilding)
        {
            var point = GetGlobalMousePosition(); var cell = new Vector2I((int)MathF.Floor(point.X / 32), (int)MathF.Floor(point.Y / 32));
            var parameters = (PlacingTemplate ?? Battle.MillTemplate).Construction;
            var rect = new Rect2((Vector2)((cell - new Vector2I(parameters.FootprintWidth / 2, parameters.FootprintHeight / 2)) * 32), new Vector2(parameters.FootprintWidth * 32, parameters.FootprintHeight * 32));
            bool clear = PlacementClear(cell);
            if (_ui.Visible) { var color = clear ? new Color("8de5b8") : new Color("ef8272"); DrawRect(rect, new Color(color, .2f)); DrawRect(rect, color, false, 2); }
            else
            {
                // Original placement outline: 1-px blue (40,28,223) with cut corners; the colour of a refused place is an assumption.
                var c = clear ? new Color(40 / 255f, 28 / 255f, 223 / 255f) : new Color(200 / 255f, 30 / 255f, 30 / 255f);
                var r = rect.Grow(-1);
                DrawRect(new Rect2(r.Position.X + 3, r.Position.Y, r.Size.X - 6, 1), c); DrawRect(new Rect2(r.Position.X + 3, r.End.Y - 1, r.Size.X - 6, 1), c);
                DrawRect(new Rect2(r.Position.X, r.Position.Y + 3, 1, r.Size.Y - 6), c); DrawRect(new Rect2(r.End.X - 1, r.Position.Y + 3, 1, r.Size.Y - 6), c);
                foreach (var (cx, cy, dx, dy) in new[] { (r.Position.X, r.Position.Y, 1, 1), (r.End.X - 1, r.Position.Y, -1, 1), (r.Position.X, r.End.Y - 1, 1, -1), (r.End.X - 1, r.End.Y - 1, -1, -1) })
                { DrawRect(new Rect2(cx + dx, cy + dy * 2, 1, 1), c); DrawRect(new Rect2(cx + dx * 2, cy + dy, 1, 1), c); }
            }
            if (PlacingMine && cell.X >= 0 && cell.Y >= 0 && cell.X < Battle.Map.Width && cell.Y < Battle.Map.Height)
            {
                var deposit = Battle.MineDepositAt(cell);
                DrawString(ThemeDB.FallbackFont, rect.Position - new Vector2(0, 5), $"Руда: {deposit.Count} клеток · тип {deposit.Type}",
                    HorizontalAlignment.Left, -1, 12, deposit.Count > 0 ? new Color("e7cd82") : new Color("ef8272"));
            }
            var entry = Battle.MillEntry(cell);
            if (PlacingMill && entry.Valid)
            {
                var pointOfEntry = new Vector2(entry.X, entry.Y);
                DrawLine(rect.GetCenter(), pointOfEntry, new Color("e7cd82"), 2);
                DrawCircle(pointOfEntry, 6, new Color("e7cd82"));
                DrawString(ThemeDB.FallbackFont, pointOfEntry + new Vector2(-24, -10), "Приём груза", HorizontalAlignment.Left, -1, 12, new Color("e7cd82"));
            }
        }
        if (!RuinsUnder) DrawRuins();
        foreach (var remains in Battle.DeathPictures.Where(r => (Battle.Fx.Types.Of(r[1], r[0]).Mode & 4) != 0 || r[0] == 1 && r[1] is 1 or 2)) DrawDeathPicture(remains);
        foreach (var arrow in Battle.Arrows)
        {
            Shift(arrow);
            // Effect record: position +7/+0C, 24.8 velocity +18/+1C, height above ground +10 (8.8).
            var at = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(arrow.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(arrow.AsSpan(0xc)) - BinaryPrimitives.ReadUInt16LittleEndian(arrow.AsSpan(0x10)) / 256f);
            var velocity = new Vector2(BinaryPrimitives.ReadInt32LittleEndian(arrow.AsSpan(0x18)), BinaryPrimitives.ReadInt32LittleEndian(arrow.AsSpan(0x1c))).Normalized();
            if (!DrawEffectSprite(2, arrow)) DrawLine(at - velocity * 9 - new Vector2(0, 16), at - new Vector2(0, 16), new Color("e8dcc0"), 2);
        }
        foreach (var stone in Battle.Stones.Concat(Battle.Dust))
        {
            if (Battle.IsPoolDrawn(stone) || (stone[0] == Skirmish.ArrowType && stone[1] == 0) || stone[0] == Skirmish.RockType || stone[1] == 3) continue; Shift(stone);   // the rocks and the remains of the jugs (army 3) are drawn below
            var at = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(stone.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(stone.AsSpan(0xc)) - BinaryPrimitives.ReadUInt16LittleEndian(stone.AsSpan(0x10)) / 256f);
            if (stone[0] is 8 or 0x0a or 0x0b or 0x0c or 0x0d or 0x0e or 0x11 or 0x12 or 0x1d && DrawEffectSprite(stone[0], stone)) { }
            else if (stone[0] is 0x13 or 0x14 or 0x15 && DrawEffectSprite(stone[0], stone)) { }   // the flames: their height 5/15/25 (+ the rise of a building) is FX[+11]
            else if (stone[0] == OriginalCatapultRules.Stone) DrawCircle(at - new Vector2(0, 16), 4, new Color("8a8178"));
            else if (stone[0] == OriginalCatapultRules.Bolt) DrawCircle(at - new Vector2(0, 16), 3, new Color("c9b38a"));
            else if (stone[0] == OriginalCatapultRules.BigExplosion) DrawCircle(at - new Vector2(0, 16), 10 + (0x12 - stone[0x17]), new Color(1f, .6f, .25f, stone[0x17] / 30f));
            else if (stone[0] == OriginalFireRules.Shot) DrawCircle(at - new Vector2(0, 16), 3, new Color("ff9a2e"));
            else if (stone[0] == OriginalFireRules.Trail) DrawCircle(at - new Vector2(0, 16), 3, new Color(.5f, .5f, .5f, stone[0x17] / 22f));
            else if (stone[0] is OriginalBurnRules.Small or OriginalBurnRules.Medium or OriginalBurnRules.Large)
                DrawCircle(at - new Vector2(0, 12), 5 + 4 * (stone[0] - OriginalBurnRules.Small), new Color(1f, .45f, .1f, .75f));
            else if (stone[0] == OriginalBurnRules.Embers) DrawCircle(at - new Vector2(0, 16), 2, new Color("ffcf5a"));
            else if (stone[0] == OriginalBurnRules.Column) DrawCircle(at - new Vector2(0, 20), 7, new Color(.35f, .35f, .35f, stone[0x17] / 28f));
            else if (SmokeCircle(stone) is { } smoke) DrawCircle(at - new Vector2(0, 16), smoke.Radius, smoke.Color);
        }
        foreach (var fragment in Battle.Fragments)   // the fragment 8DA (ARMY__00 type 9, 32×32, flying planks): the frame of the record, raised by the height +10 (8.8 px)
        {
            Shift(fragment); DrawEffectSprite(9, fragment);
        }
        foreach (var rock in Battle.Rocks)   // a rock flies: 16×16 frames of the record (+3), raised by the height +10 (8.8 px)
            if (_frames.TryGetValue(("ARMY__00.EFF", 0x18, BinaryPrimitives.ReadUInt16LittleEndian(rock.AsSpan(3))), out var rockFrame))
            {
                Shift(rock); DrawFrame(rockFrame, OriginalEffectAnchor(rock, 16, 16));
            }
        Shift(null);
        foreach (var remains in Battle.Stones.Where(r => r[0] == 7 && r[1] == 3))   // the remains of a broken jug (ARMY__03 effect 7): 32×32, the frame of the record
            if (_frames.TryGetValue(("ARMY__03.EFF", 7, BinaryPrimitives.ReadUInt16LittleEndian(remains.AsSpan(3))), out var remainsFrame))
                DrawFrame(remainsFrame, OriginalEffectAnchor(remains, 32, 32));
        foreach (var dragonFx in Battle.PoolEffects(3, 0x10, 0x11, 0x12, 0x13) ?? [])   // the dragon's fire, fall, fragments and animation (ARMY__03 effects 10h..13h): the frame of the record at 1D3A4's anchor
            if (_frames.TryGetValue(("ARMY__03.EFF", dragonFx[0], BinaryPrimitives.ReadUInt16LittleEndian(dragonFx.AsSpan(3))), out var dragonFrame))
                DrawFrame(dragonFrame, OriginalEffectAnchor(dragonFx, dragonFrame.Width, dragonFrame.Height));
        foreach (var lightning in Battle.PoolEffects(0, 0x1e, 0x1f, 0x20) ?? []) DrawEffectSprite(lightning[0], lightning);   // the red, green and yellow lightning of the inventory (13A3, 13F9, 143D): 72×72, four frames
        foreach (var flash in Battle.MageFlashes)   // the mage's discharge: ARMY__03 effect 0, 72×72, frame F0h + 4·heading + stage
            if (_frames.TryGetValue(("ARMY__03.EFF", 0, BinaryPrimitives.ReadUInt16LittleEndian(flash.AsSpan(3))), out var flashFrame))
                DrawFrame(flashFrame, OriginalEffectAnchor(flash, 72, 72));
        if (_ui.Visible)   // the line of a blow is a mark of the port for the debug panel F1: the original shows the sparks, chips and blood of its pool (9727) and nothing else
        foreach (var effect in Battle.Effects)
        {
            DrawLine(effect.From - new Vector2(0, 16), effect.To - new Vector2(0, 16), new Color(effect.Team == 0 ? "f0d88a" : "f57862"), 2);
            DrawCircle(effect.To - new Vector2(0, 16), 6, new Color(1, .6f, .2f, .5f));
        }
        foreach (uint id in _ui.Visible ? Selection : [])
        {
            var actor = Battle.Find(id); if (actor == null) continue;
            var point = actor.Position;
            foreach (var cell in actor.Route)
            { var next = new Vector2(cell.X * 32 + 16, cell.Y * 32 + 16); DrawLine(point, next, new Color(.4f, 1, .7f, .45f), 1); point = next; }
        }
    }
    /// <summary>Another set of pictures for the same frames and tiles; null in the port. A method returns false for a picture it does not have, and the original one is drawn.</summary>
    public interface IPictures
    {
        bool Frame(CanvasItem on, BattleFrame frame, Vector2 at, int colours);
        bool Tile(CanvasItem on, int tile, Vector2 at);
        bool FrameQuads(BattleFrame frame, Vector2 at, int colours, out Texture2D body, out Texture2D? cloth, out Color clothColor, out Rect2 place, out Rect2 region)   // G195
        { body = null!; cloth = null; clothColor = Colors.White; place = default; region = default; return false; }
        bool FrameQuadRids(BattleFrame frame, Vector2 at, int colours, out Rid bodyRid, out Rid clothRid, out Color clothColor, out Rect2 place, out Rect2 region)   // G195
        {
            if (FrameQuads(frame, at, colours, out var b, out var c, out clothColor, out place, out region))
            { bodyRid = b.GetRid(); clothRid = c != null ? c.GetRid() : default; return true; }
            bodyRid = default; clothRid = default; return false;
        }
        bool TileQuad(int tile, Vector2 at, out Texture2D sheet, out Rect2 place, out Rect2 region)   // G195
        { sheet = null!; place = default; region = default; return false; }
    }
    public IPictures? Pictures { get; set; }
    /// <summary>For a game with pictures of its own (docs/remake.md): frames of templates the atlas lacks. Null in the port.</summary>
    public static Func<IReadOnlyList<BattleFrame>, IEnumerable<BattleFrame>>? ExtraFrames { get; set; }
    /// <summary>NOT the original (the remake, 31.12): the pictures an object is drawn with in place of those of its template (the legends' own models); null: its own.</summary>
    public static Func<Skirmish, SkirmishActor, (string File, int Template)?>? LookOf { get; set; }
    /// <summary>NOT the original (the remake, 31.12): the same for a corpse of the pool; null: the frames of its army.</summary>
    public static Func<Skirmish, byte[], (string File, int Template)?>? CorpseLookOf { get; set; }
    /// <summary>NOT the original (the remake, 31.12): who is drawn over the trees and found there by the pointer (the Leshy); null: nobody. The rules of the battle do not ask.</summary>
    public static Func<Skirmish, SkirmishActor, bool>? OverTreesOf { get; set; }
    /// <summary>Such an object stands in the forest and the player has his bit in +20.</summary>
    public bool OverTrees(SkirmishActor actor) => OverTreesOf != null && (actor.VisibleTo & (1 << (Battle.Rules.PlayerSlot & 7))) != 0 && OverTreesOf(Battle, actor);
    /// <summary><see cref="Skirmish.HiddenFrom"/> for what the player is shown: the same but for those over the trees.</summary>
    public bool HiddenFromPlayer(SkirmishActor actor) => Battle.HiddenFrom(actor, Battle.Rules.PlayerSlot) && !OverTrees(actor);
    private (string File, int Template) DrawnAs(SkirmishActor actor) => LookOf?.Invoke(Battle, actor) ?? (actor.Source.TemplateFile, actor.Source.TemplateIndex);
    /// <summary>A frame of the atlas with its corner at <paramref name="at"/>, in the colours of the owner (−1: as in the sprite).</summary>
    private void DrawFrame(BattleFrame f, Vector2 at, int owner = -1)
    {
        int colours = owner >= 0 && f.TeamSlot >= 0 ? Battle.ColorTable((byte)owner) : -1; var place = new Rect2(at, new Vector2(f.Width, f.Height));
        if (Pictures?.Frame(this, f, at, colours) == true) return;
        if (colours >= 0 && _teamSheets.TryGetValue(colours, out var sheet)) DrawTextureRectRegion(sheet, place, new Rect2(f.TeamSlot % 64 * 64, f.TeamSlot / 64 * 64, f.Width, f.Height));
        else DrawTextureRectRegion(f.Page == 1 ? _spritesHorde : _sprites, place, new Rect2(f.X, f.Y, f.Width, f.Height));
    }
    /// <summary>A flag of a finished building or its spark (C55), as 1D53F draws an effect of mode 6: the frame +3 of ARMY__01/02.EFF (49×49 and 32×32 by the type table of the DAT)
    /// at x − width / 2, y − height / 2 − the lift +11h; the mode bit 2 recolours it by the owner +2 (1E153 with the table 97B + F5h · owner, COLOR_NN.TAB like the units).
    /// The original draws it in the layer +5 &amp; 3 of the record; the skirmish has one layer of objects. 1D53F does not look at the fog: the fog is drawn over it.</summary>
    private void DrawFlag(byte[] flag)
    {
        string file = flag[1] == 1 ? "ARMY__01.EFF" : "ARMY__02.EFF";
        if (!_frames.TryGetValue((file, flag[0], BinaryPrimitives.ReadUInt16LittleEndian(flag.AsSpan(3))), out var f)) return;
        DrawFrame(f, OriginalEffectAnchor(flag, f.Width, f.Height), flag[2]);
    }
    /// <summary>An ARMY__00 effect (arrow, stone, explosions, smoke, flames) from its original frame at 1D3A4's anchor; false when the frame is not in the atlas.</summary>
    /// <summary>The stand-in circle of the catapult's smoke (type 0Ah) whose frame is not in the atlas; null for every other effect: the footprints (types 1, 10h, 17h) lie in the same pool,
    /// are drawn as sprites with the objects, and their +17 stays FFh (a circle of 231 px otherwise).</summary>
    public static (float Radius, Color Color)? SmokeCircle(ReadOnlySpan<byte> effect)
        => effect[0] == OriginalCatapultRules.Explosion ? (Math.Clamp(6 + (0x12 - effect[0x17]), 0, 24), new Color(.55f, .5f, .45f, Math.Min(1f, effect[0x17] / 36f))) : null;
    /// <summary>A corpse, blood, the remains of a bird, the storm of a dead hermit or a spent arrow: the frame +3 of the sprite of its army in the colours of the owner +2.</summary>
    private void DrawDeathPicture(byte[] effect)
    {
        string file = Battle.ArmyFileName(effect[1]); int number = BinaryPrimitives.ReadUInt16LittleEndian(effect.AsSpan(3));
        if (CorpseLookOf?.Invoke(Battle, effect) is var (ownFile, ownTemplate) && _frames.TryGetValue((ownFile, ownTemplate, number), out var own)) { DrawFrame(own, OriginalEffectAnchor(effect, own.Width, own.Height)); return; }
        if (!FrameOfArmy(file.Replace(".DAT", ".EFF"), number, out var f) && !FrameOfArmy(file, number, out f)) return;
        DrawFrame(f, OriginalEffectAnchor(effect, f.Width, f.Height), effect[2] == 0xff ? -1 : effect[2]);
    }
    private bool DrawEffectSprite(byte type, ReadOnlySpan<byte> effect)
    {
        if (!_frames.TryGetValue(("ARMY__00.EFF", type, BinaryPrimitives.ReadUInt16LittleEndian(effect[3..])), out var f)) return false;
        DrawFrame(f, OriginalEffectAnchor(effect, f.Width, f.Height));
        return true;
    }
    /// <summary>The top-left corner of an effect of the pool as 1D3A4 draws it (1D403..1D428) and 1D53F the effects of mode bit 4 (1D59C..1D5C6):
    /// (X − (W >> 1), Y − (H >> 1) − FX[+11]), X = FX[+7], Y = FX[+0C], the whole part of the height +10 (docs/sprite-anchor-audit.md, G35).</summary>
    public static Vector2 OriginalEffectAnchor(ReadOnlySpan<byte> fx, int width, int height)
        => new((int)BinaryPrimitives.ReadUInt32LittleEndian(fx[7..]) - (width >> 1), (int)BinaryPrimitives.ReadUInt32LittleEndian(fx[0xc..]) - fx[0x11] - (height >> 1));
    /// <summary>Distance from the position of a building to the bottom of its sprite: the footprint's lower half plus 16 px (the castle's record
    /// position and its observed top-left corner (−64, −63) fix this, docs/castle-reference.md); a unit's sprite stands 16 px below its position.</summary>
    private readonly Dictionary<string, Dictionary<int, BattleFrame>> _framesByNumber = [];
    /// <summary>A frame of the sprite of an army by its number (the atlas keeps the frames by template; a frame number is the same picture for every template of the army that has it).</summary>
    private bool FrameOfArmy(string file, int number, out BattleFrame frame)
    {
        if (!_framesByNumber.TryGetValue(file, out var byNumber))
            _framesByNumber[file] = byNumber = _frames.Where(f => f.Key.Item1 == file).GroupBy(f => f.Key.Item3).ToDictionary(g => g.Key, g => g.First().Value);
        return byNumber.TryGetValue(number, out frame!);
    }
    /// <summary>The ruins have the mode 6: 1D53F draws them over the sorted list, whoever stands there. For a game that wants the men in front of them (docs/remake.md) they lie on the ground under everybody. Off in the port.</summary>
    public bool RuinsUnder { get; set; }
    /// <summary>Drawn on the ground, after the ruins and under the walkers (the remake's marks of the fights); null in the port.</summary>
    public Action? GroundDrawn { get; set; }
    private void DrawRuins()
    {
        foreach (var (template, finalFrame, at, owner, left) in Battle.Ruins)
        {
            // A building that dies goes through the rest of its destruction frames (the block [4A+4B-1, 2·4A+4B-1] of its shape that a damaged building
            // shows by its condition, C88C), the port's collapse asked for by the user; the ruin that stays is the pool's (below).
            var (a4, b4, baseFrame, line) = Battle.Templates02(template);
            int stride = 2 * a4 + b4, shape = line && stride > 0 ? Math.Max(0, (finalFrame - baseFrame) / stride) : 0;
            int blockStart = baseFrame + shape * stride + a4 + b4 - 1, blockEnd = baseFrame + shape * stride + 2 * a4 + b4 - 1;
            int from = finalFrame >= blockStart && finalFrame <= blockEnd ? finalFrame : blockStart;
            int falling = left;   // collapse ticks still to go
            float progress = 1f - falling / (float)Skirmish.CollapseTicks;
            ushort frameNumber = (ushort)Math.Clamp(from + (int)MathF.Round((blockEnd - from) * progress), blockStart, blockEnd);
            if (!_frames.TryGetValue(("ARMY__02.DAT", template, frameNumber), out var ruin) && !_frames.TryGetValue(("ARMY__02.DAT", template, finalFrame), out ruin)) continue;
            var ruinAt = at - new Vector2(ruin.Width >> 1, ruin.Height >> 1);   // the building it replaces is drawn by 1D3A4 (OriginalAnchor), so is its fall
            DrawFrame(ruin, ruinAt, owner);
        }
        foreach (var ruin in Battle.PoolRuins)
        {
            // The ruin of the pool (ARMY__02 1A65..: types 21h..28h; ARMY__01 117B..11C0: types 16h..1Ah) holds the frame (+3) and the owner (+2) of the collapsed building at its point (+7, +0Ch); the frame
            // numbers are those of the sprite of its army (+1), so any template of that army that has the frame gives its picture. Hidden while the port's collapse still runs at the same point.
            var at = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(ruin.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(ruin.AsSpan(0xc)));
            if (Battle.Ruins.Any(c => c.Point.DistanceSquaredTo(at) < 4)) continue;
            string file = ruin[1] == 1 ? "ARMY__01.DAT" : "ARMY__02.DAT";
            if (!FrameOfArmy(file, BinaryPrimitives.ReadUInt16LittleEndian(ruin.AsSpan(3)), out var frame)) continue;
            DrawFrame(frame, OriginalEffectAnchor(ruin, frame.Width, frame.Height), ruin[2]);
        }
    }
    /// <summary>The top-left corner of an object's frame as 1D3A4 computes it (1D505..1D528): (X − (W >> 1), Y − OBE[+0C] − (H >> 1)).</summary>
    public static Vector2 OriginalAnchor(SkirmishActor actor, int width, int height)
        => new((int)BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(4)) - (width >> 1), (int)BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(8)) - actor.Record[0x0c] - (height >> 1));
    /// <summary>The objects on the layer of the units. One whose health a blow has taken stands until his next turn of the pass, where he lies down (<see cref="Skirmish.StruckDown"/>).</summary>
    // C167: a local animal legend uses the remake's existing unit pictures.
    internal IEnumerable<SkirmishActor> DrawnObjects => Battle.Actors.Where(a => (a.Alive || a.Dying || a.Collapsing || Battle.StruckDown(a)) && (!Skirmish.IsHiddenAnimal(a) || Battle.IsLocalLegend(a)) && a.Index02 != 7 && !Skirmish.IsWorkerPit(a) && (!Skirmish.UndrawnTemplate(a) || Battle.IsLocalLegend(a)) && !Skirmish.HiddenDragon(a));
    /// <summary>The frame an object is drawn with and its corner; null when it has none.</summary>
    internal (BattleFrame Frame, Vector2 At)? PictureOf(SkirmishActor actor) => _frames.TryGetValue((DrawnAs(actor).File, DrawnAs(actor).Template, actor.Frame), out var frame) || _frames.TryGetValue((actor.Source.TemplateFile, actor.Source.TemplateIndex, actor.Frame), out frame) || FrameOfArmy(actor.Source.TemplateFile, actor.Frame, out frame) ? (frame, OriginalAnchor(actor, frame.Width, frame.Height)) : null;
    internal Texture2D SheetOf(BattleFrame frame) => frame.Page == 1 ? _spritesHorde : _sprites;
    /// <summary>How far from its place an object or the record of a missile is drawn; null in the port, where everything stands where the last update has put it. The remake shows the way between two updates.</summary>
    public Func<object, Vector2>? Drift { get; set; }
    private void Shift(object? thing) { if (Drift != null) DrawSetTransform(thing == null ? Vector2.Zero : Drift(thing)); }
    /// <summary>The part of the time to the next update of the world that has passed, 0…1.</summary>
    public float StepShare => (float)Math.Clamp((2 - _objectCountdown + _timerTicks) / 2, 0, 1);
    /// <summary>The place of a missile on the screen: +7, +0C less the height +10 (8.8).</summary>
    public static Vector2 FlightPoint(byte[] record) => new(BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(0xc)) - BinaryPrimitives.ReadUInt16LittleEndian(record.AsSpan(0x10)) / 256f);
    private void DrawActor(SkirmishActor actor)
    {
        if (Skirmish.IsHidden(actor)) return;   // the hurt mage has vanished
        var point = actor.Position; var color = TeamColor(actor.Team);
        bool debug = _ui.Visible;
        if (debug && !actor.Structure && !actor.Dying)
        {
            DrawSetTransform(point, 0, new Vector2(1, .45f));   // (the debug view of the port only)
            DrawCircle(Vector2.Zero, 14, new Color(color, .22f));
            DrawArc(Vector2.Zero, Selection.Contains(actor.Id) ? 19 : 14, 0, Mathf.Tau, 32, color, Selection.Contains(actor.Id) ? 3 : 1);
            DrawSetTransform(Vector2.Zero);
        }
        // 1D4BD..1D4E8: under the air layer an object on a tile of the class 1 (the forest), or without the bit of the player in +20, is not drawn; the player's own living one leaves the mark 1DD88 there.
        bool unseen = Battle.HiddenFrom(actor, Battle.Rules.PlayerSlot);
        if ((unseen || Battle.UnderTrees(actor)) && !OverTrees(actor))
        {
            if (Selection.Contains(actor.Id)) DrawCorners(new Rect2(point - Vector2.One * 16, Vector2.One * 32));   // 1D455: the mark of the selection comes before the test
            if ((actor.Record[3] == Battle.Rules.PlayerSlot || !unseen) && (sbyte)actor.Record[0x19] > 0)
            {   // the contour 1C22 around the point of the object; the colour goes by its health
                int c = ForestHealthPalette(actor); // C167: legends have a wide health counter; ordinary ratios stay native.
                var colour = PaletteColour(c); var t = point + Vector2.One * .5f;
                DrawPolyline([t + new Vector2(-5, -5), t + new Vector2(5, -5), t + new Vector2(0, 5), t + new Vector2(-5, -5)], colour, 1);
            }
            return;
        }
        int frameIndex = Skirmish.IsMageUnit(actor) && Battle.VanishFrame(actor) is { } vanishing ? vanishing : actor.TowerKind != TowerKind.Plain && TowerLook is { } look ? look.Frame(actor) : actor.Frame;
        var (lookFile, lookTemplate) = DrawnAs(actor);
        if (!_frames.TryGetValue((lookFile, lookTemplate, frameIndex), out var frame) && !_frames.TryGetValue((actor.Source.TemplateFile, actor.Source.TemplateIndex, frameIndex), out frame))
            if (!_frames.TryGetValue((actor.Source.TemplateFile, actor.Source.TemplateIndex, actor.Frame), out frame) && FrameOfArmy(actor.Source.TemplateFile, frameIndex, out var shared))
                frame = shared;   // the same sprite frame of another template of the army (the hermits 14..21 share Rufin's frames, ARMY__03.SPR from 4)
        if (actor.Smithy && SmithyLook is { } forge && forge(this, actor)) { }
        else if (frame != null)
        {
            // 1D3A4 (1D4EA..1D52D; OriginalSpriteRenderer, verified): every object stands centred on its record's point, lifted by +0C:
            // left = X − (W >> 1), top = Y − (H >> 1) − OBE[+0C]. The DAT and SPR records have no anchor field (docs/sprite-anchor-audit.md, G5); the gate's lift is +0C too (D5B1/D61D).
            // The owner's colour (COLOR_NN.TAB of the owner's slot) only changes the sprite indices 240..255.
            DrawFrame(frame, OriginalAnchor(actor, frame.Width, frame.Height), actor.Record[3]);
        }
        else if (!actor.Dying) DrawCircle(point - Vector2.Down * 12, 9, color);
        if (actor.Grade > 0 && frame != null) GradeLook?.Invoke(this, actor, frame, OriginalAnchor(actor, frame.Width, frame.Height));
        if (actor.TowerKind != TowerKind.Plain) TowerLook?.Draw(this, actor);
        if (actor.Dying) return; // death frames only, no ring or health bar
        if (Selection.Contains(actor.Id)) DrawCorners(actor.Structure ? Battle.Bounds(actor) : new Rect2(point - Vector2.One * 16, Vector2.One * 32));
        if (!debug) return;   // labels, rings and bars below belong to the debug view (F1), the original has none
        float width = actor.Structure ? 72 : 30;
        if (actor.Worker && actor.Record[0x31] == 3) DrawCircle(point + new Vector2(12, -24), 5, new Color("d3ac64"));
        var bar = new Rect2(point + new Vector2(-width / 2, 20), new Vector2(width, 5));
        DrawRect(bar, new Color("18211d")); DrawRect(new Rect2(bar.Position + Vector2.One, new Vector2((width - 2) * actor.Health / actor.MaxHealth, 3)), color);
        if (actor.ConstructionRemaining > 0)
            DrawRect(new Rect2(bar.Position + new Vector2(0, 8), new Vector2(width * (float)(1 - actor.ConstructionRemaining / actor.ConstructionDuration), 4)), new Color("e7cd82"));
        if (actor.Hero || actor.Structure || Selection.Contains(actor.Id) || actor.Id == _hover)
            DrawString(ThemeDB.FallbackFont, point + new Vector2(-40, actor.Structure ? -(frame?.Height ?? actor.Template.Preview.Height) + 12 : -42), actor.Hero ? "ПРЕДВОДИТЕЛЬ" : Battle.IsLocalLegend(actor) ? actor.Title : actor.Source.TemplateName, HorizontalAlignment.Left, -1, 11, color); // C167: folklore display name.
        if (actor.Id == Battle.Objective.Id)
        { var box = Battle.Bounds(actor).Grow(4); DrawRect(box, new Color(color, .7f), false, 1); }
    }
    /// <summary>Selection mark of the original: four green corners, 4 px arms, around the object (measured on screenshots).</summary>
    private void DrawCorners(Rect2 box)
    {
        var c = new Color(121 / 255f, 186 / 255f, 36 / 255f); var a = box.Position; var b = box.End - Vector2.One;
        foreach (var (corner, dx, dy) in new[] { (a, 1, 1), (new Vector2(b.X, a.Y), -1, 1), (new Vector2(a.X, b.Y), 1, -1), (b, -1, -1) })
        {
            DrawRect(new Rect2(corner.X + (dx < 0 ? -3 : 0), corner.Y, 4, 1), c);
            DrawRect(new Rect2(corner.X, corner.Y + (dy < 0 ? -3 : 0), 1, 4), c);
        }
    }
    private void BuildUi()
    {
        _ui = new CanvasLayer(); AddChild(_ui);
        var panel = new PanelContainer(); panel.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.LeftWide); panel.OffsetRight = 280;
        panel.AddThemeStyleboxOverride("panel", new StyleBoxFlat { BgColor = new Color("15231f"), BorderColor = new Color("4e6855"), BorderWidthRight = 2,
            ContentMarginLeft = 16, ContentMarginRight = 16, ContentMarginTop = 16, ContentMarginBottom = 16 }); _ui.AddChild(panel);
        var scroll = new ScrollContainer { HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled }; panel.AddChild(scroll);
        var column = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill }; column.AddThemeConstantOverride("separation", 6); scroll.AddChild(column);
        Label Text(string text, int size = 13)
        { var label = new Label { Text = text, AutowrapMode = TextServer.AutowrapMode.WordSmart }; label.AddThemeFontSizeOverride("font_size", size); column.AddChild(label); return label; }
        void Button(string text, Action action)
        { var button = new Button { Text = text, FocusMode = Control.FocusModeEnum.None }; button.Pressed += action; column.AddChild(button); }
        (Button, Button) Row(string left, Action first, string right, Action second)
        {
            var row = new HBoxContainer(); column.AddChild(row);
            Button Make(string text, Action action)
            {
                var button = new Button { Text = text, FocusMode = Control.FocusModeEnum.None, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
                button.AddThemeFontSizeOverride("font_size", 12); button.Pressed += action; row.AddChild(button); return button;
            }
            return (Make(left, first), Make(right, second));
        }
        Text("СЕВЕРНЫЙ ВЕТЕР", 21); Text("ПЕРВАЯ СХВАТКА", 12);
        Text("Разбейте красный замок и его защитников. Предводитель должен выжить.", 14);
        _minimap = new TextureRect { CustomMinimumSize = new Vector2(240, 132), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered };
        column.AddChild(_minimap);
        _markers = new Control { MouseFilter = Control.MouseFilterEnum.Ignore }; _markers.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect); _minimap.AddChild(_markers);
        _markers.Draw += DrawMinimap;
        _minimap.GuiInput += e =>
        {
            if (!_ready || e is not InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left or MouseButton.Right } b) return;
            var rect = MiniRect(); if (rect.HasPoint(b.Position)) ClickMinimap((b.Position - rect.Position) / rect.Size * new Vector2(Battle.Map.Width, Battle.Map.Height) * 32, b.ButtonIndex == MouseButton.Right);
        };
        Row("ПРЕДВОДИТЕЛЬ [End]", ShowHero, "ЦЕЛЬ [T]", FocusObjective);
        _status = Text("Загрузка…", 16); _selection = Text("", 13);
        _economy = Text("", 13);
        (_hire, _hireMilitia) = Row("", HireWorker, "", HireMilitia);
        (_buildMill, _buildFarm) = Row("", BeginMillPlacement, "", BeginFarmPlacement);
        _buildBarracks = new Button { FocusMode = Control.FocusModeEnum.None }; _buildBarracks.Pressed += BeginBarracksPlacement; column.AddChild(_buildBarracks);
        _buildMine = new Button { FocusMode = Control.FocusModeEnum.None }; _buildMine.Pressed += BeginMinePlacement; column.AddChild(_buildMine);
        _recruitment = Text("", 12);
        _cancelRecruitment = new Button { Text = "ОЧИСТИТЬ ОЧЕРЕДЬ", FocusMode = Control.FocusModeEnum.None };
        _cancelRecruitment.Pressed += CancelRecruitment; column.AddChild(_cancelRecruitment);
        Row("ВОЙСКО [Ctrl+A]", SelectArmy, "СТОП [X]", () => Battle.Stop(Selection));
        (_pause, _speed) = Row("ПАУЗА [ПРОБЕЛ]", TogglePause, "СКОРОСТЬ ×1", ChangeSpeed);
        Button("НАЧАТЬ ЗАНОВО  [R]", Restart);
        Text("ЛКМ / рамка — выделить\nПКМ — идти / атаковать / рубить\nShift — добавить · Home — замок\nWASD, стрелки, СКМ — камера", 12);
        _events = Text("", 12);
        Button("ЛАБОРАТОРИЯ  [F10]", () => { Checkpoint(); GetTree().ChangeSceneToFile("res://scenes/main.tscn"); });
        Text("Ранняя версия: бой и ИИ временные. Кампания ещё в работе.", 11);
    }
    private Rect2 MiniRect()
    { float side = Math.Min(_minimap.Size.X, _minimap.Size.Y); return new((_minimap.Size - Vector2.One * side) / 2, Vector2.One * side); }
    private void DrawMinimap()
    {
        if (!_ready) return;
        var rect = MiniRect(); var world = new Vector2(Battle.Map.Width, Battle.Map.Height) * 32; _minimap.Texture = SmallMap();   // the small map of the game (A1D1): the fog hides what stands under it
        var view = GetViewportRect().Size / Camera.Zoom;
        _markers.DrawRect(new Rect2(rect.Position + (Camera.Position - view / 2) / world * rect.Size, view / world * rect.Size), new Color("f1da93"), false);
    }
    private void RefreshUi()
    {
        if (Battle == null || FastDraw && !_ui.Visible) return;   // G195
        _status.Text = Battle.Outcome != "" ? Battle.Outcome + "\nF9 — загрузить" : Battle.Paused ? "ПАУЗА · Esc — продолжить" :
            Battle.HasObjective && !Battle.Objective.Standing ? $"Замок разрушен\nОсталось защитников: {Battle.Actors.Count(a => a.Team == 1 && !a.Structure && a.Alive)} · T — найти" :
            $"Время {TimeSpan.FromSeconds(Battle.Elapsed):mm\\:ss} · ×{Speed}";
        var units = Selection.Select(Battle.Find).OfType<SkirmishActor>().ToArray();
        _selection.Text = units.Length == 1 ? $"{units[0].Source.TemplateName}{(units[0].Team != 0 ? " (чужой)" : "")}\nЗдоровье {units[0].Health}/{units[0].MaxHealth}"
            : $"Выбрано отрядов: {units.Length}\nЖивых союзников: {Battle.Actors.Count(a => a.Team == 0 && a.Alive && !a.Structure)}";
        if (units is [{ Worker: true } worker]) _selection.Text += $"\n{worker.JobText}";
        if (units is [var selectedFarm] && selectedFarm.Source.TemplateName == "Ферма")
        {
            uint support = (sbyte)selectedFarm.Record[0x19] > (sbyte)selectedFarm.Parameters[0x46] ? BinaryPrimitives.ReadUInt32LittleEndian(selectedFarm.Parameters.AsSpan(0x78)) : 0;
            _selection.Text += selectedFarm.ConstructionRemaining > 0 ? $"\nСтроится: {selectedFarm.ConstructionRemaining:0} с" : $"\nПоддержка поселения: {support}";
        }
        if (units is [var selectedMill] && selectedMill.Source.TemplateName == "Лесопилка")
            _selection.Text += selectedMill.ConstructionRemaining > 0 ? $"\nСтроится: {selectedMill.ConstructionRemaining:0} с" : $"\nГрузов в очереди: {selectedMill.Record[0x24]}";
        if (units is [var selectedMine] && selectedMine.Source.TemplateName == "Шахта")
            _selection.Text += selectedMine.ConstructionRemaining > 0 ? $"\nСтроится: {selectedMine.ConstructionRemaining:0} с" :
                $"\nРуда: {Skirmish.OreName(selectedMine.Record[0x23])} · мешков: {(BinaryPrimitives.ReadUInt32LittleEndian(selectedMine.Record.AsSpan(0x24)) + 99) / 100}\nПКМ рабочими — добывать";
        _economy.Text = $"Металл: {Battle.Metal} · Дерево: {Battle.Wood}\nЗолото: {Battle.Gold} · Люди: {Battle.FreePeople}\nПоддержка ферм: {Battle.Population.FarmSupport} · Нагрузка: {Battle.Population.Used}";
        if (Battle.FreePeople == 0) _economy.Text += Battle.PopulationGrowthSeconds is { } seconds ? $"\nПополнение через {Math.Ceiling(seconds)} с" : "\nДля прироста нужна ферма";
        bool castle = units is [var selected] && selected.Id == Battle.PlayerCastle.Id && selected.Alive;
        SkirmishActor? selectedBarracks = units is [var selectedB] && Skirmish.IsBarracks(selectedB) && selectedB.Team == 0 ? selectedB : null;
        bool barracks = selectedBarracks != null;
        _hire.Visible = _buildMill.Visible = _buildFarm.Visible = _buildBarracks.Visible = _buildMine.Visible = castle;
        _hireMilitia.Visible = barracks;
        _hire.Text = $"РАБОЧИЙ\n{Skirmish.PriceText(Battle.WorkerTemplate)}";
        _hireMilitia.Text = $"ОПОЛЧЕНЕЦ\n{Skirmish.PriceText(Battle.MilitiaTemplate)}";
        _buildMill.Text = $"ЛЕСОПИЛКА\n{Skirmish.PriceText(Battle.MillTemplate)}";
        _buildFarm.Text = $"ФЕРМА\n{Skirmish.PriceText(Battle.FarmTemplate)}";
        _buildBarracks.Text = $"КАЗАРМА · {Skirmish.PriceText(Battle.BarracksTemplate).Replace("\n", " · ")}";
        _buildMine.Text = $"ШАХТА · {Skirmish.PriceText(Battle.MineTemplate).Replace("\n", " · ")}";
        bool blocked = Battle.Paused || Battle.Outcome != "";
        _hire.Disabled = blocked || Battle.RecruitmentCount == 5;
        _hireMilitia.Disabled = blocked || selectedBarracks?.ConstructionRemaining > 0 || (selectedBarracks != null && Battle.BarracksRecruitmentCountFor(selectedBarracks) == 5);
        _buildMill.Disabled = blocked || !Battle.CanAfford(Battle.MillTemplate);
        _buildFarm.Disabled = blocked || !Battle.CanAfford(Battle.FarmTemplate);
        _buildBarracks.Disabled = blocked || !Battle.CanAfford(Battle.BarracksTemplate);
        _buildMine.Disabled = blocked || !Battle.CanAfford(Battle.MineTemplate);
        _recruitment.Visible = _cancelRecruitment.Visible = castle || barracks;
        _recruitment.Text = selectedBarracks != null ? Battle.BarracksRecruitmentTextFor(selectedBarracks) : Battle.RecruitmentText;
        _cancelRecruitment.Disabled = blocked || (selectedBarracks != null ? Battle.BarracksRecruitmentCountFor(selectedBarracks) == 0 : Battle.RecruitmentCount == 0);
        _cancelRecruitment.TooltipText = "Снимает все заказы. Оплаченный заказ возвращает людей целиком, материалы — пропорционально накопленному прогрессу по формуле оригинала.";
        _hire.TooltipText = "Добавить в очередь; оплата при начале подготовки. " + Battle.MissingResources(Battle.WorkerTemplate);
        _hireMilitia.TooltipText = "Заказ в казарме; оплата при начале подготовки. " + Battle.MissingResources(Battle.MilitiaTemplate);
        _buildMill.TooltipText = Battle.MissingResources(Battle.MillTemplate);
        _buildFarm.TooltipText = Battle.MissingResources(Battle.FarmTemplate);
        _buildBarracks.TooltipText = Battle.MissingResources(Battle.BarracksTemplate);
        _buildMine.TooltipText = Battle.MissingResources(Battle.MineTemplate);
        if (PlacingBridge) _status.Text = _bridgeStart == null ? "Мост: первый конец\nЛКМ — выбрать · ПКМ/Esc — отмена" : "Мост: второй конец\nЛКМ — строить · ПКМ — отмена точки";
        if (PlacingMine) _status.Text = "Место для шахты\nЛКМ — строить · ПКМ/Esc — отмена";
        if (PlacingBarracks) _status.Text = "Место для казармы\nЛКМ — строить · ПКМ/Esc — отмена";
        if (PlacingFarm) _status.Text = "Место для фермы\nЛКМ — строить · ПКМ/Esc — отмена";
        if (PlacingMill) _status.Text = "Место для лесопилки\nОставьте проход к жёлтой точке.\nЛКМ — строить · ПКМ/Esc — отмена";
        _pause.Text = Battle.Paused ? "ПРОДОЛЖИТЬ" : "ПАУЗА [ПРОБЕЛ]"; _speed.Text = $"СКОРОСТЬ ×{Speed}";
        _events.Text = string.Join('\n', Battle.Events.TakeLast(2)) + (Battle.Inventory.Any(i => i != 0) ? "\nПредметы: " + string.Join(", ", Battle.Inventory.Where(i => i != 0).Select(i => Battle.ItemName(i))) : "");
    }
}
