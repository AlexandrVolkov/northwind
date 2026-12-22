using Godot;
using Northwind;
using System.Text.Json;
using System.Threading.Tasks;

public partial class TestRunner
{
    private sealed class CampaignWalkRow
    {
        public string Hero { get; set; } = "";
        public int[] From { get; set; } = [];
        public int[] To { get; set; } = [];
        public int FromMap { get; set; }
        public int ToMap { get; set; }
        public int ActualMap { get; set; }
        public int[] ActualPlace { get; set; } = [];
        public uint[] Edge { get; set; } = [];
        public uint[] ExpectedArrival { get; set; } = [];
        public float[] Arrived { get; set; } = [];
        public uint[] BeforeStores { get; set; } = [];
        public uint[] TransferStores { get; set; } = [];
        public int[] TransferSource { get; set; } = [];
        public int[] TransferPlace { get; set; } = [];
        public bool TransferObject { get; set; }
        public bool TransferMoney { get; set; }
        public uint[] AfterStores { get; set; } = [];
        public int BeforeUnits { get; set; }
        public int AfterUnits { get; set; }
        public int Heroes { get; set; }
        public bool IncomingHero { get; set; }
        public bool EntryTerrain { get; set; }
        public bool Revisit { get; set; }
        public string Transfer { get; set; } = "не читалась";
        public string Reload { get; set; } = "не выполнялась";
        public string State11 { get; set; } = "не проверялась";
        public string Result { get; set; } = "не достигнута исходная карта";
        public string Error { get; set; } = "";
        public string Stage { get; set; } = "";
    }

    private static string WalkPublicState(SkirmishMain scene) => JsonSerializer.Serialize(new
    {
        MapAssets.Current, scene.Battle.Elapsed, scene.Battle.Metal, scene.Battle.Wood, scene.Battle.Gold,
        actors = scene.Battle.Actors.Where(a => a.Team == 0 && a.Alive)
            .Select(a => $"{a.Source.TemplateFile}:{a.Source.TemplateIndex}:{a.Position.X}:{a.Position.Y}:{a.Health}").Order().ToArray()
    });

    private static uint[] WalkStores(Skirmish battle) => [battle.Metal, battle.Wood, battle.Gold];

    private static (uint X, uint Y, bool TerrainClear)? WalkEdge(Skirmish battle, int direction, int destination)
    {
        int length = direction is 0 or 4 ? battle.Map.Width : battle.Map.Height;
        var target = GameData.Read<MapData>(MapAssets.Dir(destination) + "/map.json");
        var properties = Convert.FromHexString(target.SegmentPropertiesHex);
        var empty = new uint[target.Width * target.Height * 3];
        var template = battle.Hero.Parameters;
        (uint X, uint Y, bool TerrainClear)? fallback = null;
        foreach (int k in Enumerable.Range(1, length - 2).OrderBy(k => Math.Abs(k - length / 2)))
        {
            int x = direction == 6 ? 0 : direction == 2 ? battle.Map.Width - 1 : k;
            int y = direction == 0 ? 0 : direction == 4 ? battle.Map.Height - 1 : k;
            if ((battle.TerrainByte(new(x, y)) & 7) == 1) continue;
            uint px = (uint)x * 32 + 16, py = (uint)y * 32 + 16;
            fallback ??= (px, py, false);
            var arrival = OriginalCampaignExit.Arrival(direction, 0, 0, px, py);
            uint tx = arrival.X, ty = arrival.Y, maxX = (uint)target.Width * 32 - 64, maxY = (uint)target.Height * 32 - 64;
            if (tx > maxX) tx = (tx & 16) + maxX; if (ty > maxY) ty = (ty & 16) + maxY;
            var probe = OriginalCreationPlacement.Probe((byte)target.Width, (byte)target.Height, target.Cells, properties, empty,
                Math.Min((byte)(template[0x77] & 3), (byte)2), template, tx, ty,
                _ => throw new InvalidOperationException("C117 empty terrain probe resolved an occupant"));
            if (probe.Status == BuilderProbe.Clear) return (px, py, true);
        }
        return fallback;
    }

    private static string WalkTransfer(SkirmishMain scene, CampaignWalkRow row, byte[] before, byte[] template, string scratch)
    {
        var raw = scene.Battle.ReturnFile ?? scene.Battle.ArrivalFile;
        if (raw == null) return "нет ArrivalFile";
        System.IO.File.WriteAllBytes(scratch, raw);
        byte[] ds = new byte[0x30000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(0x2b8));
        var dos = new FileSaveDos(scratch);
        try
        {
            var box = new OriginalSaveContainer(ds, dos);
            row.TransferPlace = row.ActualPlace;
            uint key = 0x22u | ((uint)row.ActualPlace[0] << 16) | ((uint)row.ActualPlace[1] << 24);
            box.Find(key); if (box.Cf) return "нет записи 0x22 для места назначения";
            box.Read(0xf90, 0x8000);
            int owner = before[3], part = 0x8000 + owner * 0xf5;
            row.TransferSource = [ds[part + 1], ds[part + 2]];
            row.TransferStores = Enumerable.Range(0, 3).Select(k => BitConverter.ToUInt32(ds, part + 0x18 + k * 4)).ToArray();
            uint used = BitConverter.ToUInt32(ds, 0x8000 + 0xf50 + owner * 4);
            int size = template[0]; if (used < size || used > 0x2000) return $"неверный счётчик сегмента 0x22: {used}, размер {size}";
            box.SeekIn(0xf90u + (uint)owner * 0x2000 + 0x2000 - used); box.Read((uint)size, 0x10000); box.Finish();
            byte[] expected = before[..size];
            Put32(expected, 4, row.ExpectedArrival[0]); Put32(expected, 8, row.ExpectedArrival[1]);
            if ((BitConverter.ToUInt32(template, 0x40) & 0x40000) == 0)
            {
                foreach (int at in new[] { 0x14, 0x15, 0x1b, 0x2d, 0x24 }) expected[at] = 0;
                Put32(expected, 0x1c, 0);
            }
            int[] differences = Enumerable.Range(0, size).Where(i => expected[i] != ds[0x10000 + i]).ToArray();
            row.TransferMoney = row.TransferStores.SequenceEqual(row.BeforeStores.Select(v => v >> 1));
            row.TransferObject = differences.Length == 0;
            var problems = new List<string>();
            if (!row.TransferPlace.SequenceEqual(row.To)) problems.Add($"ключ места {string.Join(',', row.TransferPlace)} вместо {string.Join(',', row.To)}");
            if (!row.TransferSource.SequenceEqual(row.From)) problems.Add($"прежнее место {string.Join(',', row.TransferSource)} вместо {string.Join(',', row.From)}");
            if (!row.TransferObject) problems.Add($"байты объекта: {string.Join(',', differences.Select(i => i.ToString("X")))}");
            if (!row.TransferMoney) problems.Add("казна разошлась");
            return problems.Count == 0 ? "совпало: объект и половина казны" : string.Join("; ", problems);
        }
        finally { dos.Close(); }
    }

    /// <summary>C117 diagnostic integration walk. A PASS means the report is complete,
    /// not that the campaign is playable. Blocked edges remain explicit report rows.</summary>
    private async Task CampaignWalkChecks()
    {
        var previous = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
            GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        var rows = new List<CampaignWalkRow>(); var starts = new List<object>();
        var episode = CampaignEpisode.Load();
        string report = System.Environment.GetEnvironmentVariable("NORTHWIND_CAMPAIGN_WALK_REPORT") ?? ProjectSettings.GlobalizePath("user://checks/campaign-walk.json");
        string root = System.IO.Path.Combine(System.IO.Path.GetDirectoryName(report)!, "campaign-walk-" + Guid.NewGuid().ToString("N"));
        System.IO.Directory.CreateDirectory(root);
        try
        {
            string[] names = ["Олег", "Игорь", "Эйрик"];
            for (int hero = 0; hero < names.Length; hero++)
            {
                int slot = 9700 + hero;
                while (new[] { "game", "campaign", "auto" }.Any(kind => System.IO.File.Exists(SkirmishMain.SlotFile(kind, slot)))) slot += 10;
                GameSession.Slot = slot; GameSession.HeroName = names[hero]; GameSession.HeroRecord = hero;
                GameSession.TestMode = false; GameSession.NewGame = true; GameSession.LoadPath = null; GameSession.StartMap = 1; MapAssets.Current = 1;
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>();
                scene.ProcessMode = ProcessModeEnum.Disabled;
                scene.CampaignSavePath = System.IO.Path.Combine(root, $"{hero}-campaign.sav");
                AddChild(scene);
                try
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    Check(scene.ReadyToPlay && scene.Battle != null && !scene.Battle.Rules.TestMode, $"C117 {names[hero]} starts using ordinary rules");
                    if (!scene.ReadyToPlay || scene.Battle == null) continue;
                    int initialMap = MapAssets.Current;
                    int hx = episode.Raw[6 + hero * 0x16 + 0x14], hy = episode.Raw[6 + hero * 0x16 + 0x15];
                    starts.Add(new { hero = names[hero], heroRecord = hero, expectedPlace = new[] { hx, hy }, expectedMap = episode.MapAt(hx, hy),
                        actualMap = initialMap, playerSlot = scene.Battle.Rules.PlayerSlot, heroes = scene.Battle.Actors.Count(a => a.Team == 0 && a.Hero && a.Alive),
                        stores = WalkStores(scene.Battle), ordinary = !scene.Battle.Rules.TestMode });
                    var checkpoints = new Dictionary<(int X, int Y), string>(); var pending = new Queue<(int X, int Y)>();
                    if (episode.PlaceOf(initialMap) is not { } first) continue;
                    string initial = System.IO.Path.Combine(root, $"{hero}-initial.sav"); scene.SaveGame(initial, "Игра");
                    checkpoints[first] = initial; pending.Enqueue(first);
                    var attempted = new HashSet<(int, int, int)>();
                    while (pending.Count > 0)
                    {
                        var here = pending.Dequeue();
                        foreach (int direction in new[] { 0, 2, 4, 6 })
                        {
                            var (dx, dy) = OriginalCampaignExit.Steps[direction]; var there = (X: here.X + dx, Y: here.Y + dy);
                            int from = episode.MapAt(here.X, here.Y), to = episode.MapAt(there.X, there.Y);
                            if (to == 0 || to == from) continue;
                            attempted.Add((here.X, here.Y, direction));
                            var row = new CampaignWalkRow { Hero = names[hero], From = [here.X, here.Y], To = [there.X, there.Y], FromMap = from, ToMap = to, Revisit = checkpoints.ContainsKey(there) };
                            rows.Add(row);
                            try
                            {
                                row.Stage = "F9 исходной карты";
                                if (!scene.LoadGame(checkpoints[here])) { row.Result = "не загрузился исходный F5"; continue; }
                                if (MapAssets.Current != from) { row.Result = "F9 загрузил другую исходную карту"; continue; }
                                var battle = scene.Battle;
                                if (!battle.HasPlayer || battle.Actors.Count(a => a.Team == 0 && a.Hero && a.Alive) != 1) { row.Result = "нет единственного живого предводителя"; continue; }
                                row.BeforeStores = WalkStores(battle); row.BeforeUnits = battle.Actors.Count(a => a.Team == 0 && a.Alive);
                                var edge = WalkEdge(battle, direction, to); if (edge == null) { row.Result = "весь нужный край: класс 1"; continue; }
                                row.EntryTerrain = edge.Value.TerrainClear;
                                row.Edge = [edge.Value.X, edge.Value.Y];
                                Put32(battle.Hero.Record, 4, edge.Value.X); Put32(battle.Hero.Record, 8, edge.Value.Y);
                                byte[] before = (byte[])battle.Hero.Record.Clone(), template = battle.Hero.Parameters;
                                var arrival = OriginalCampaignExit.Arrival(direction, here.X, here.Y, edge.Value.X, edge.Value.Y);
                                row.ExpectedArrival = [arrival.X, arrival.Y];
                                row.Stage = "CheckBorderCrossing";
                                if (!scene.CheckBorderCrossing()) { row.Result = "переход отклонён"; continue; }
                                row.ActualMap = MapAssets.Current; row.ActualPlace = [scene.Campaign.PlaceX, scene.Campaign.PlaceY];
                                row.AfterUnits = scene.Battle.Actors.Count(a => a.Team == 0 && a.Alive);
                                row.Heroes = scene.Battle.Actors.Count(a => a.Team == 0 && a.Hero && a.Alive);
                                row.AfterStores = WalkStores(scene.Battle);
                                if (row.Heroes == 1)
                                {
                                    var arrived = scene.Battle.Hero.Position; row.Arrived = [arrived.X, arrived.Y];
                                    row.IncomingHero = scene.Selection.Contains(scene.Battle.Hero.Id); // Travel selects only actors returned by ReceiveFromMap.
                                }
                                row.Stage = "чтение 0x22";
                                row.Transfer = WalkTransfer(scene, row, before, template, System.IO.Path.Combine(root, "arrival-read.sav"));
                                string path = System.IO.Path.Combine(root, $"{hero}-{here.X}-{here.Y}-{direction}.sav");
                                row.Stage = "F5 после прибытия";
                                string state = WalkPublicState(scene); scene.SaveGame(path, "Игра");
                                row.Stage = "F9 после прибытия";
                                bool loaded = scene.LoadGame(path); row.Reload = loaded && state == WalkPublicState(scene) ? "совпало" : loaded ? "разошлись публичные поля" : "F9 отказал";
                                row.Stage = "VerifyState 0x11";
                                var differences = loaded ? SkirmishSave.VerifyState(path, scene.Battle, (scene.Campaign.PlaceX, scene.Campaign.PlaceY)) : null;
                                row.State11 = differences == null ? "нет/неверный размер 0x11" : differences.Length == 0 ? "побайтно совпало" : string.Join(',', differences);
                                row.Result = row.Heroes != 1 ? $"после перехода предводителей: {row.Heroes}" : !row.IncomingHero ? "предводитель из сценария, перенос не найден" : row.ActualMap == to && row.ActualPlace.SequenceEqual(row.To) ? "карта загружена" : "загружено другое место/карта";
                                if (row.Heroes == 1 && row.IncomingHero && row.ActualMap == to && loaded && MapAssets.Current == to && !checkpoints.ContainsKey(there)) { checkpoints[there] = path; pending.Enqueue(there); }
                            }
                            catch (Exception e) { row.Result = "исключение"; row.Error = row.Stage + ": " + e.GetType().Name + ": " + e.Message; }
                            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                        }
                    }
                    for (int y = 0; y < episode.Rows; y++) for (int x = 0; x < episode.Columns; x++) foreach (int direction in new[] { 0, 2, 4, 6 })
                    {
                        var (dx, dy) = OriginalCampaignExit.Steps[direction]; int to = episode.MapAt(x + dx, y + dy), from = episode.MapAt(x, y);
                        if (from == 0 || to == 0 || from == to || attempted.Contains((x, y, direction))) continue;
                        rows.Add(new() { Hero = names[hero], From = [x, y], To = [x + dx, y + dy], FromMap = from, ToMap = to });
                    }
                }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
            }
            System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(report)!);
            System.IO.File.WriteAllText(report, JsonSerializer.Serialize(new { formatVersion = 1, starts, rows }, new JsonSerializerOptions { WriteIndented = true, PropertyNamingPolicy = JsonNamingPolicy.CamelCase }));
            int edges = 0;
            for (int y = 0; y < episode.Rows; y++) for (int x = 0; x < episode.Columns; x++) foreach (int direction in new[] { 0, 2, 4, 6 })
            { var (dx, dy) = OriginalCampaignExit.Steps[direction]; int a = episode.MapAt(x, y), b = episode.MapAt(x + dx, y + dy); if (a != 0 && b != 0 && a != b) edges++; }
            Check(starts.Count == 3 && rows.Count == edges * 3, $"C117 diagnostic covered three heroes and all {edges} directed borders, including blocked/unreachable rows");
            // Fixed by Claude 21.12 (blockers of docs/campaign-walk.md): the record 0x22 keeps the place the leader left ([1CC7]/[1CC8] = the place of the running mission), and a map of several
            // cells (map 10) is left from the cell the leader came to, not from its first cell.
            var sent = rows.Where(r => r.TransferPlace.Length > 0 && r.TransferSource.Length > 0).ToList();
            Check(sent.Count > 0 && sent.All(r => r.TransferPlace.SequenceEqual(r.To) && r.TransferSource.SequenceEqual(r.From)),
                $"C117: every record 0x22 holds the place of destination and the place left ({sent.Count(r => !(r.TransferPlace.SequenceEqual(r.To) && r.TransferSource.SequenceEqual(r.From)))} of {sent.Count} wrong)");
            // Strict since B02 (Claude, 21.12): the leader crosses every border, also back to a map he has left, and the save made after the arrival loads.
            Check(rows.All(r => r.Result == "карта загружена" && r.Reload == "совпало" && r.State11 == "побайтно совпало" && r.Transfer.StartsWith("совпало")),
                $"C117: every border is crossed, the record 0x22, the save after the arrival and the state 0x11 agree ({rows.Count(r => r.Result != "карта загружена" || r.Reload != "совпало" || r.State11 != "побайтно совпало" || !r.Transfer.StartsWith("совпало"))} rows differ)");
            GD.Print($"C117 report: {report}; loaded {rows.Count(r => r.Result == "карта загружена")}/{rows.Count}, exceptions {rows.Count(r => r.Result == "исключение")}, unreachable {rows.Count(r => r.Result == "не достигнута исходная карта")}. Diagnostic PASS does not mean campaign completion.");
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = previous;
            System.IO.Directory.Delete(root, true);
        }
    }
}
