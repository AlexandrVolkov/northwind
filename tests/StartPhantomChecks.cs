using Godot;
using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private sealed class StartPhantomTape(JsonElement stage) : IPhantomWorld
    {
        public readonly byte[] Record = Convert.FromHexString(stage.GetProperty("before").GetString()!);
        public bool PrefixMatches = true;
        private void Expect(string key) => PrefixMatches &= Convert.ToHexStringLower(Record) == stage.GetProperty(key).GetString();
        private void Restore(string key) => Convert.FromHexString(stage.GetProperty(key).GetString()!).CopyTo(Record, 0);
        public void Redraw() { Expect("redraw"); Restore("prefix"); }
        public void Vitals() { Expect("prefix"); Restore("vitals"); }
        public void UnitStep() { Expect("vitals"); Restore("unit"); }
        public void Appearance(byte army) => throw new InvalidDataException();
        public byte Random() => throw new InvalidDataException();
    }

    private void StartPhantomChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/start-phantom.json");
        foreach (var profile in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            int count = 0, first = -1;
            foreach (var stage in profile.GetProperty("stages").EnumerateArray())
            {
                var world = new StartPhantomTape(stage);
                OriginalPhantom.Update(world, world.Record);
                byte al = OriginalPhantom.Continuation(world.Record, stage.GetProperty("al_before").GetByte());
                if ((!world.PrefixMatches || Convert.ToHexStringLower(world.Record) != stage.GetProperty("after").GetString()
                    || al != stage.GetProperty("al_after").GetByte()) && first < 0) first = count;
                count++;
            }
            Check(count == 300 && first < 0, $"C124 WRK prefix/continuation with recorded native FS results: seed {profile.GetProperty("seed")}, moving {profile.GetProperty("moving")}, {count} updates, mismatch {first}");
        }
    }

    private static string StartPhantomTag(Skirmish battle, uint reference)
    {
        if (reference == 0) return "";
        var record = battle.RecordOf(reference); // native target reads can still resolve an unlinked dead record
        return record == null ? $"unresolved:{reference}" : $"{record[3]}:{record[0]}:{record[14]}";
    }

    private static object StartPhantomSnapshot(Skirmish battle, SkirmishActor actor, JsonElement cells)
    {
        var occupancy = new List<string>();
        for (int p = 0; p < 3; p++) foreach (var cell in cells.EnumerateArray())
        {
            int index = p * battle.Map.Width * battle.Map.Height + cell[1].GetInt32() * battle.Map.Width + cell[0].GetInt32();
            occupancy.Add(StartPhantomTag(battle, battle.Occupancy.Cells[index]));
        }
        return new
        {
            raw = Convert.ToHexStringLower(actor.Record.AsSpan(0, 51)),
            hero = new uint[] { RevisitU(battle.Hero.Record, 4), RevisitU(battle.Hero.Record, 8), battle.Hero.Record[25] },
            target = StartPhantomTag(battle, RevisitU(actor.Record, 28)),
            active = battle.Actors.Contains(actor) && !actor.Removed,
            occupancy, rng = CampaignRng(battle), time = battle.WorldTime
        };
    }

    private const int StartPhantomSame = 60;
    private async Task StartPhantomSceneChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/start-phantom.json");
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
            GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int slot = 9970; while (new[] { "game", "campaign", "auto" }.Any(k => File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        var rows = new List<object>();
        try
        {
            foreach (var profile in fixture.RootElement.GetProperty("rows").EnumerateArray())
            {
                int seed = profile.GetProperty("seed").GetInt32(); bool moving = profile.GetProperty("moving").GetBoolean();
                (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
                    GameSession.NewGame, GameSession.LoadPath) = (slot, "Олег", 0, false, true, null);
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>();
                scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
                try
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    var battle = scene.Battle;
                    Check(scene.ReadyToPlay && !battle.Rules.TestMode, "C124 ordinary map 1 scene ready");
                    var actor = battle.Phantoms.Single(a => a.Source.TemplateIndex == 3 && a.Record[3] == 0);
                    var catalog = (OriginalTerrainCatalog)typeof(Skirmish).GetField("_terrainCatalog",
                        System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.GetValue(battle)!;
                    catalog.RandomIndex = catalog.SecondaryIndex = (byte)seed;
                    battle.FrameBudgetMs = 0; battle.SearchTimeLimitMs = 0;
                    object loaded = StartPhantomSnapshot(battle, actor, profile.GetProperty("cells"));
                    if (moving) battle.Move([battle.Hero.Id], new Vector2I(profile.GetProperty("goal")[0].GetInt32(), profile.GetProperty("goal")[1].GetInt32()));
                    var frames = new List<object>();
                    int same = 0; bool apart = false;
                    foreach (var native in profile.GetProperty("frames").EnumerateArray())
                    {
                        battle.Advance(1 / battle.Rules.TicksPerSecond);
                        frames.Add(StartPhantomSnapshot(battle, actor, profile.GetProperty("cells")));
                        byte[] own = Convert.FromHexString(native.GetProperty("raw").GetString()!), port = actor.Record[..51];
                        foreach (var r in new[] { own, port }) { r.AsSpan(0x1c, 4).Clear(); r.AsSpan(0x28, 4).Clear(); }
                        if (!apart && own.AsSpan().SequenceEqual(port)) same++; else apart = true;
                    }
                    rows.Add(new { seed, moving, goal = profile.GetProperty("goal").EnumerateArray().Select(v => v.GetInt32()).ToArray(), loaded, frames });
                    Check(frames.Count == 300 && battle.UpdatesRun == 300, "C124 300 production updates captured (does not assert original identity)");
                    // The scene itself follows the original byte for byte (without the references +1C..+1F and +28..+2B) until the random streams part.
                    Check(same >= StartPhantomSame, $"C124 the phantom of the scene is the original's for {same} updates (at least {StartPhantomSame}): seed {seed}, moving {moving}");
                }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
                foreach (string kind in new[] { "game", "campaign", "auto" })
                    if (File.Exists(SkirmishMain.SlotFile(kind, slot))) File.Delete(SkirmishMain.SlotFile(kind, slot));
            }
            string path = ProjectSettings.GlobalizePath("res://build/start-phantom-scene.json");
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            File.WriteAllText(path, JsonSerializer.Serialize(new { rows }));
            Check(rows.Count == 6, "C124 all six production diagnostics written");
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
                GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
        }
    }
}
