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

    private async Task CampaignTimeSceneChecks()
    {
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
            GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int slot = 9960;
        while (new[] { "game", "campaign", "auto" }.Any(k => File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        var rows = new List<object>();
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
                    int from = MapAssets.Current, target = new[] { 2, 8, 8 }[player];
                    var here = scene.Battle.CampaignPlace!.Value; var there = CampaignEpisode.Load().PlaceOf(target)!.Value;
                    int direction = new[] { 0, 2, 4, 6 }.First(k =>
                        (here.X + OriginalCampaignExit.Steps[k].Dx, here.Y + OriginalCampaignExit.Steps[k].Dy) == (there.X, there.Y));
                    var edge = WalkEdge(scene.Battle, direction, target) ?? throw new InvalidDataException("C123 edge unavailable");
                    Put32(scene.Battle.Hero.Record, 4, edge.X);
                    Put32(scene.Battle.Hero.Record, 8, edge.Y);
                    bool crossed = scene.CheckBorderCrossing(); var battle = scene.Battle;
                    Check(crossed && MapAssets.Current == target, "C123 first arrival diagnostic captured");
                    rows.Add(new { player, from, map = MapAssets.Current, rngLoaded, rngAdvance,
                        campaignBefore = counter, campaignAfterAdvance5 = advanceCounter,
                        arrivalUpdates = battle.UpdatesRun, arrivalTime = battle.WorldTime, rngAfterArrival = CampaignRng(battle) });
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
