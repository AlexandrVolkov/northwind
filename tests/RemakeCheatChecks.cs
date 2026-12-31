using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>The cheats of the remake: every switch alone, the page of the settings, the save.</summary>
    private async System.Threading.Tasks.Task RemakeCheatChecks()
    {
        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        await Frames(2); Check(DisplaySettingsWindow.Extra == null, "The port has no page of cheats");
        var director = RemakeDirector.Install(GetTree()); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game);
        await Frames(3); var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); game.SetProcess(false);
        void Run(Skirmish w, double seconds) { for (int k = 0; k < seconds * 18.2; k++) w.Advance(1 / w.Rules.TicksPerSecond); }
        Skirmish Fresh(SkirmishCheats cheats)
        {
            CheatSettings.Set(cheats); game.Restart(); var w = game.Battle; w.GrantPeople(30); w.SetCheats(cheats); byte p = (byte)w.Rules.PlayerSlot, e = (byte)w.Rules.EnemySlot;
            w.Diplomacy.Hostile[p] |= 1u << e; w.Diplomacy.Hostile[e] |= 1u << p; w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p] = 1; return w;
        }
        Vector2I Site(Skirmish w, int index) { for (int r = 4; r < 24; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++) { var c = w.PlayerCastle.Cell + new Vector2I(x, y); if (w.ProbeIndex(index, c).Status == ConstructionPlacementStatus.Clear) return c; } throw new InvalidOperationException("no site"); }
        int Men(Skirmish w) => w.Actors.Count(a => a is { Team: 0, Worker: true, Alive: true });

        var b = Fresh(SkirmishCheats.None); int men = Men(b); long gold = b.Gold; b.QueueWorker(); Run(b, 1.5); Check(Men(b) == men && b.Gold == gold - 40, $"Without cheats a worker costs 40 gold and his time (men {men} -> {Men(b)}, gold {gold} -> {b.Gold})");
        b = Fresh(SkirmishCheats.FastUnits); men = Men(b); gold = b.Gold; b.QueueWorker(); Run(b, 1.5); Check(Men(b) == men + 1 && b.Gold == gold - 40, $"A unit is ready at once and paid ({men} -> {Men(b)}, gold {gold} -> {b.Gold})");
        b = Fresh(SkirmishCheats.FreeUnits); gold = b.Gold; long folk = b.FreePeople; b.SetResources(new(0, 0, 0, 0)); men = Men(b); b.QueueWorker(); for (int k = 0; k < 60 && Men(b) == men; k++) Run(b, 1); Check(Men(b) == men + 1 && b is { Metal: 0, Gold: 0 }, $"A unit is free with empty stores ({b.Gold}, {b.FreePeople})");
        b.SetResources(new(100, 100, 100, 10)); b.QueueWorker(); Run(b, 1); bool begun = b.PlayerCastle.Record[0x15] != 0; b.CancelRecruitment(); Check(begun && b is { Metal: 100, Gold: 100 } && b.FreePeople == 10, $"A free order gives nothing back ({begun}, {b.Metal}, {b.Gold}, {b.FreePeople})"); Check(b.MissingForUnit(b.TemplateOf(18)) == "", "and lacks nothing");
        b = Fresh(SkirmishCheats.FastBuildings | SkirmishCheats.EndlessStores); Check(b is { Metal: >= Skirmish.EndlessGoods, FreePeople: >= Skirmish.EndlessPeople }, "The stores are full");
        foreach (var (name, build) in new (string, Func<SkirmishActor?>)[] { ("factory", () => b.BuildIndex(15, Site(b, 15))), ("barracks", () => b.BuildBarracks(Site(b, 3))), ("farm", () => b.BuildFarm(Site(b, 9))), ("tower", () => b.BuildIndex(13, Site(b, 13))), ("gate", () => b.BuildIndex(14, Site(b, 14))) })
        { var made = build(); if (made == null) { Check(false, $"The {name} is laid"); continue; } Run(b, 1.5); Check(made is { ConstructionRemaining: <= 0, Standing: true } && made.Health == made.MaxHealth, $"The {name} stands at once ({made.ConstructionRemaining:0.0}, {made.Health})"); }
        Run(b, 1); Check(b.Gold >= Skirmish.EndlessGoods, "and nothing is missing from the stores");

        // One blow: a man by the sword, a castle by the arrow, one's own stay.
        b = Fresh(SkirmishCheats.OneBlow); var at = b.Hero.Cell; SkirmishActor? foe = null;
        for (int r = 2; r < 9 && foe == null; r++) foreach (var d in new[] { Vector2I.Right, Vector2I.Down, Vector2I.Left, Vector2I.Up }) if (foe == null && b.CanStand(b.Hero, at + d * r)) foe = b.SpawnForTest(27, at + d * r, 1);   // the invincible: 100 of health
        int least = 100; for (int k = 0; k < 400 && foe!.Alive; k++) { b.Attack([b.Hero.Id], foe.Id); Run(b, .2); if (foe.Alive) least = Math.Min(least, foe.Health); } Check(!foe!.Alive && least == 100, $"The leader fells a man of 100 with one blow ({least})");
        var archer = b.SpawnForTest(1, at + new Vector2I(0, 2), 0); int plain = b.Hero.Health; var red = b.SpawnForTest(3, archer.Cell + new Vector2I(4, 0), 1); for (int k = 0; k < 60 && red.Alive && !red.Collapsing; k++) { b.Attack([archer.Id], red.Id); Run(b, 1); }
        Check(!red.Alive || red.Collapsing, $"An arrow brings a barracks down ({red.Health})"); Run(b, 3); Check(b.Hero.Alive && b.Outcome == "", "The player's own live on");

        // The map, the mutiny, the save.
        b = Fresh(SkirmishCheats.OpenMap); Check(b.FogMap.All(c => (c & 1 << b.Rules.PlayerSlot) == 0) && game.Explored(new Vector2I(b.Map.Width - 2, b.Map.Height - 2)), "The map is open");
        var block = b.AiBlockForTest(b.Rules.PlayerSlot); foreach (bool calm in new[] { true, false })
        { b.SetCheats(calm ? SkirmishCheats.NoMutiny : SkirmishCheats.None); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(block.AsSpan(0x73), 9000); Run(b, 15); uint left = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(block.AsSpan(0x73)); Check(calm == (left == 0), $"Discontent {(calm ? "never gathers with" : "stays without")} the cheat ({left})"); }
        // The slow discontent: the same strong and lonely people with it and without it, in two saves of one battle.
        uint Mood(Skirmish w) => System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(w.AiBlockForTest(w.Rules.PlayerSlot).AsSpan(0x73));
        overlay._Process(.01); Check(game.Battle.SlowMood, "The remake turns the slow discontent on"); foreach (bool slow in new[] { false, true })
        {
            b = Fresh(SkirmishCheats.None); b.SetSlowMood(slow); for (int q = 0; q < 16; q++) if (q != b.Rules.PlayerSlot) b.Diplomacy.Relations[b.Rules.PlayerSlot, q] = 0; b.SetPlayerDiscontentForTest(0); uint step = slow ? Skirmish.SlowMoodStep : Skirmish.MoodStep; int grown = 0;
            for (int k = 0; k < 3 * 256; k++) { System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(b.AiBlockForTest(b.Rules.PlayerSlot).AsSpan(0x19f1), 30000); uint had = Mood(b); b.Advance(1 / b.Rules.TicksPerSecond); if (Mood(b) != had) { grown++; Check(Mood(b) - had == step * 2, $"The discontent grows by {step} in each of the two steps ({had} -> {Mood(b)})"); } }
            Check(grown == 3, $"once in 256 updates ({grown}, slow {slow})");
        }
        foreach (bool image in new[] { true, false }) { b = Fresh(SkirmishCheats.None); b.SetSlowMood(true); Run(b, 3); var kept = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "mood", image: image)); Check(kept.SlowMood && kept.UpdatesRun == b.UpdatesRun, $"The save keeps it (image {image})"); kept.Dispose(); }
        b = Fresh(SkirmishCheats.None);
        b.SetCheats(SkirmishCheats.FastUnits | SkirmishCheats.EndlessStores); b.QueueWorker(); Run(b, 3); var again = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "cheats")); Check(again.Cheats == b.Cheats && Men(again) == Men(b) && again.Gold == b.Gold && again.UpdatesRun == b.UpdatesRun, "The save keeps the cheats and the world"); again.Dispose();

        // The page of the settings, and the choice reaches the battle.
        CheatSettings.Set(SkirmishCheats.None); var window = new DisplaySettingsWindow(); var layer = new CanvasLayer { Layer = 100 }; AddChild(layer); layer.AddChild(window); await Frames(1);
        window.Click(window.Items().First(i => i.Text == "Читы").Hit.GetCenter()); Check(window.ShowsExtra && window.Items().Count == 10, $"The page has its rows ({window.Items().Count})");
        foreach (var row in CheatSettings.Rows().Take(2).ToArray()) row.Do(); Check(window.Items().Count(i => i.Current) == 3, "Two switches are on"); overlay._Process(.01); Check(game.Battle.Cheats == (SkirmishCheats.FastUnits | SkirmishCheats.FastBuildings), "The battle has them"); await RemakeShot("remake-cheats");
        // They belong to the game that is played: they go along to another map, a save has its own, a new game begins without them.
        Check(game.TravelTo(2), "To another map"); overlay._Process(.01); Check(game.Battle.Cheats == (SkirmishCheats.FastUnits | SkirmishCheats.FastBuildings), "The cheats go along");
        string file = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "remake-cheats.nws"); CheatSettings.Set(SkirmishCheats.None); overlay._Process(.01); Check(game.Battle.Cheats == SkirmishCheats.None, "The battle lets them go"); game.SaveGame(file, "Игра");
        CheatSettings.Set(SkirmishCheats.OneBlow); overlay._Process(.01); Check(game.LoadGame(file), "The save is loaded"); overlay._Process(.01); Check(CheatSettings.Chosen == SkirmishCheats.None && game.Battle.Cheats == SkirmishCheats.None, "A save without cheats stays without them");
        CheatSettings.Set(SkirmishCheats.OneBlow); overlay._Process(.01); game.SaveGame(file, "Игра"); CheatSettings.Set(SkirmishCheats.None); overlay._Process(.01); game.LoadGame(file); Check(CheatSettings.Chosen == SkirmishCheats.OneBlow, "and one with a cheat brings it back"); System.IO.File.Delete(file);
        window.Click(window.Items().First(i => i.Text == "Экран").Hit.GetCenter()); Check(!window.ShowsExtra && window.Items().Count > 10, "The page of the screen is still there"); await RemakeShot("remake-screen");
        CheatSettings.Set(SkirmishCheats.OneBlow); var next = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(next); await Frames(3); Check(CheatSettings.Chosen == SkirmishCheats.None && next.Battle.Cheats == SkirmishCheats.None, "A new game begins without them"); next.QueueFree(); await Frames(1);
        layer.QueueFree(); director.QueueFree(); game.QueueFree(); await Frames(1); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
}
