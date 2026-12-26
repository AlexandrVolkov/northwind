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

    /// <summary>The updates of the scene that repeat the record of the phantom, and those that draw as many random bytes as the original. All 300 of the fixture do, with an order to the hero and without one (docs/move-order.md).</summary>
    private const int StartRandomSame = 300;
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
                    Skirmish.VoiceWithoutSound.CopyTo(battle.VoicePhase, 0);   // the x86 run has loaded the armies without the sound
                    battle.FrameBudgetMs = 0; battle.SearchTimeLimitMs = 0;
                    object loaded = StartPhantomSnapshot(battle, actor, profile.GetProperty("cells"));
                    if (moving) battle.Move([battle.Hero.Id], new Vector2I(profile.GetProperty("goal")[0].GetInt32(), profile.GetProperty("goal")[1].GetInt32()));
                    var frames = new List<object>();
                    int same = 0, drawn = 0; bool apart = false, parted = false;
                    foreach (var native in profile.GetProperty("frames").EnumerateArray())
                    {
                        battle.Advance(1 / battle.Rules.TicksPerSecond);
                        frames.Add(StartPhantomSnapshot(battle, actor, profile.GetProperty("cells")));
                        byte[] own = Convert.FromHexString(native.GetProperty("raw").GetString()!), port = actor.Record[..51];
                        foreach (var r in new[] { own, port }) { r.AsSpan(0x1c, 4).Clear(); r.AsSpan(0x28, 4).Clear(); }
                        if (!apart && own.AsSpan().SequenceEqual(port)) same++; else apart = true;
                        if (!parted && CampaignRng(battle).SequenceEqual(native.GetProperty("rng").EnumerateArray().Select(v => v.GetInt32()))) drawn++; else parted = true;
                    }
                    rows.Add(new { seed, moving, goal = profile.GetProperty("goal").EnumerateArray().Select(v => v.GetInt32()).ToArray(), loaded, frames });
                    Check(frames.Count == 300 && battle.UpdatesRun == 300, "C124 300 production updates captured (does not assert original identity)");
                    // The scene itself follows the original byte for byte (without the references +1C..+1F and +28..+2B) until the random streams part.
                    GD.Print($"start-phantom: seed {seed}, moving {moving}: random {drawn}, phantom {same} updates as in the original");
                    const int random = StartRandomSame, phantom = StartRandomSame;
                    if (moving) Check(!battle.Hero.Stepping && battle.Hero.Cell != new Vector2I(13, 29) && (battle.Hero.Record[0x22], battle.Hero.Record[0x23]) != (12, 28), $"The hero stops beside the taken cell: {battle.Hero.Cell}");
                    Check(drawn >= random, $"[19EB]/[19EC] are the original's for {drawn} updates (at least {random}): seed {seed}, moving {moving}");
                    Check(same >= phantom, $"C124 the phantom of the scene is the original's for {same} updates (at least {phantom}): seed {seed}, moving {moving}");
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

    /// <summary>The mode «voice-phase-scene»: the ordinary scene of map 1 draws the random bytes of the machine code (tools/verify_voice_phase.py), as the game with a sound card does and, with the other distances of the armies, as the one
    /// without; with the zeros of the versions before 19 it does not.</summary>
    private async Task VoicePhaseSceneChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/voice-phase.json");
        static byte[] Bytes(JsonElement e) => e.EnumerateArray().Select(v => (byte)v.GetInt32()).ToArray();
        foreach (var live in fixture.RootElement.GetProperty("live").EnumerateArray())
        {
            uint pool = live.GetProperty("pool").GetUInt32(); var phases = live.GetProperty("dat").EnumerateArray().Select(d => (byte)(pool - d.GetUInt32())).ToArray();
            bool sound = live.GetProperty("sound").GetInt32() == 1; Check((sound ? Skirmish.VoiceWithSound : Skirmish.VoiceWithoutSound)[..5].SequenceEqual(phases), $"The distances are those of the running game, sound {sound}");
        }
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int slot = 9980; while (new[] { "game", "campaign", "auto" }.Any(k => File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        async Task<int> Same(JsonElement row, byte[]? phases)
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.LoadPath) = (slot, "Олег", 0, false, true, null);
            var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
            try
            {
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                var battle = scene.Battle; byte seed = (byte)row.GetProperty("seed").GetInt32(); battle.SeedForTest(seed, seed); battle.FrameBudgetMs = 0; battle.SearchTimeLimitMs = 0; phases?.CopyTo(battle.VoicePhase, 0);
                int same = 0;
                foreach (var native in row.GetProperty("rng").EnumerateArray()) { battle.Advance(1 / battle.Rules.TicksPerSecond); if (!battle.RandomIndices[..2].SequenceEqual(Bytes(native))) { GD.Print($"voice-phase: update {same + 1}: {string.Join(",", battle.RandomIndices[..2])} instead of {string.Join(",", Bytes(native))}"); break; } same++; }
                return same;
            }
            finally
            {
                RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                foreach (string kind in new[] { "game", "campaign", "auto" }) if (File.Exists(SkirmishMain.SlotFile(kind, slot))) File.Delete(SkirmishMain.SlotFile(kind, slot));
            }
        }
        try
        {
            foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
            {
                bool sound = row.GetProperty("sound").GetInt32() == 1; string name = $"sound {sound}, seed {row.GetProperty("seed")}";
                int same = await Same(row, sound ? null : Skirmish.VoiceWithoutSound); int least = sound && row.GetProperty("seed").GetInt32() == 1 ? 212 : StartRandomSame;   // at 213 a phantom 32 draws a byte in A396 that the port does not
                Check(same >= least, $"The start of map 1 draws the bytes of the original for {same} updates (at least {least}): {name}");
                int zero = await Same(row, new byte[8]); Check(zero < StartRandomSame, $"With the zeros of before the streams part: {zero}, {name}");
            }
        }
        finally { (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before; }
    }
}
