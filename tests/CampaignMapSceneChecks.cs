using Godot;
using Northwind;
using System.Buffers.Binary;

public partial class TestRunner
{
    private sealed class FreeSquareWorld : IX86World
    {
        public readonly List<(int Sprite, int X, int Y)> Drawn = []; private int _sprite;
        public void Call(uint target, X86State s) { if (target == 0x1e133) _sprite = (int)s.R[0]; else if (target == 0x1e098) Drawn.Add((_sprite, (int)s.R[0], (int)s.R[3])); }
        public void Int(byte number, X86State s) => throw new InvalidOperationException();
        public uint In(ushort port, int size, X86State s) => 0; public void Out(ushort port, int size, uint value, X86State s) { }
    }

    /// <summary>The squares Space covers: <see cref="CampaignMapWindow.FreeSquares"/> against the translated 1A10E (block-g1a0f2.json compares that one with the x86) on random tables of regions.</summary>
    private void FreeSquareChecks()
    {
        var random = new Random(1910); int R = OriginalCampaignRegions.Region, Rec = OriginalCampaignRegions.Record, drawn = 0, skipped = 0;
        for (int k = 0; k < 300; k++)
        {
            var regions = new byte[CampaignState.Columns * CampaignState.Rows * R]; byte player = (byte)random.Next(3);
            for (int r = 0; r < CampaignState.Columns * CampaignState.Rows; r++)
            {
                regions[r * R] = (byte)random.Next(4);
                for (int a = 0; a < CampaignState.Armies; a++)
                {
                    int rec = r * R + 1 + a * Rec; regions[rec] = (byte)a; for (int j = 0; j < 16; j++) regions[rec + 1 + j] = (byte)(random.Next(3) == 0 ? random.Next(6) : 3);
                    BinaryPrimitives.WriteUInt32LittleEndian(regions.AsSpan(rec + 0x17), random.Next(4) switch { 0 => 0x7cf, 1 => 0x7d0, 2 => 0u, _ => (uint)random.Next(5000) });
                }
            }
            var ds = new byte[0x20000]; const int Table = 0x10000; regions.CopyTo(ds, Table);
            ds[0x1972] = player; ds[0xafc1] = CampaignState.Armies; BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0xafb8), Table); ds[0x1c35] = (byte)(k % 10 == 0 ? 0x38 : 0x39);
            var world = new FreeSquareWorld(); var s = new X86State { M = new X86Memory(ds), W = world }; s.R[4] = X86Memory.StackHigh - 0x100;
            OriginalBlockG1A0F2.F1A10E(s);
            var ours = (k % 10 == 0 ? [] : CampaignMapWindow.FreeSquares(regions, CampaignState.Armies, player)).Select(q => (0x23 + q, q % 3 * 150 + 70, q / 3 * 150)).ToList();
            Check(world.Drawn.SequenceEqual(ours), $"1A10E: the free squares of the table {k} ({string.Join(" ", world.Drawn)} / {string.Join(" ", ours)})"); drawn += ours.Count; skipped += ours.Count == 0 ? 1 : 0;
        }
        Check(drawn > 100 && skipped is > 30 and < 300, $"The tables have free and taken squares ({drawn}, {skipped})");
    }

    /// <summary>The map of the campaign over the running mission (9D87, 199B9): Tab writes the mission into its region and into the file, the world stands, Space shows the free squares, Escape or Tab leave and drop
    /// the selection. With a graphical renderer also build/shot-campaign-map-*.png.</summary>
    private async System.Threading.Tasks.Task CampaignMapSceneChecks()
    {
        FreeSquareChecks();
        bool shots = DisplayServer.GetName() != "headless"; if (shots) { GetTree().Root.Size = new Vector2I(1280, 960); DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); }
        string root = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "northwind-map-" + Guid.NewGuid().ToString("N")); System.IO.Directory.CreateDirectory(root);
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        try
        {
            foreach (var (hero, record, map) in new[] { ("Олег", 0, 1), ("Игорь", 1, 7), ("Эйрик", 2, 9) })
            {
                int slot = 9960; while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
                (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.LoadPath) = (slot, hero, record, false, true, null);
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.CampaignSavePath = System.IO.Path.Combine(root, $"{map}.sav"); AddChild(scene);
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                try
                {
                    var b = scene.Battle; byte player = (byte)b.Rules.PlayerSlot; var place = b.CampaignPlace!.Value; int region = (place.Y * CampaignState.Columns + place.X) * OriginalCampaignRegions.Region;
                    Check(MapAssets.Current == map && player == record, $"{hero} starts on the map {map} as the participant {player}");
                    for (int i = 0; i < 100; i++) b.Advance(1 / b.Rules.TicksPerSecond);
                    void Key_(Key key, bool pressed = true) => scene._UnhandledInput(new InputEventKey { PhysicalKeycode = key, Pressed = pressed });
                    async System.Threading.Tasks.Task Shot(string name)
                    {
                        if (!shots) return;
                        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                        GetViewport().GetTexture().GetImage().SavePng($"res://build/shot-campaign-map-{map}-{name}.png");
                    }
                    if (record == 0)
                    {   // 9D39: every 1000h steps the mission writes itself into its region without the map
                        uint Strength(int army) => BinaryPrimitives.ReadUInt32LittleEndian(scene.Campaign.Regions.AsSpan(region + 1 + army * OriginalCampaignRegions.Record + 0x17));
                        scene._Process(0.05); Check((scene.Campaign.Regions[region] & 1) == 0 && Strength(player) == 0, $"The first passes write nothing: 11087(5) comes before them ({Strength(player)})");
                        int guard = 0; while (b.MessageTime < 0xfff && guard++ < 5000) { b.FrameBudgetMs = 0; scene._Process(0.05); if (b.MessageTime < 0xf00) Check(Strength(player) == 0, "Nothing is written between"); }
                        for (int i = 0; i < 20; i++) scene._Process(0.05);
                        Check(Strength(player) > 0x7cf && b.MessageTime is >= 0x1000 and < 0x1400, $"At the step 1000h the census of the settlement is there ({Strength(player)}, {b.MessageTime:x})");
                        int Answers() => b.Journal.Count(e => e.Op == "FreeRegions"); int answers = Answers();
                        var emptied = (byte[])scene.Campaign.Regions.Clone(); for (int q = 0; q < 6; q++) { Array.Clear(emptied, q * OriginalCampaignRegions.Region, OriginalCampaignRegions.Region); emptied[q * OriginalCampaignRegions.Region] = 1; }
                        b.TakeFreeRegions(emptied); b.TakeFreeRegions(emptied); byte free = OriginalFreeRegions.Count(emptied, CampaignState.Columns * CampaignState.Rows, CampaignState.Armies, player);
                        Check(free >= 5 && Answers() == answers + 1 && b.Journal.Last(e => e.Op == "FreeRegions").Ints[player] == free, $"A change of the free regions goes into the journal once ({free}, {Answers() - answers})"); b.TakeFreeRegions(scene.Campaign.Regions);
                    }
                    if (record == 0) b.AddStatistics(player, 0x1a08, 77); b.GrantPeople(5);   // not the numbers the scenario starts with
                    scene.Selection.Clear(); scene.Selection.Add(b.Hero.Id);
                    Key_(Key.Tab); Check(scene.CampaignMapOpen, $"{hero}: Tab opens the map of the campaign (9D4A)"); if (!scene.CampaignMapOpen) continue;
                    var window = scene.CampaignMapView!;
                    byte[] Record(int army) => scene.Campaign.Regions.AsSpan(region + 1 + army * OriginalCampaignRegions.Record, OriginalCampaignRegions.Record).ToArray();
                    var mine = Record(player); var cell = b.Hero.Cell;
                    Check((scene.Campaign.Regions[region] & 1) != 0 && mine[0x20] == cell.X && mine[0x21] == cell.Y, $"{hero}: 10CA0 writes the cell of the leader ({mine[0x20]},{mine[0x21]}; {cell})");
                    uint population = BinaryPrimitives.ReadUInt32LittleEndian(mine.AsSpan(0x17)), gold = BinaryPrimitives.ReadUInt32LittleEndian(mine.AsSpan(0x4f));
                    Check(population > 0x7cf && mine[0x1b] > 0 && gold == b.Gold && BinaryPrimitives.ReadUInt32LittleEndian(mine.AsSpan(0x1c)) == b.FreePeople && b.FreePeople >= 5, $"{hero}: and the census of his settlement ({population}, buildings {mine[0x1b]}, gold {gold}, free people {b.FreePeople})");
                    Check(BinaryPrimitives.ReadUInt32LittleEndian(mine.AsSpan(0x64)) == b.ProducedGold && BinaryPrimitives.ReadUInt32LittleEndian(mine.AsSpan(0x68)) == b.ProducedMetal && BinaryPrimitives.ReadUInt32LittleEndian(mine.AsSpan(0x6c)) == b.ProducedWood && (record != 0 || b.ProducedGold == 77), $"{hero}: what he has mined");
                    var marks = window.Marks();
                    int sx = place.X * 0x80, sy = place.Y * 0x80; int MapX(int x) => (x + sx) * 0x1c0 / 0x180 + 0x56; int MapY(int y) => (y + sy) * 0x1c0 / 0x180 + 0x0c;
                    var own = CampaignMapFlags.Select(scene.Campaign.Regions, region / OriginalCampaignRegions.Region, scene.Campaign.EpisodeArmies, player, sx, sy).Single(m => m.Own && m.Kind == CampaignMapFlags.Kind.Leader);
                    Check(marks[0].Own && marks[0].Kind == CampaignMapFlags.Kind.Leader && marks[0].Region == own.Region && (own.X, own.Y) == (MapX(cell.X), MapY(cell.Y)) && new Vector2(marks[0].X - own.X, marks[0].Y - own.Y).Length() < 48, $"{hero}: his mark stands at his place, pushed off the flags ({marks[0]}, {own})");
                    Check(marks.Count(m => m.Own && m.Kind == CampaignMapFlags.Kind.Flag) == 1, $"{hero}: his settlement has one flag ({string.Join("; ", marks)})");
                    void Stored(string when)
                    {   // 9D99..9DCA: the table in the file
                        var dos = new FileSaveDos(scene.CampaignSavePath); var read = new CampaignState(); bool ok = read.Read(dos); dos.Close();
                        Check(ok && read.Regions.AsSpan().SequenceEqual(scene.Campaign.Regions) && (read.PlaceX, read.PlaceY) == place, $"{hero}: the slot record 0x99 of the file has the table ({when})");
                    }
                    Stored("the first opening writes the record, FEC6");
                    long updates = b.UpdatesRun; uint counter = scene.Campaign.Counter; double clock = b.Elapsed; for (int i = 0; i < 20; i++) scene._Process(0.1);
                    Check(b.UpdatesRun == updates && scene.Campaign.Counter == counter && b.Elapsed == clock, $"{hero}: the world stands while the map is open");
                    await Shot("open");
                    Key_(Key.Space); Check(window.ShowFree && !b.Paused, $"{hero}: Space shows the free squares and does not pause"); await Shot("space");
                    if (shots)
                    {   // the look of the overlays: every other square is free
                        var kept = (byte[])scene.Campaign.Regions.Clone(); for (int q = 0; q < 9; q++) { int at0 = (q / 3 * 4 + q % 3) * OriginalCampaignRegions.Region; Array.Clear(scene.Campaign.Regions, at0, OriginalCampaignRegions.Region); scene.Campaign.Regions[at0] = (byte)(1 - q % 2); }
                        window.QueueRedraw(); await Shot("free"); kept.CopyTo(scene.Campaign.Regions, 0); window.QueueRedraw();
                    }
                    Key_(Key.Space, false); Check(!window.ShowFree, $"{hero}: only while it is held");
                    // the mouse: the window opens under the held left button, only its mark is drawn, it closes when the pointer leaves it or the right button is let go
                    var at = new Vector2(marks[0].X, marks[0].Y);
                    window.Pass(at, 2); window.Pass(at, 0); Check(window.Selected == null, $"{hero}: the right button does not open a mark");
                    window.Pass(at, 1); Check(window.Selected == marks[0], $"{hero}: the left button opens it"); Check(window.Turn().SequenceEqual([1u]) && marks.Length > 1, $"{hero}: only the open mark is drawn and hears the mouse (1A8A4)"); window.Pass(at, 0); await Shot("summary"); Check(window.Selected != null, $"{hero}: it stays open");
                    window.Pass(at, 2); Check(window.Selected != null, $"{hero}: the pressed right button keeps it"); window.Pass(at, 0); Check(window.Selected == null, $"{hero}: the released one closes it (194B)");
                    window.Pass(at, 1); window.Pass(at, 0); var r = window.WindowRect(); window.Pass(new Vector2(r.Position.X > 0 ? r.Position.X : r.End.X, r.Position.Y + 20), 0); Check(window.Selected == null, $"{hero}: leaving the window closes it");
                    var flag = marks.First(m => m.Own && m.Kind == CampaignMapFlags.Kind.Flag); window.Click(new Vector2(flag.X, flag.Y), false); await Shot("settlement"); Check(window.Selected == flag, $"{hero}: a click opens the settlement");
                    Key_(Key.F5); Key_(Key.X); Key_(Key.R); Check(scene.CampaignMapOpen && scene.Battle == b, $"{hero}: the keys of the mission are not heard");
                    Key_(Key.Escape); Check(!scene.CampaignMapOpen && scene.Selection.Count == 0, $"{hero}: Escape leaves the map and the selection is gone (9DF1, 9DF6)");
                    scene._Process(0.2); Check(b.UpdatesRun > updates, $"{hero}: the world goes on");
                    {   // 10BD4 and 110C8 have no caller in the original: seven regions without enemies, the third one empty, do not win the campaign, and the armies of the other maps do not grow (docs/campaign-endings.md)
                        var kept = (byte[])scene.Campaign.Regions.Clone(); Array.Clear(scene.Campaign.Regions); for (int q = 0; q < 8; q++) scene.Campaign.Regions[q * OriginalCampaignRegions.Region] = 1;
                        int grows = 5 * OriginalCampaignRegions.Region + 1 + player * OriginalCampaignRegions.Record; scene.Campaign.Regions[grows] = player; scene.Campaign.Regions[grows + 0x58] = 1; BinaryPrimitives.WriteUInt32LittleEndian(scene.Campaign.Regions.AsSpan(grows + 0x17), 0x800);
                        var laid = (byte[])scene.Campaign.Regions.Clone(); scene.Campaign.Counter = 0x3ff; long ran = b.UpdatesRun; byte state = scene.Campaign.State; scene._Process(0.2);
                        Check(b.UpdatesRun > ran && scene.Campaign.Counter == 0x3ff + b.UpdatesRun - ran && scene.Campaign.State == state && state != 3 && !CampaignFinished() && laid.SequenceEqual(scene.Campaign.Regions), $"B22 {hero}: free regions do not win the campaign and nobody grows there (state {scene.Campaign.State})");
                        scene.Campaign.State = 3; scene._Process(0.1); Check(scene.Campaign.State == 0 && !CampaignFinished(), $"B22 {hero}: a campaign an older build has called won goes on to the exit of the map 10");
                        kept.CopyTo(scene.Campaign.Regions, 0); scene.Campaign.Counter = counter;
                        bool CampaignFinished() { var dos = new FileSaveDos(scene.CampaignSavePath); bool won = CampaignState.HasVictory(dos); dos.Close(); return won; }
                    }
                    Key_(Key.Tab); Check(scene.CampaignMapOpen && window.Selected == null, $"{hero}: it opens again without a window"); Stored("the next one only the table at 219h"); Key_(Key.Tab); Check(!scene.CampaignMapOpen, $"{hero}: Tab leaves it too");
                    // the real way of the key through the viewport: the buttons of the scene must not take Tab as « the next one »
                    async System.Threading.Tasks.Task Pushed(Key key, bool open)
                    {
                        scene.ProcessMode = ProcessModeEnum.Always;
                        foreach (bool pressed in new[] { true, false }) { GetTree().Root.PushInput(new InputEventKey { PhysicalKeycode = key, Keycode = key, Pressed = pressed }, true); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
                        scene.ProcessMode = ProcessModeEnum.Disabled; Check(scene.CampaignMapOpen == open, $"{hero}: {key} through the viewport, the map is {(open ? "open" : "closed")}");
                    }
                    await Pushed(Key.Tab, true); await Pushed(Key.Tab, false); await Pushed(Key.Tab, true); await Pushed(Key.Escape, false);
                }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); foreach (var kind in new[] { "game", "campaign", "auto" }) if (System.IO.File.Exists(SkirmishMain.SlotFile(kind, slot))) System.IO.File.Delete(SkirmishMain.SlotFile(kind, slot)); }
            }
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before; System.IO.Directory.Delete(root, true);
        }
        GetTree().Quit();
    }
}
