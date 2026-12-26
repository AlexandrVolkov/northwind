using Godot;
using Northwind;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

public partial class TestRunner
{
    private static object CampaignStartObject(byte[] record, byte[] template) => new
    {
        army = record[0], template = record[14], owner = record[3], x = RevisitU(record, 4), y = RevisitU(record, 8), layer = record[13], health = record[25],
        flags = RevisitU(template, 0x40), bytes = (int)template[0], sha256 = Convert.ToHexStringLower(SHA256.HashData(record.AsSpan(0, template[0])))
    };
    private static object CampaignStartSummary(byte[] ds, int player, int[] place)
    {
        var participants = new List<object>(); int pool = (int)RevisitU(ds, 0x6aa);
        for (int owner = 0; owner < ds[0x6c6]; owner++)
        {
            uint at = RevisitU(ds, 0x988 + 245 * owner), end = RevisitU(ds, 0x983 + 245 * owner);
            var objects = new List<object>(); var seen = new HashSet<uint>();
            while (at != end)
            {
                if (!seen.Add(at) || seen.Count > 4096) throw new InvalidDataException("C121 broken object chain");
                int obj = pool + (int)at; int template = (int)RevisitU(ds, 0x6ce + 86 * ds[obj]) + 171 * ds[obj + 14];
                objects.Add(CampaignStartObject(ds.AsSpan(obj, ds[template]).ToArray(), ds.AsSpan(template, 171).ToArray())); at = unchecked(at + RevisitU(ds, obj + 16));
            }
            participants.Add(new { slot = owner, stores = new[] { 0x18, 0x1c, 0x20 }.Select(o => RevisitU(ds, 0x97a + 245 * owner + o)).ToArray(), objects });
        }
        return new { player, map = (int)ds[0x1ec5], place, participants, participant_sha256 = Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(0x97a, 0xf50))) };
    }
    private void CampaignStartChecks()
    {
        string? game = System.Environment.GetEnvironmentVariable("NORTHWIND_GAME"); if (string.IsNullOrEmpty(game)) return;
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-start-oracle.json"); int count = 0;
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            var c = row.GetProperty("case"); var expected = row.GetProperty("original"); int player = expected.GetProperty("player").GetInt32();
            int[] place = expected.GetProperty("place").EnumerateArray().Select(x => x.GetInt32()).ToArray();
            var ds = new byte[0x4000000]; Array.Fill(ds, (byte)0xa5); SeedFullScenario(c, game).CopyTo(ds, 0); ds.AsSpan(0x200000, 0xe0000).Fill(0xa5);
            for (int i = 0x6ca; i < 0x6ca + 6 * 86; i++) ds[i] = (byte)(i * 37 + 11);
            foreach (var (at, name) in new[] { (0x180, "game.epi"), (0x1a0, "army__00.spr"), (0x1b0, "army__00.dat"), (0x1c0, "army__00.wrk"), (0x1e0, "army__00.fx"), (0x1f0, "army__00.tre") }) Encoding.ASCII.GetBytes(name + "\0").CopyTo(ds, at);
            var world = new FullScenarioFiles(game, 0, ""); var episode = OriginalScenarioLoad.LoadEpisode(ds, world, 0x10000);
            ds[0x1972] = (byte)player; ds[0x1cc7] = (byte)place[0]; ds[0x1cc8] = (byte)place[1]; "save\0"u8.CopyTo(ds.AsSpan(0x2b8)); world.BeginPhase(0x2000000);
            var loaded = OriginalScenarioLoad.Load(ds, world, 0x10000, 0x3f00000);
            Check(!episode.Carry && !loaded.Carry, $"C121 {row.GetProperty("hero")} original episode and starting map load");
            var actual = JsonSerializer.SerializeToElement(CampaignStartSummary(ds, player, place));
            Check(actual.GetRawText() == expected.GetRawText(), $"C121 {row.GetProperty("hero")} all original participant stores and object records match x86"); count++;
        }
        Check(count == 3, "C121 original starting armies for all three heroes");
    }
    /// <summary>The first minutes of the game of the hero: a worker is ordered, a farm is built, the leader walks, the save is loaded; everything belongs to his participant.</summary>
    private async Task PlayStart(SkirmishMain scene, string name, int player)
    {
        var battle = scene.Battle; var hero = battle.Hero; var from = hero.Cell;
        Check(battle.Actors.Where(a => a.Team == 0).All(a => a.Record[3] == player) && !battle.AiSlots.Contains(player), $"{name}: the player's team is his participant and no AI leads it");
        if (DisplayServer.GetName() != "headless")
        {
            scene.ProcessMode = ProcessModeEnum.Inherit; scene.Show();
            for (int i = 0; i < 4; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
            GetViewport().GetTexture().GetImage().SavePng($"res://build/campaign-start-{player}.png");
            scene.ProcessMode = ProcessModeEnum.Disabled;
        }
        int workers = battle.Actors.Count(a => a.Rules.Worker && a.Record[3] == player && a.Alive), farms = battle.Actors.Count(a => a.Source.TemplateName == "Ферма" && a.Record[3] == player);
        Check(battle.QueueWorker(), $"{name}: the castle takes the order of a worker");
        var farm = battle.BuildFarm(FarmSite(battle));
        Check(farm != null && farm.Record[3] == player, $"{name}: a farm is placed for the participant {player}");
        for (int i = 0; i < 1500; i++) battle.Advance(1 / 18.2);
        Check(hero.Alive && battle.Outcome == "" && battle.LoopState == 0, $"{name}: the leader lives and the mission goes on after 1500 updates ({hero.Alive}, «{battle.Outcome}», {battle.LoopState})");
        Check(battle.Actors.Count(a => a.Rules.Worker && a.Record[3] == player && a.Alive) == workers + 1 && battle.Actors.Count(a => a.Source.TemplateName == "Ферма" && a.Record[3] == player && a.ConstructionRemaining <= 0) == farms + 1,
            $"{name}: the worker is trained and the farm is finished for the participant {player}");
        scene.SaveGame(); string state = WalkPublicState(scene); scene.LoadGame();
        Check(state == WalkPublicState(scene) && scene.PlayerSlot == player && scene.Battle.Rules.PlayerSlot == player && scene.Battle.CampaignPlace == battle.CampaignPlace, $"{name}: F5/F9 keeps the participant, the place and the state");
        foreach (var kind in new[] { "game", "campaign", "auto" }) if (System.IO.File.Exists(SkirmishMain.SlotFile(kind))) System.IO.File.Delete(SkirmishMain.SlotFile(kind));
    }
    private async Task CampaignStartSceneChecks()
    {
        string report = System.Environment.GetEnvironmentVariable("NORTHWIND_START_REPORT") ?? "build/campaign-start-scene.json";
        string root = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "northwind-c121-" + Guid.NewGuid().ToString("N")); System.IO.Directory.CreateDirectory(root);
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        var rows = new List<object>();
        try
        {
            using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-start-oracle.json");
            foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
            {
                int hero = row.GetProperty("original").GetProperty("player").GetInt32(); string name = row.GetProperty("hero").GetString()!; int slot = 9900 + hero;
                while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot += 10;
                GameSession.Slot = slot; GameSession.HeroName = name; GameSession.HeroRecord = hero; GameSession.TestMode = false; GameSession.NewGame = true; GameSession.LoadPath = null; GameSession.StartMap = 1; MapAssets.Current = 1;
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.CampaignSavePath = System.IO.Path.Combine(root, $"{hero}.sav"); AddChild(scene);
                try
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); Check(scene.ReadyToPlay && !scene.Battle.Rules.TestMode, $"C121 ordinary new game starts for {name}");
                    var battle = scene.Battle; var participants = battle.CampaignParticipants(); int player = battle.Rules.PlayerSlot;
                    rows.Add(new { hero = name, player, map = MapAssets.Current, place = new[] { (int)battle.CampaignPlace!.Value.X, (int)battle.CampaignPlace.Value.Y },
                        stores = WalkStores(battle), participantStores = new[] { 0x18, 0x1c, 0x20 }.Select(o => RevisitU(participants, player * 245 + o)).ToArray(),
                        objects = battle.Actors.Where(a => a.Record[3] == player).Select(a => CampaignStartObject(a.Record, a.Parameters)).ToArray() });
                    // Fixed by Claude 21.12 (docs/campaign-blockers.md B01): every hero starts on his own map and place, for his own participant, with the objects of the scenario.
                    var original = row.GetProperty("original"); int map = original.GetProperty("map").GetInt32(); var place = original.GetProperty("place").EnumerateArray().Select(x => x.GetInt32()).ToArray();
                    Check(player == hero && MapAssets.Current == map && battle.CampaignPlace == ((byte)place[0], (byte)place[1]) && (scene.Campaign.PlaceX, scene.Campaign.PlaceY) == ((byte)place[0], (byte)place[1]),
                        $"C121 {name} starts as the participant {hero} on the map {map} at the place {place[0]},{place[1]} (participant {player}, map {MapAssets.Current}, place {battle.CampaignPlace})");
                    var own = original.GetProperty("participants")[hero];
                    static string Key(int army, int template, long x, long y) => $"{army}:{template}@{x},{y}";
                    var expected = own.GetProperty("objects").EnumerateArray().Select(o => Key(o.GetProperty("army").GetInt32(), o.GetProperty("template").GetInt32(), o.GetProperty("x").GetInt64(), o.GetProperty("y").GetInt64())).Order().ToList();
                    var actual = battle.Actors.Where(a => a.Record[3] == player).Select(a => Key(a.Record[0], a.Record[14], RevisitU(a.Record, 4), RevisitU(a.Record, 8))).Order().ToList();
                    Check(expected.SequenceEqual(actual), $"C121 {name} has the objects of the original at their places ({string.Join(' ', actual)}; expected {string.Join(' ', expected)})");
                    Check(own.GetProperty("stores").EnumerateArray().Select(x => x.GetUInt32()).SequenceEqual(WalkStores(battle).Select(x => (uint)x)), $"C121 {name} has the stores of the scenario");
                    await PlayStart(scene, name, player);
                    if (hero == 0) PhantomOfOleg();
                }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
            }
            System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(System.IO.Path.GetFullPath(report))!); System.IO.File.WriteAllText(report, JsonSerializer.Serialize(new { formatVersion = 1, rows }, new JsonSerializerOptions { WriteIndented = true }));
            Check(rows.Count == 3, "C121 new-game diagnostic captured all three heroes");
        }
        finally { (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before; System.IO.Directory.Delete(root, true); }
    }

    /// <summary>The phantom the scenario of the map 1 gives to Oleg (ARMY__03 3, WRK 212..29A): it appears, takes orders as any unit of the player, lives 7Fh × 8 updates and leaves its cell free.</summary>
    private void PhantomOfOleg()
    {
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), GameData.Read<SkirmishRules>("res://data/skirmish.json"));
        var phantom = battle.Phantoms.Single(); var start = phantom.Cell; double step = 1.0 / battle.Rules.TicksPerSecond;
        Check(phantom.Team == 0 && phantom.Record[3] == 0 && start == new Vector2I(13, 29) && phantom.Record[0x14] == 0xd8, $"B07 the phantom of Oleg stands at 13,29 and is about to appear ({start}, state {phantom.Record[0x14]:X2})");
        battle.Advance(step); Check(battle.IsVanishing(phantom), $"B07 it plays the vanishing backwards (state {phantom.Record[0x14]:X2})");
        int appeared = 1; while (battle.IsVanishing(phantom) && appeared < 200) { battle.Advance(step); appeared++; }
        Check(appeared < 200 && phantom.Alive, $"B07 it has appeared after {appeared} updates");
        var goal = start + new Vector2I(4, 0); int accepted = battle.Move([phantom.Id], goal); int walked = 0; while (phantom.Cell == start && walked < 200) { battle.Advance(step); walked++; }
        Check(accepted == 1 && phantom.Cell != start, $"B07 it walks by the order of the player ({accepted}, {start} → {phantom.Cell} after {walked})");
        int life = appeared + walked; while (phantom.Alive && life < 1200) { battle.Advance(step); life++; }
        Check(!phantom.Alive && life is >= 1000 and <= 1030, $"B07 it lives 7Fh × 8 updates (gone after {life})"); battle.Advance(step);   // he lies down at his own next turn (90EF)
        Check(phantom.Removed && phantom.Dying, "B07 it dies as any unit");
        for (int i = 0; i < 40; i++) battle.Advance(step);
        Check(!battle.Actors.Any(a => a.Alive && a.Id == phantom.Id) && !battle.Occupancy.Cells.Contains(phantom.Id), $"B07 its cells are free afterwards (alive {phantom.Alive}, cells {string.Join(' ', Enumerable.Range(0, battle.Occupancy.Cells.Length).Where(i => battle.Occupancy.Cells[i] == phantom.Id))}, actors {battle.Actors.Count(a => a.Alive && a.Id == phantom.Id)}, health {(sbyte)phantom.Record[0x19]}, motion {phantom.Record[0x2d]:X2})");
        var hero = battle.Hero; battle.Move([hero.Id], start); int way = 0; while (hero.Cell != start && way < 1500) { battle.Advance(step); way++; }
        Check(hero.Cell == start, $"B07 the leader passes through its first cell ({hero.Cell} after {way})");
    }
}
