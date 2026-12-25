using Godot;
using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private sealed class CampaignClockWorld : StubActionWorld
    {
        public CampaignClockWorld() : base("C123 clock services") { }
        public readonly byte[] Data = new byte[65536];
        public override byte[] Ds => Data;
        public override byte Fs10 { get; set; }
        public override uint Fs17F { get; set; }
        public override void Call(uint address, ActionRegs regs)
        {
            if (address is not (0x9e7d or 0xc06e or 0xc0a4))
                throw new InvalidDataException($"C123 unexpected clock service {address:X}");
        }
    }

    private sealed class CampaignTimeCatchup : ICampaignCatchupWorld
    {
        public uint Time, Steps;
        public void Casualties(uint loss, int army) => throw new InvalidDataException();
        public void ResetMission() { }
        public void System(byte army, byte mode) { }
        public void RunWorld(uint steps) { Time += steps; Steps += steps; }
    }

    private void CampaignTimeChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-time.json");
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            var start = row.GetProperty("events").EnumerateArray()
                .Where(e => e.GetProperty("address").GetUInt32() == 0x11087).ToArray();
            var after = row.GetProperty("after");
            bool clocks = true;
            if (start.Length != 0)
            {
                var state = start.Single().GetProperty("state");
                var world = new CampaignClockWorld(); var d = world.Data;
                d[0x1c4e] = 1;
                Put32(d, 0x1ca9, state.GetProperty("time").GetUInt32());
                d[0x19e8] = state.GetProperty("wind_tick").GetByte();
                d[0x19e9] = state.GetProperty("running_tick").GetByte();
                world.Fs10 = state.GetProperty("fs_tick").GetByte();
                var cycle = new OriginalObjectCycle
                {
                    Countdown = state.GetProperty("countdown").GetByte(),
                    Tick = state.GetProperty("tick").GetByte(), FsTick = world.Fs10
                };
                int visits = 0, steps = start[0].GetProperty("eax").GetInt32();
                for (int n = 0; n < steps; n++)
                {
                    if (cycle.Countdown == 1) visits++;
                    // Only the clock/gate contract is replayed here, not the loaded map's objects/RNG.
                    cycle.Step(true, [], [], (_, _) => throw new InvalidDataException(), _ => throw new InvalidDataException());
                    OriginalUnitActions.F9BF9(world, new ActionRegs());
                }
                clocks = RevisitU(d, 0x1ca9) == after.GetProperty("time").GetUInt32()
                    && world.Fs17F == after.GetProperty("fs_time").GetUInt32()
                    && cycle.FsTick == after.GetProperty("fs_tick").GetByte()
                    && cycle.Tick == after.GetProperty("tick").GetByte()
                    && cycle.Countdown == after.GetProperty("countdown").GetByte()
                    && d[0x19e8] == after.GetProperty("wind_tick").GetByte()
                    && d[0x19e9] == after.GetProperty("running_tick").GetByte()
                    && visits == row.GetProperty("hits").GetProperty("42D4").GetInt32();
            }
            if (row.GetProperty("kind").GetString() == "arrival" && row.GetProperty("steps").ValueKind != JsonValueKind.Null)
            {
                uint away = row.GetProperty("steps").GetUInt32();
                var world = new CampaignTimeCatchup(); uint budget = away, time = 10_000;
                if (away > 0) OriginalCampaignCatchup.Away(new byte[OriginalCampaignRegions.Region], [], [], 0,
                    ref budget, ref time, 0, 1, 0, (byte)row.GetProperty("player").GetInt32(), world);
                clocks &= time + world.Time == after.GetProperty("time").GetUInt32()
                    && budget == after.GetProperty("budget").GetUInt32();
            }
            Check(clocks, $"C123 clock/catch-up contract: {row.GetProperty("kind")} map {row.GetProperty("map")} / {row.GetProperty("steps")}");
        }
    }

    private static int[] CampaignRng(Skirmish battle)
    {
        var catalog = (OriginalTerrainCatalog)typeof(Skirmish).GetField("_terrainCatalog",
            System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.GetValue(battle)!;
        return [catalog.RandomIndex, catalog.SecondaryIndex];
    }

    /// <summary>An update is two world steps with one walk of the objects: the steps alone, or the updates that begin with the second step, give the same world.</summary>
    private void ClockStepChecks()
    {
        var single = typeof(Skirmish).GetMethod("SingleStep", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!;
        using var whole = CreateFundedSkirmish(); using var steps = CreateFundedSkirmish(); using var shifted = CreateFundedSkirmish(); double dt = 1 / whole.Rules.TicksPerSecond;
        void Single(Skirmish b) => single.Invoke(b, [dt]);
        for (int i = 0; i < 300; i++) whole.Advance(dt); for (int i = 0; i < 600; i++) Single(steps);
        Single(shifted); Check(shifted.HalfStep && shifted.Clock.Counters == new WorldClock(1, 1, 1, 1), $"[1C4F]: the first step walks the objects ({shifted.Clock})"); for (int i = 0; i < 299; i++) shifted.Advance(dt);
        Check(shifted.HalfStep && shifted.Clock.Counters == new WorldClock(599, 599 & 255, 599 & 255, 300 & 255), $"The phase stays for the rest of the map ({shifted.Clock})"); Single(shifted);
        string world = WorldFingerprint(whole); Check(whole.Clock.Counters == new WorldClock(600, 600 & 255, 600 & 255, 300 & 255) && !whole.HalfStep, $"300 updates are 600 steps ({whole.Clock})");
        Check(WorldFingerprint(steps) == world && steps.Clock == whole.Clock, "600 single steps give the same world"); Check(WorldFingerprint(shifted) == world && shifted.Clock == whole.Clock, "The updates shifted by a step give the same world");
    }
    private async Task CampaignTimeSceneChecks()
    {
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
            GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int slot = 9960;
        while (new[] { "game", "campaign", "auto" }.Any(k => File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        var rows = new List<object>(); using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-time.json"); var nativeRows = fixture.RootElement.GetProperty("rows").EnumerateArray().ToArray();
        try
        {
            for (int player = 0; player < 3; player++)
            {
                (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
                    GameSession.NewGame, GameSession.LoadPath) = (slot, new[] { "Олег", "Игорь", "Эйрик" }[player], player, false, true, null);
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>();
                scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
                try
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    Check(scene.ReadyToPlay && !scene.Battle.Rules.TestMode, "C123 ordinary hero scene ready");
                    var rngLoaded = CampaignRng(scene.Battle); uint counter = scene.Campaign.Counter;
                    scene.Campaign.Advance(5, (byte)player);
                    uint advanceCounter = scene.Campaign.Counter; var rngAdvance = CampaignRng(scene.Battle);
                    scene.Campaign.Counter = counter; // the independent Advance(5) probe must not advance the transition's input
                    for (int i = 0; i < 7; i++) scene.Battle.Advance(1 / scene.Battle.Rules.TicksPerSecond);
                    int from = MapAssets.Current, target = new[] { 2, 8, 8 }[player];
                    var here = scene.Battle.CampaignPlace!.Value; var there = CampaignEpisode.Load().PlaceOf(target)!.Value;
                    int direction = new[] { 0, 2, 4, 6 }.First(k =>
                        (here.X + OriginalCampaignExit.Steps[k].Dx, here.Y + OriginalCampaignExit.Steps[k].Dy) == (there.X, there.Y));
                    var edge = WalkEdge(scene.Battle, direction, target) ?? throw new InvalidDataException("C123 edge unavailable");
                    Put32(scene.Battle.Hero.Record, 4, edge.X);
                    Put32(scene.Battle.Hero.Record, 8, edge.Y);
                    var left = scene.Battle.Clock; bool crossed = scene.CheckBorderCrossing(); var battle = scene.Battle; var came = battle.Clock;
                    var native = nativeRows.First(r => r.GetProperty("kind").GetString() == "arrival" && r.GetProperty("player").GetInt32() == player && r.GetProperty("hits").GetProperty("2D9E").GetInt32() == 1 && r.GetProperty("hits").GetProperty("10E19").GetInt32() == 0 && r.GetProperty("hits").GetProperty("11087").GetInt32() == 1);
                    int Grown(string key) => (int)(native.GetProperty("after").GetProperty(key).GetInt64() - native.GetProperty("before").GetProperty(key).GetInt64());
                    Check(left.Time == 14 && came.Counters == new WorldClock(left.Time + 5, (byte)(left.Wind + 5), (byte)(left.Running + 5), (byte)(left.Objects + 3)) && battle.HalfStep && battle.UpdatesRun == 3, $"C123: 11087(5) goes on with the clock of the left map: {left} → {came}, half {battle.HalfStep}, walks {battle.UpdatesRun}");
                    Check(native.GetProperty("after").GetProperty("countdown").GetInt32() == 2 && native.GetProperty("hits").GetProperty("42D4").GetInt32() == 3 && Grown("tick") == 3 && Grown("running_tick") == 5 && Grown("wind_tick") == 5, $"C123: so does the machine code ({native.GetProperty("before")} → {native.GetProperty("after")})");
                    var data = SkirmishSave.Unpack(SkirmishSave.Pack(SkirmishSave.Capture(battle, "", MapAssets.Current))); Skirmish Load(SkirmishSave.Data d) => SkirmishSave.Restore(d, GameData.Read<MapData>(MapAssets.Path("map.json")), GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), SkirmishMain.StartTweaks);
                    using (var again = Load(data)) Check(again.Clock == came && again.HalfStep && WorldFingerprint(again) == WorldFingerprint(battle), $"The save of the version 6 repeats the arrival with the clock ({again.Clock})");
                    using (var older = Load(data with { Clock = null })) Check(older.Clock.Time == 4 && !older.HalfStep && older.UpdatesRun == 2, $"A save of the version 5 (no clock) repeats its four steps from 0 ({older.Clock})");
                    Check(crossed && MapAssets.Current == target, "C123 first arrival diagnostic captured");
                    Check(CampaignRng(battle)[1] < 50, $"11087 calls neither 11B4E (ten bytes of 9E55 a step) nor 12383: {string.Join("/", CampaignRng(battle))} after the five steps");
                    rows.Add(new { player, from, map = MapAssets.Current, rngLoaded, rngAdvance,
                        campaignBefore = counter, campaignAfterAdvance5 = advanceCounter,
                        arrivalUpdates = battle.UpdatesRun, arrivalTime = battle.WorldTime, rngAfterArrival = CampaignRng(battle) });
                    // The leader comes without a settlement: the census gives him alone 2000 = 7D0h, just above the gate 7CFh of the loot search (DA7F, 902F).
                    var hero = battle.Hero; uint atFirst = battle.AiStrength((byte)player); battle.Stop([hero.Id]); void Updates(int n) { for (int i = 0; i < n; i++) { hero.Record[0x19] = 100; battle.Advance(1 / battle.Rules.TicksPerSecond); } }
                    Updates(40); uint later = battle.AiStrength((byte)player); battle.Stop([hero.Id]); byte thing = 0x0a; int free = Array.IndexOf(battle.Inventory.ToArray(), (byte)0); int had = battle.Inventory.ToArray().Count(c => c == thing);
                    battle.Inventory[free] = thing; var kept = battle.Inventory.ToArray(); for (int i = 0; i < kept.Length; i++) if (i != free) battle.Inventory[i] = 0;
                    var home = hero.Cell; int Far(Vector2I c) => Math.Max(Math.Abs(c.X - home.X), Math.Abs(c.Y - home.Y));
                    var at = Enumerable.Range(-4, 9).SelectMany(y => Enumerable.Range(-4, 9).Select(x => home + new Vector2I(x, y))).Where(c => Far(c) is 3 or 4 && battle.Inside(c) && battle.CanStand(hero, c)).OrderBy(Far).First(); battle.DropItems((byte)player, (byte)at.X, (byte)at.Y); var item = battle.GroundItems.Last(); for (int i = 0; i < kept.Length; i++) if (i != free) battle.Inventory[i] = kept[i];
                    Updates(16); bool lies = item.Record[0x14] == 0 && battle.GroundItems.Contains(item); bool walks = battle.Move([hero.Id], at) > 0; int waited = 0; for (; waited < 400 && battle.Inventory.ToArray().Count(c => c == thing) == had; waited++) Updates(1);
                    Check(later > 0x7cf && lies && walks && waited < 400, $"C123: after {from} → {target} the leader alone walks to an item and takes it (lies {lies}, walks {walks}, strength {atFirst} → {later}, {waited} updates, the hero {hero.Cell}, the item {item.Cell})");
                }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
                foreach (string kind in new[] { "game", "campaign", "auto" })
                    if (File.Exists(SkirmishMain.SlotFile(kind, slot))) File.Delete(SkirmishMain.SlotFile(kind, slot));
            }
            string path = ProjectSettings.GlobalizePath("res://build/campaign-time-scene.json");
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            File.WriteAllText(path, JsonSerializer.Serialize(new { rows }, new JsonSerializerOptions { WriteIndented = true }));
            Check(rows.Count == 3, "C123 all three hero diagnostics written (does not assert original identity)");
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
                GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
        }
    }
}
