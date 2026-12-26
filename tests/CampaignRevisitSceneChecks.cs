using Godot;
using Northwind;
using System.Text.Json;
using System.Threading.Tasks;

public partial class TestRunner
{
    private sealed record RevisitMarker(string File, int Template, byte Owner, Vector2 Position, int Health, uint Cell);
    private static RevisitMarker SetRevisitMarker(Skirmish battle, int map)
    {
        var actor = battle.Actors.FirstOrDefault(a => !a.Hero && a.Structure && a.Alive)
            ?? battle.Actors.First(a => !a.Hero && a.Alive);
        actor.Health = 37 + map;
        battle.Map.Cells[0] ^= 0x10000;
        return new(actor.Source.TemplateFile, actor.Source.TemplateIndex, actor.Record[3], actor.Position, actor.Health, battle.Map.Cells[0]);
    }
    private static (int? Health, uint Cell) GetRevisitMarker(Skirmish battle, RevisitMarker marker)
    {
        var actor = battle.Actors.FirstOrDefault(a => a.Source.TemplateFile == marker.File && a.Source.TemplateIndex == marker.Template && a.Record[3] == marker.Owner && a.Position == marker.Position);
        return (actor?.Health, battle.Map.Cells[0]);
    }
    private static bool RevisitHasRecord(string path, (int X, int Y) place)
    {
        if (!System.IO.File.Exists(path)) return false;
        byte[] ds = new byte[0x30000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(0x2b8));
        var dos = new FileSaveDos(path);
        try { var box = new OriginalSaveContainer(ds, dos); box.Find(0x11u | (uint)place.X << 16 | (uint)place.Y << 24); bool found = !box.Cf; box.Finish(); return found; }
        finally { dos.Close(); }
    }
    private static Vector2I ReachableEdge(Skirmish battle, int direction)
    {
        int w = battle.Map.Width, h = battle.Map.Height; var seen = new HashSet<Vector2I> { battle.Hero.Cell }; var queue = new Queue<Vector2I>(seen);
        while (queue.TryDequeue(out var c))
        {
            if (OriginalCampaignExit.Direction(c.X, c.Y, w, h) == direction && (battle.TerrainByte(c) & 7) != 1) return c;
            for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) { var n = c + new Vector2I(dx, dy); if (battle.Inside(n) && !seen.Contains(n) && battle.CanStand(battle.Hero, n)) { seen.Add(n); queue.Enqueue(n); } }
        }
        throw new InvalidOperationException($"No reachable edge {direction} from {battle.Hero.Cell}");
    }
    /// <summary>B02 (Claude, 21.12): the leader plays the map 1, goes to the map 4, plays there and comes back: the map 1 is the one he left, with the time that passed (10E19), one living leader and his stores;
    /// the same through a save made on the map 4 (the left map is replayed from the save).</summary>
    private async Task CampaignReturnChecks()
    {
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int slot = 9950; while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        try
        {
            foreach (var (hero, record) in new[] { ("Игорь", 1), ("Олег", 0) })
            {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.LoadPath) = (slot, hero, record, false, true, null);
            var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
            try
            {
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                void Play(int updates) { for (int i = 0; i < updates; i++) { long was = scene.Battle.UpdatesRun; scene.Battle.Advance(1 / scene.Battle.Rules.TicksPerSecond); scene.Campaign.Advance((int)(scene.Battle.UpdatesRun - was), 0); } }
                bool Cross(int map)
                {
                    var names = new List<string>(); void Note(string name) => names.Add(name.ToLowerInvariant()); CampaignDos.Opened += Note;
                    try { return Walk(map); }
                    finally
                    {   // 1050E..1056B: the scenario of the map he goes to (the number written into DS:0190), then the file of objects it names for the participant
                        CampaignDos.Opened -= Note; var pairs = names.Chunk(2).Select(p => string.Join(" ", p)).ToList();   // later pairs are the sends of the replayed journal of a map loaded from a save
                        static bool Own(string pair, int m) => pair.StartsWith($"scena_{m:00}.scn map_{(m < 10 ? $"{m}_" : m)}") && pair.EndsWith(".obe");
                        Check(pairs.Count > 0 && Own(pairs[0], map) && pairs.All(p => Own(p, int.Parse(p[6..8]))), $"B09: the send to the map {map} reads its scenario and its objects ({string.Join(", ", pairs)})");
                    }
                }
                bool Walk(int map)
                {
                    var here = scene.Battle.CampaignPlace!.Value; var there = CampaignEpisode.Load().PlaceOf(map)!.Value;
                    int direction = new[] { 0, 2, 4, 6 }.First(d => (here.X + OriginalCampaignExit.Steps[d].Dx, here.Y + OriginalCampaignExit.Steps[d].Dy) == (there.X, there.Y));
// he walks there by an order (the journal of the save repeats it): the nearest cell of the edge he can reach
                    var goal = ReachableEdge(scene.Battle, direction); int spent = 0;
                    for (; spent < 6000 && scene.Battle.Hero.Alive; spent += 5)
                    {
                        if (spent % 400 == 0)
                        {   // Игорь goes along half of the map 7 past the wolves and bears: alone he may fall on the way (he did with the original AI), so his soldiers go with him, by orders of the journal too
                            var army = record == 1 ? scene.Battle.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker && !a.Hero).Select(a => a.Id).ToArray() : [];
                            if (army.Length > 0) scene.Battle.Move(army, (goal + new Vector2I(3, 3)).Clamp(Vector2I.Zero, new(scene.Battle.Map.Width - 1, scene.Battle.Map.Height - 1)));
                            scene.Battle.Move([scene.Battle.Hero.Id], goal);
                        }
                        Play(5); if (scene.CheckBorderCrossing()) { GD.Print($"B02: crossed to the map {MapAssets.Current} after {spent} updates"); return MapAssets.Current == map; }
                    }
                    GD.Print($"B02: not crossed, the leader {scene.Battle.Hero.Cell} of {goal}, alive {scene.Battle.Hero.Alive}"); return false;
                }
                Skirmish Again(Skirmish b, int map) { int was = MapAssets.Current; MapAssets.Current = map; try { return SkirmishSave.Restore(SkirmishSave.Unpack(SkirmishSave.Pack(SkirmishSave.Capture(b, "", map))), GameData.Read<MapData>(MapAssets.Path("map.json")),
                    GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), SkirmishMain.StartTweaks); } finally { MapAssets.Current = was; } }
                async Task Return(int map)
                {
                    var place = CampaignEpisode.Load().PlaceOf(map)!.Value; string name = $"{GameSession.HeroName}, map {map}";
                    Check(scene.LeftPlaces.Contains((place.X, place.Y)) && Cross(map), $"B02: {name}: the leader comes back"); var b = scene.Battle;
                    int returns = b.Journal.Count(e => e.Op == "Return"); var last = b.Journal.Last(e => e.Op == "Return"); uint time = (uint)last.Ints[2];
                    long ticks = b.Journal.Where(e => e.Op == "Ticks").Sum(e => (long)e.Ints[0]); long catchup = returns * 0x400L;   // 10E19 always runs 800h steps, however short the time away was
                    if (b.ArrivalFile != null) catchup += 3;   // the five steps before the first arrival walk the objects three times
                    Check(time > 0 && b.UpdatesRun == ticks + catchup, $"B02: {name}: the time away ({time} steps) is followed by exactly 800h steps ({b.UpdatesRun} = {ticks} + {catchup}, returns {returns})");
                    Check(b.Actors.Count(a => a.Team == 0 && a.Hero && a.Alive) == 1 && b.Hero.Alive && !b.LeaderAway && b.Outcome == "" && b.LoopState == 0, $"B02: {name}: one living leader and no defeat («{b.Outcome}», {b.LoopState})");
                    string now = WorldFingerprint(b); using (var again = Again(b, map)) Check(WorldFingerprint(again) == now, $"B02: {name}: the journal repeats the return");
                    string file = System.IO.Path.ChangeExtension(SkirmishMain.SavePath, ".back"); scene.SaveGame(file, "Игра"); int kept = scene.LeftPlaces.Count;
                    Check(scene.LoadGame(file) && WorldFingerprint(scene.Battle) == now && scene.LeftPlaces.Count == kept, $"B02: {name}: F5/F9 after the return");
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                }
                void SlotHeader(byte player)
                {   // FEC6: [1972], [1CAD] = −1 (one hero: 1C335), then [1CB1] and [1CB5].. as they lie in the image of the program
                    var ds = new byte[0x20000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(OriginalSaveContainer.Name)); var dos = new FileSaveDos(scene.CampaignSavePath);
                    var box = new OriginalSaveContainer(ds, dos); box.Find(OriginalCampaignSlot.Key); bool found = !box.Cf; box.Read(0x19, 0x8000); box.Finish(); dos.Close();
                    Check(found && ds[0x8000] == player && BitConverter.ToInt32(ds, 0x8001) == -1 && ds.AsSpan(0x8005, 0x14).IndexOfAnyExcept((byte)0) < 0, $"The slot record 0x99 names the participant {player} and no turn timer ({Convert.ToHexString(ds, 0x8000, 0x19)})");
                }
                async Task Frames(string name)
                {   // the frame path of the game itself after a return: the clock, the campaign, the drawing
                    long was = scene.Battle.UpdatesRun; uint count = scene.Campaign.Counter; scene.ProcessMode = ProcessModeEnum.Inherit; scene.Show();
                    for (int i = 0; i < 40; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    if (DisplayServer.GetName() != "headless")
                    {
                        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
                        GetViewport().GetTexture().GetImage().SavePng($"res://build/campaign-return-{name}.png");
                    }
                    scene.ProcessMode = ProcessModeEnum.Disabled;
                    Check(scene.Battle.UpdatesRun > was && scene.Campaign.Counter - count == scene.Battle.UpdatesRun - was, $"B02: {name}: the frames run the world and count its time once ({scene.Battle.UpdatesRun - was}, {scene.Campaign.Counter - count})");
                }
                if (record == 1) { Check(Cross(4) && scene.Battle.Hero.Alive, "B02: Игорь leaves his map 7 by its corner, where the point of arrival is closed: 10AD2 finds a cell near it"); SlotHeader(1); await Return(7); await Frames("igor"); continue; }   // the participant 1
                var home = scene.Battle; Check(home.QueueWorker(), "B02: a worker is ordered on the map 1"); var farm = home.BuildFarm(FarmSite(home))!;
                uint farmId = farm.Id; var own = home.Actors.Where(a => a.Team == 0 && a.Alive).Select(a => a.Id).ToArray(); int hidden = home.FogMap.Count(f => (f & 1) != 0); var leader = home.Hero; uint gold = home.Gold; bool left = Cross(4); uint timeLeft = home.MessageTime; Check(scene.Battle.ArrivalClock == home.Clock, $"The next map takes the clock over ({home.Clock}, {scene.Battle.ArrivalClock})"); long updates = home.UpdatesRun; uint counter = scene.Campaign.Counter;
                using (var again = Again(home, 1)) Check(WorldFingerprint(again) == WorldFingerprint(home) && again.LeaderAway, "B02: the map 1 left behind is the same world after a replay of its journal");
                Check(left && scene.LeftPlaces.Contains((0, 0)) && !leader.Alive && home.LeaderAway && home.Gold > 0 && home.Gold < gold, $"B02: the leader leaves with half of the stores and the map 1 is kept ({home.Gold} of {gold})");
                Check(scene.Battle != home && scene.Battle.Actors.Count(a => a.Team == 0 && a.Hero && a.Alive) == 1, "B02: he arrives on the map 4"); Check(scene.CrossingMessages.SequenceEqual(new byte[] { 0x4b }), "15501(4Bh) on the way to a new map");
                Play(1500); scene.SaveGame();
                var clock = System.Diagnostics.Stopwatch.StartNew();
                Check(Cross(1) && scene.Battle == home, "B02: he comes back to the same world of the map 1"); Check(scene.CrossingMessages.SequenceEqual(new byte[] { 0x4b, 0x4d }), "and 4Dh too on the way back (336A)");
                GD.Print($"B02: the return took {clock.ElapsedMilliseconds} ms");
                using (var again = Again(home, 1)) Check(WorldFingerprint(again) == WorldFingerprint(home), "B02: the return is replayed by the journal");
                Check(home.UpdatesRun == updates + 0x400, $"B02: 800h world steps passed before the arrival (11087; {home.UpdatesRun - updates} updates)");
                Check(home.AwaySteps == 5 + 2 * (scene.Campaign.Counter - counter) - 0x800, $"B02: the rest of the time away is added to the time of the world (10E2E; {home.AwaySteps})");
                Check(home.MessageTime - timeLeft == 5 + 2 * (scene.Campaign.Counter - counter), $"B14: [1CA9] has grown by the time away once (with the five steps of the arrival there): 800h steps run and the rest added ({home.MessageTime - timeLeft})");
                Check(home.Actors.Count(a => a.Team == 0 && a.Hero && a.Alive) == 1 && home.Hero != leader && home.Hero.Alive && !home.LeaderAway && home.Outcome == "", $"B02: one living leader ({home.Outcome})");
                Check(home.Find(farmId) is { } kept && kept.ConstructionRemaining <= 0 && own.All(id => home.Actors.Any(a => a.Id == id)) && home.Actors.Any(a => a.Team == 0 && a.Alive && !a.Structure && a != home.Hero) && home.FogMap.Count(f => (f & 1) != 0) <= hidden, "B02: the farm, the people and the explored land of the map 1 are there");
                string live = WorldFingerprint(home); Play(600); string later = WorldFingerprint(home);
                Check(home.Hero.Alive && home.Outcome == "" && home.LoopState == 0, "B02: the mission goes on after the return");
                scene.SaveGame(System.IO.Path.ChangeExtension(SkirmishMain.SavePath, ".back"), "Игра");
                Check(scene.LoadGame(System.IO.Path.ChangeExtension(SkirmishMain.SavePath, ".back")) && WorldFingerprint(scene.Battle) == later && scene.LeftPlaces.Contains((0, 1)), "B02: F5/F9 on the map come back to gives the same world and keeps the map 4");
                Check(scene.LoadGame(SkirmishMain.SavePath) && MapAssets.Current == 4 && scene.Campaign.Counter == counter + 1500 && scene.LeftPlaces.SequenceEqual([(0, 0)]), "B02: the save of the map 4 keeps the map 1");
                Check(Cross(1) && scene.Battle != home && scene.Battle.UpdatesRun == updates + 0x400, "B02: he comes back to the map 1 of the save");
                Check(WorldFingerprint(scene.Battle) == live, "B02: the map 1 of the save is the same world as the one kept in memory");
                // The map 4 has nothing of the player's while he is away; then home is left and come back to once more.
                Play(300); await Return(4); Play(300); await Return(1); Play(300);
                Check(scene.Battle.Hero.Alive && scene.Battle.Outcome == "" && scene.Battle.LoopState == 0, "B02: the mission goes on after the third return");
                await Frames("oleg");
            }
            finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
            }
        }
        finally
        {
            foreach (var kind in new[] { "game", "campaign", "auto" }) System.IO.File.Delete(SkirmishMain.SlotFile(kind, slot));
            System.IO.File.Delete(System.IO.Path.ChangeExtension(SkirmishMain.SlotFile("game", slot), ".back"));
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
        }
    }
    private async Task CampaignRevisitSceneChecks()
    {
        string report = System.Environment.GetEnvironmentVariable("NORTHWIND_REVISIT_REPORT") ?? "build/campaign-revisit-scene.json";
        string root = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "northwind-c120-" + Guid.NewGuid().ToString("N"));
        System.IO.Directory.CreateDirectory(root);
        var previous = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        var rows = new List<object>(); var episode = CampaignEpisode.Load(); int reached = 0, restoredCount = 0, wrongClocks = 0, wrongReturns = 0, longWays = 0; var worlds = new Dictionary<int, Skirmish>();
        try
        {
            string[] names = ["Олег", "Игорь", "Эйрик"];
            for (int hero = 0; hero < 3; hero++)
            {
                int slot = 9800 + hero;
                while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot += 10;
                GameSession.Slot = slot; GameSession.HeroName = names[hero]; GameSession.HeroRecord = hero;
                GameSession.TestMode = false; GameSession.NewGame = true; GameSession.LoadPath = null; GameSession.StartMap = 1; MapAssets.Current = 1;
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled;
                scene.CampaignSavePath = System.IO.Path.Combine(root, $"{hero}.sav"); AddChild(scene);
                try
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    Check(scene.ReadyToPlay && !scene.Battle.Rules.TestMode, $"C120 ordinary scene starts for {names[hero]}");
                    var markers = new Dictionary<int, RevisitMarker>();
                    // the hero's own first map, then the two next ones along its row (since 21.12 every hero starts on his own map)
                    foreach (int target in hero == 0 ? new[] { 2, 3, 2, 3, 2, 1 } : hero == 1 ? [8, 9, 8, 9, 8, 7] : [8, 7, 8, 7, 8, 9])
                    {
                        int from = MapAssets.Current; bool visited = markers.ContainsKey(target); string error = ""; bool crossed = false;
                        (int? Health, uint Cell)? actual = null;
                        var here = scene.Battle.CampaignPlace is { } cp ? (X: (int)cp.X, Y: (int)cp.Y) : episode.PlaceOf(from)!.Value;
                        var there = episode.PlaceOf(target)!.Value;
                        try
                        {
                            markers[from] = SetRevisitMarker(scene.Battle, from);   // at every leaving
                            int direction = Enumerable.Range(0, 8).Where(d => d % 2 == 0).First(d =>
                            { var step = OriginalCampaignExit.Steps[d]; return here.X + step.Dx == there.X && here.Y + step.Dy == there.Y; });
                            var edge = WalkEdge(scene.Battle, direction, target) ?? throw new InvalidOperationException("No usable border cell");
                            Put32(scene.Battle.Hero.Record, 4, edge.X); Put32(scene.Battle.Hero.Record, 8, edge.Y);
                            worlds[from] = scene.Battle;   // the marks are read before the return: since 22.12 (C123) the five steps of an arrival are time too, and any time away makes 800h steps, in which the houses are mended
                            if (visited) actual = GetRevisitMarker(worlds[target], markers[target]);
                            var left = scene.Battle.Clock; WorldClock? savedClock = visited ? worlds[target].Clock : null; crossed = scene.CheckBorderCrossing();
                            if (crossed && !visited && scene.Battle.Clock.Counters != new WorldClock(left.Time + 5, (byte)(left.Wind + 5), (byte)(left.Running + 5), (byte)(left.Objects + 3))) wrongClocks++;   // 11087(5), also from a map left between two walks
                            if (crossed && savedClock is { } sc)
                            {   // 335B..3361, 10E19..10E2E: 800h steps run whatever the time away, and only what is above them is added to [1CA9]; the byte counters of the image go round
                                uint gone = left.Time > sc.Time ? left.Time - sc.Time : 0;
                                if (scene.Battle.Clock.Counters != sc.Counters with { Time = gone == 0 ? sc.Time : sc.Time + Math.Max(gone, 0x800) }) wrongReturns++; else if (gone > 0x800) longWays++;
                            }
                            if (crossed && MapAssets.Current == target) { reached++; if (visited && scene.Battle != worlds[target]) actual = null; }
                        }
                        catch (Exception e) { error = e.GetType().Name + ": " + e.Message; }
                        RevisitMarker? expected = visited ? markers[target] : null;
                        if (visited && actual.HasValue && actual.Value.Health == expected!.Health && actual.Value.Cell == expected.Cell) restoredCount++;
                        rows.Add(new { hero = names[hero], from, target, visited, crossed, actualMap = MapAssets.Current,
                            state11Source = RevisitHasRecord(scene.CampaignSavePath, here), state11Target = RevisitHasRecord(scene.CampaignSavePath, there),
                            expectedHealth = expected?.Health, actualHealth = actual?.Health, expectedCell = expected?.Cell, actualCell = actual?.Cell,
                            restored = visited && actual.HasValue && actual.Value.Health == expected!.Health && actual.Value.Cell == expected.Cell, error });
                    }
                }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
            }
            System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(System.IO.Path.GetFullPath(report))!);
            System.IO.File.WriteAllText(report, JsonSerializer.Serialize(new { formatVersion = 1, reached, rows }, new JsonSerializerOptions { WriteIndented = true }));
            Check(rows.Count == 18, "C120 diagnostic attempted all 18 borders; the report records restoration failures");
            // Fixed by Claude 21.12 (B02): every map come back to is the one that was left (the port keeps the world itself instead of the record 0x11).
            Check(wrongClocks == 0, $"C123: every first arrival goes on with the clock of the map left ({wrongClocks} wrong)");
            Check(wrongReturns == 0 && longWays == 3, $"C123: every return sets [1CA9] as 10E19 does ({wrongReturns} wrong, {longWays} of them after more than 800h steps)");
            Check(restoredCount == 12, $"C120: the 12 maps visited again are the worlds left there, with their health and cell before the steps of the return ({restoredCount})");
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = previous;
            System.IO.Directory.Delete(root, true);
        }
    }
}
