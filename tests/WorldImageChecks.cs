using Godot;
using Northwind;

/// <summary>The image of the world (<see cref="WorldImage"/>, docs/port-saves.md). The mode «world-image»: a world runs, its image is written and read, and the two go on side by side; they must be equal in every field right after the load
/// and after more updates. IMAGE_MAP, IMAGE_AI (original, improved), IMAGE_AT (the updates before the image, a list) and IMAGE_ON (the updates after it) run longer ones.</summary>
public partial class TestRunner
{
    private void WorldImageChecks()
    {
        string Env(string name, string otherwise) => System.Environment.GetEnvironmentVariable(name) is { Length: > 0 } v ? v : otherwise;
        var maps = Env("IMAGE_MAP", "1,2,3,4,5,6,7,8,9,10,21,22").Split(',').Select(int.Parse); var ats = Env("IMAGE_AT", "150,600").Split(',').Select(int.Parse).ToArray(); int on = int.Parse(Env("IMAGE_ON", "300"));
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); var fresh = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); int previous = MapAssets.Current;
        try
        {
            foreach (int map in maps) foreach (string ai in Env("IMAGE_AI", "original,improved").Split(','))
            {
                MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")); int player = map == 7 ? 1 : map == 9 ? 2 : 0;
                using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates, SkirmishMain.CampaignRules(scenario, player)) { ImprovedAi = ai == "improved" }; SkirmishMain.StartTweaks(battle); battle.Recording = true;
                foreach (int at in ats)
                {
                    while (battle.UpdatesRun < at) battle.Advance(1 / 18.2);
                    var clock = System.Diagnostics.Stopwatch.StartNew(); byte[] image = WorldImage.Write(battle); double wrote = clock.Elapsed.TotalMilliseconds; int small = SkirmishSave.Deflate(image).Length; double packed = clock.Elapsed.TotalMilliseconds;
                    clock.Restart(); var twin = WorldImage.Read(image, fresh)!; double read = clock.Elapsed.TotalMilliseconds; string first = WorldImage.Differ(battle, twin);
                    var statics = WorldImage.SharedWithStatics(battle); Check(statics.Count == 0, $"Map {map}, {ai} AI: no static object of the game lies in the world unnamed ({string.Join(" | ", statics.Take(3))})");
                    var before = battle.UpdatesRun; string later = "";
                    for (int t = 0; t < on && later == ""; t++) { battle.Advance(1 / 18.2); twin.Advance(1 / 18.2); if (t % 100 == 99 || t == 0) { later = WorldImage.Differ(battle, twin); if (later != "") later = $"after {t + 1}: {later}"; } }
                    GD.Print($"IMAGE map {map} {ai} at {before}: {image.Length / 1024} KB, {small / 1024} KB packed, written in {wrote:F0} ms, packed in {packed - wrote:F0}, read in {read:F0} ms");
                    Check(first == "" && later == "", $"Map {map}, {ai} AI, the image at {before}: the read world is the same at once ({first}) and after {on} updates ({later})"); twin.Dispose();
                }
            }
        }
        finally { MapAssets.Current = previous; }
        if (Env("IMAGE_MAP", "1").Split((char)44).Contains("1")) { WorldImageFileChecks(templates); WorldImageBuildChecks(templates); }
    }

    /// <summary>The save of a player who has played an OLDER BUILD of the game (tests/fixtures/world-image.sav: map 2, the player's orders, 700 updates): this build has to take its image, and the world of the image has to be that of the
    /// journal run by this build, at once and further on. A build that refuses it makes every player wait for the journal once, so that is a decision: a new field is marked <see cref="ImageDefaultAttribute"/> when nothing (0, null, empty) is
    /// its value in an older world, else IMAGE_SAVE=write makes the file anew. The same command after a change of the MEANING of a field (the two worlds differ here), together with WorldImage.Epoch.</summary>
    private void WorldImageBuildChecks(TemplatesData templates)
    {
        const string File = "res://tests/fixtures/world-image.sav"; int previous = MapAssets.Current; MapAssets.Current = 2; string path = ProjectSettings.GlobalizePath(File);
        try
        {
            var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")); MapData Map() => GameData.Read<MapData>(MapAssets.Path("map.json"));
            if (System.Environment.GetEnvironmentVariable("IMAGE_SAVE") == "write")
            {
                using var battle = new Skirmish(Map(), scenario, templates, SkirmishMain.CampaignRules(scenario, 0)); SkirmishMain.StartTweaks(battle); battle.Recording = true; var place = CampaignEpisode.Load().PlaceOf(2)!.Value; battle.CampaignPlace = ((byte)place.X, (byte)place.Y);
                for (int t = 0; t < 700; t++)
                {
                    if (t % 100 == 50) { var men = battle.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure).Select(a => a.Id).ToArray(); battle.Move(men, battle.Hero.Cell + new Vector2I(t % 200 == 50 ? 6 : -4, t / 100)); }
                    battle.Advance(1 / 18.2);
                }
                battle.Sounds.Clear(); battle.SyncObjectPool(); System.IO.File.WriteAllBytes(path, SkirmishSave.Pack(SkirmishSave.Capture(battle, "", 2, image: true))); GD.Print($"IMAGE save written: {new System.IO.FileInfo(path).Length} bytes");
            }
            var data = SkirmishSave.Unpack(System.IO.File.ReadAllBytes(path)); Skirmish Load(SkirmishSave.Data d) => SkirmishSave.Restore(d, Map(), scenario, templates, SkirmishMain.StartTweaks);
            using var image = Load(data); Check(image.LoadedFromImage, $"The image of an older build is taken ({WorldImage.Refused}; docs/world-image-versions.md says what to do)");
            using var journal = Load(data with { Image = null }); image.SyncObjectPool(); journal.SyncObjectPool(); journal.Sounds.Clear(); string[] without = [.. WorldImage.OfReplay, "<CampaignFile>k__BackingField"];
            string way = WorldImage.Differ(image, journal, without); Check(way == "" && image.UpdatesRun == 700, $"The world of the older image is that of its journal in this build ({way})");
            for (int t = 0; t < 300; t++) { image.Advance(1 / 18.2); journal.Advance(1 / 18.2); }
            way = WorldImage.Differ(image, journal, without); Check(way == "", $"The two are the same after 300 updates more ({way})");
            // An image that names a field this build does not have: the sum agrees, the shape does not.
            byte[] bytes = SkirmishSave.Inflate(data.Image!), name = System.Text.Encoding.UTF8.GetBytes("<OldPits>k__"); int at = bytes.AsSpan().IndexOf(name); bytes[at + 1] = (byte)'X'; int sum = WorldImage.Format.Length + 1 + 32;
            System.Security.Cryptography.SHA256.HashData(bytes.AsSpan(sum + 32)).CopyTo(bytes, sum); using var other = Load(data with { Image = SkirmishSave.Deflate(bytes) });
            Check(!other.LoadedFromImage && WorldImage.Refused.Contains("XldPits") && WorldImage.Differ(other, journal, without) != "" && other.UpdatesRun == 700, $"An image with a field this build does not have is refused, the journal runs ({WorldImage.Refused})");
        }
        finally { MapAssets.Current = previous; }
    }

    /// <summary>A world of another check, as it stands there: written, read and run <paramref name="on"/> updates beside the first one ("" when the two stay the same). The tables of the armies are read anew, as in a load.</summary>
    private static string ImageTwin(Skirmish battle, int on = 100)
    {
        try
        {
            using var twin = WorldImage.Read(WorldImage.Write(battle), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), battle.Rules)!; string file = twin.CampaignFile is { } name && System.IO.File.Exists(name) ? Skirmish.TempFile() : "";
            if (file != "") { System.IO.File.Copy(twin.CampaignFile!, file, true); twin.CampaignFile = file; }   // the scripts write into the file of the campaign: each world its own
            string way = WorldImage.Differ(battle, twin, "<CampaignFile>k__BackingField"); if (way != "") return $"at once: {way}";
            for (int t = 0; t < on; t++) { battle.Advance(1 / 18.2); twin.Advance(1 / 18.2); }
            way = WorldImage.Differ(battle, twin, "<CampaignFile>k__BackingField"); if (file != "") System.IO.File.Delete(file); return way == "" ? "" : $"after {on}: {way}";
        }
        catch (Exception e) { return $"{e.GetType().Name} {e.Message}"; }
    }
    /// <summary>The image in the file of the save: a good one is read, a broken one or one of another build runs the journal, a save of the version 8 has none; the hash tables keep their holes.</summary>
    private void WorldImageFileChecks(TemplatesData templates)
    {
        int previous = MapAssets.Current; MapAssets.Current = 1; string path = Skirmish.TempFile();
        try
        {
            var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")); MapData Map() => GameData.Read<MapData>(MapAssets.Path("map.json"));
            using var battle = new Skirmish(Map(), scenario, templates, SkirmishMain.CampaignRules(scenario, 0)); SkirmishMain.StartTweaks(battle); battle.Recording = true; var place = CampaignEpisode.Load().PlaceOf(1)!.Value; battle.CampaignPlace = ((byte)place.X, (byte)place.Y);
            for (int t = 0; t < 200; t++) { if (t == 50) battle.Move([battle.Hero.Id], battle.Hero.Cell + new Vector2I(3, 0)); battle.Advance(1 / 18.2); }
            for (int n = 0; n < 100; n++) battle.LostLeaderEntries.Add((byte)n); foreach (int n in new[] { 7, 50, 3, 99 }) battle.LostLeaderEntries.Remove((byte)n);   // the holes: 99, 3, 50, 7 are taken again in this order
            battle.SyncObjectPool(); var data = SkirmishSave.Capture(battle, "", 1, image: true); SkirmishSave.Write(path, data, battle); var read = SkirmishSave.Read(path);
            Skirmish Load(SkirmishSave.Data d) => SkirmishSave.Restore(d, Map(), scenario, templates, SkirmishMain.StartTweaks);
            using var loaded = Load(read); string way = WorldImage.Differ(battle, loaded, "<CampaignFile>k__BackingField"); Check(loaded.LoadedFromImage && way == "", $"The world of the file is the one that was saved ({way})");
            Check(loaded.Journal.Count == battle.Journal.Count && loaded.Recording && loaded.SearchCuts.SequenceEqual(battle.SearchCuts), "The journal goes on after the image");
            foreach (byte n in new byte[] { 200, 201, 202, 203, 204 }) { battle.LostLeaderEntries.Add(n); loaded.LostLeaderEntries.Add(n); }
            Check(battle.LostLeaderEntries.SequenceEqual(loaded.LostLeaderEntries) && battle.LostLeaderEntries.All(loaded.LostLeaderEntries.Contains) && !loaded.LostLeaderEntries.Contains(7), "A table with holes is filled again in the same order");
            byte[] image = SkirmishSave.Inflate(read.Image!); image[image.Length / 2] ^= 1; using var broken = Load(read with { Image = SkirmishSave.Deflate(image) }); image[image.Length / 2] ^= 1; image[5] ^= 1; using var other = Load(read with { Image = SkirmishSave.Deflate(image) });
            using var cut = Load(read with { Image = read.Image![..(read.Image!.Length / 2)] });
            Check(new[] { broken, other, cut }.All(b => !b.LoadedFromImage && b.UpdatesRun == battle.UpdatesRun), "A broken image, that of another build and a cut one: the journal runs again");
            battle.LostLeaderEntries.Clear(); battle.Sounds.Clear(); broken.SyncObjectPool(); way = WorldImage.Differ(battle, broken, [.. WorldImage.OfReplay, "<LostLeaderEntries>k__BackingField", "<CampaignFile>k__BackingField"]);
            Check(way == "", $"The world of the journal is the one that was saved ({way})");
            byte[] old = SkirmishSave.Inflate(SkirmishSave.Pack(read with { Image = null }))[..^4]; BitConverter.TryWriteBytes(old, 8); var eighth = SkirmishSave.Unpack(SkirmishSave.Deflate(old)); using var past = Load(eighth); past.SyncObjectPool();
            var rules8 = System.Text.Json.JsonSerializer.Deserialize<SkirmishRules>(read.RulesJson)!; rules8.OldLoad = rules8.OldSurrender = rules8.OldRetreat = rules8.OldDragonFire = rules8.OldLeave = rules8.OldFallenBlows = rules8.OldPanelOrders = rules8.OldHordeOre = rules8.OldPlayerMaps = rules8.OldAiMaps = rules8.OldHermitThings = rules8.OldSiege = rules8.OldBuildEvents = rules8.OldBeaten = rules8.OldMoveCell = rules8.OldMutiny = rules8.OldTurnOrder = rules8.OldTaxes = rules8.OldLesserTurns = rules8.OldAbsence = rules8.OldOwners = rules8.NorthRecruits = rules8.OldHermits = rules8.OldHandOver = rules8.OldDeathTurn = rules8.OldHermitLand = rules8.OldBirdFlow = rules8.OldLostShot = rules8.OldBeastState = rules8.OldFirstTurn = rules8.OldEffectPass = rules8.OldPits = rules8.OldCircles = rules8.OldWars = rules8.OldVoice = true; using var same = Load(read with { Image = null, RulesJson = System.Text.Json.JsonSerializer.Serialize(rules8) }); same.SyncObjectPool();
            Check(eighth.Image == null && !past.LoadedFromImage && past.UpdatesRun == battle.UpdatesRun && past.Rules.OldLoad && WorldImage.Differ(same, past) == "", "A save of the version 8 has no image: its journal runs, in the map loaded the old way");
            for (int version = 10; version <= SkirmishSave.Version; version++)   // every version before this one gets the old rules that came after it, this one none
            {
                byte[] made = SkirmishSave.Inflate(SkirmishSave.Pack(read with { Image = null })); BitConverter.TryWriteBytes(made, version);
                var r = System.Text.Json.JsonSerializer.Deserialize<SkirmishRules>(SkirmishSave.Unpack(SkirmishSave.Deflate(made)).RulesJson)!;
                Check((r.OldOwners, r.NorthRecruits, r.OldHermits, r.OldHandOver, r.OldDeathTurn, r.OldHermitLand, r.OldBirdFlow, r.OldLostShot, r.OldBeastState, r.OldFirstTurn, r.OldEffectPass, r.OldPits, r.OldCircles, r.OldWars, r.OldVoice, r.OldLesserTurns, r.OldTaxes, r.OldTurnOrder, r.OldMutiny, r.OldMoveCell, r.OldBeaten, r.OldBuildEvents, r.OldSiege, r.OldHermitThings, r.OldAiMaps, r.OldPlayerMaps, r.OldHordeOre, r.OldPanelOrders, r.OldFallenBlows, r.OldLeave, r.OldDragonFire, r.OldRetreat, r.OldSurrender) == (version < 11, version < 12, version < 13, version < 14, version < 15, version < 15, version < 16, version < 16, version < 16, version < 16, version < 16, version < 16, version < 17, version < 18, version < 19, version < 21, version < 22, version < 23, version < 24, version < 25, version < 26, version < 27, version < 28, version < 29, version < 30, version < 31, version < 32, version < 33, version < 34, version < 35, version < 36, version < 37, version < 38), $"A save of the version {version} keeps the rules it was played with");
            }
        }
        finally { MapAssets.Current = previous; System.IO.File.Delete(path); }
    }
}
