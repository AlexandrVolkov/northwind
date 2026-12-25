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
        if (Env("IMAGE_MAP", "1").Split((char)44).Contains("1")) WorldImageFileChecks(templates);
    }

    /// <summary>A world of another check, as it stands there: written, read and run <paramref name="on"/> updates beside the first one ("" when the two stay the same). The tables of the armies are read anew, as in a load.</summary>
    private static string ImageTwin(Skirmish battle, int on = 100)
    {
        try
        {
            using var twin = WorldImage.Read(WorldImage.Write(battle), GameData.Read<TemplatesData>("res://assets/imported/templates.json"))!; string file = twin.CampaignFile is { } name && System.IO.File.Exists(name) ? Skirmish.TempFile() : "";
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
            var rules8 = System.Text.Json.JsonSerializer.Deserialize<SkirmishRules>(read.RulesJson)!; rules8.OldLoad = rules8.OldOwners = rules8.NorthRecruits = rules8.OldHermits = rules8.OldHandOver = rules8.OldDeathTurn = rules8.OldHermitLand = rules8.OldBirdFlow = rules8.OldLostShot = rules8.OldBeastState = rules8.OldFirstTurn = rules8.OldEffectPass = rules8.OldPits = true; using var same = Load(read with { Image = null, RulesJson = System.Text.Json.JsonSerializer.Serialize(rules8) }); same.SyncObjectPool();
            Check(eighth.Image == null && !past.LoadedFromImage && past.UpdatesRun == battle.UpdatesRun && past.Rules.OldLoad && WorldImage.Differ(same, past) == "", "A save of the version 8 has no image: its journal runs, in the map loaded the old way");
            for (int version = 10; version <= SkirmishSave.Version; version++)   // every version before this one gets the old rules that came after it, this one none
            {
                byte[] made = SkirmishSave.Inflate(SkirmishSave.Pack(read with { Image = null })); BitConverter.TryWriteBytes(made, version);
                var r = System.Text.Json.JsonSerializer.Deserialize<SkirmishRules>(SkirmishSave.Unpack(SkirmishSave.Deflate(made)).RulesJson)!;
                Check((r.OldOwners, r.NorthRecruits, r.OldHermits, r.OldHandOver, r.OldDeathTurn, r.OldHermitLand, r.OldBirdFlow, r.OldLostShot, r.OldBeastState, r.OldFirstTurn, r.OldEffectPass, r.OldPits) == (version < 11, version < 12, version < 13, version < 14, version < 15, version < 15, version < 16, version < 16, version < 16, version < 16, version < 16, version < 16), $"A save of the version {version} keeps the rules it was played with");
            }
        }
        finally { MapAssets.Current = previous; System.IO.File.Delete(path); }
    }
}
