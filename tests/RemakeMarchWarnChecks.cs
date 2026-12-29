using System;
using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>G190 checks: march warning (one alert per campaign before enemy troops arrive, minimap mark) and visible neighbour status window (only met neighbours; everything off in the pure port).</summary>
public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeMarchWarnChecks()
    {
        int before = MapAssets.Current;
        bool kept = RemakeSettings.Keep;
        RemakeSettings.Keep = false;
        try
        {
            MarchPortAndUnknownChecks();
            MarchHostileAndSaveChecks();
            await MarchSceneChecks();
        }
        finally
        {
            RemakeSettings.Turn("marches", true);
            RemakeSettings.Keep = kept;
            MapAssets.Current = before;
        }
    }

    private void MarchPortAndUnknownChecks()
    {
        // Pure port: MarchAlerts stays false, no warnings, no marks, no neighbour summary.
        using (var port = PeaceBattle(true, 0, 0, out int he))
        {
            port.TakeHostile();
            port.AgePeaceForTest(he, 5000);
            Steps(port, 2200, () => port.Diplomacy.AtWar(he, port.Rules.PlayerSlot));
            Check(!port.MarchAlerts && port.MarchWarnCount == 0 && port.ActiveMarchMarks().Count == 0 && port.KnownNeighbours().Count == 0,
                $"Pure port has no march warnings or neighbour list (alerts={port.MarchAlerts}, count={port.MarchWarnCount})");
        }

        // Unmet neighbour: even with MarchAlerts + Hostile enabled, an unmet neighbour is never exposed.
        using (var unseen = StrongBattle(1, 1))
        {
            unseen.TakeHostile();
            unseen.TakeMarchAlerts();
            Steps(unseen, 128);
            int enemy = unseen.Rules.EnemySlot;
            Check(!unseen.KnowsNeighbour(enemy), "Enemy on map 1 starts unmet");
            Check(unseen.KnownNeighbours().All(n => n.Slot != enemy), "Unmet neighbour is hidden from KnownNeighbours");
            Check(unseen.MarchWarnCount == 0 && unseen.ActiveMarchMarks().Count == 0, "Unmet neighbour emits no march warning or mark");
        }
    }

    private void MarchHostileAndSaveChecks()
    {
        using var b = PeaceBattle(true, 0, 0, out int he);
        int me = b.Rules.PlayerSlot;
        b.Recording = true;
        b.TakeHostile();
        b.TakeMarchAlerts();

        // Young peace: known neighbour is listed with positive remaining peace time and no march.
        var early = b.KnownNeighbours().FirstOrDefault(n => n.Slot == he);
        Check(early.Slot == he && early.Name == "Илья" && early.RelationKind == 1 && early.PeaceLeft is > 0 && early.MarchState == 0,
            $"Met neighbour shows peace timer before war (name={early.Name}, rel={early.RelationText}, peace={early.PeaceLeft}, march={early.MarchState})");

        // Expire peace: neighbour is visibly ready to attack; advance until march warning fires.
        b.AgePeaceForTest(he, 1800);
        var expired = b.KnownNeighbours().Single(n => n.Slot == he);
        Check(expired.PeaceLeft is <= 0 && expired.HostileRule, $"Expired peace is visible (left={expired.PeaceLeft}, hostile={expired.HostileRule})");

        int warnAtTick = -1;
        float closestAtWarn = float.MaxValue;
        for (int i = 0; i < 3000; i++)
        {
            Steps(b, 1);
            if (warnAtTick < 0 && b.MarchWarnCount > 0)
            {
                warnAtTick = i;
                var soldiers = b.Actors.Where(a => a is { Alive: true, Structure: false, Worker: false } && a.Record[3] == he).ToList();
                closestAtWarn = soldiers.Count > 0 ? soldiers.Min(a => a.Position.DistanceTo(b.PlayerCastle.Position)) / 32f : 999f;
            }
            if (b.Diplomacy.AtWar(he, me) && warnAtTick >= 0 && i >= warnAtTick + 400) break;
        }

        Check(warnAtTick >= 0 && b.MarchWarnCount == 1, $"Map 1 with Hostile emits exactly one march warning (count={b.MarchWarnCount}, tick={warnAtTick})");
        Check(closestAtWarn > 15f, $"Warning fires before enemy troops reach the player's castle (closest={closestAtWarn:0.0} cells)");

        var notice = b.MarchNoticesSince(0).Single();
        string text = b.MarchAlertText(notice);
        Check(text.Contains("Илья") && text.Contains("с "), $"Alert contains leader name and compass direction ({text})");
        Check(b.ActiveMarchMarks().Any(m => m.Slot == he), "Active minimap mark is present for the marching neighbour");

        var marching = b.KnownNeighbours().Single(n => n.Slot == he);
        Check(marching.MarchState > 0 && marching.Direction.StartsWith("с "), $"Neighbours list shows active campaign ({marching.MarchState}, {marching.Direction})");

        // Image save/load preserves live march warning and minimap mark state.
        using (var restored = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "march", image: true)))
        {
            Check(restored is { MarchAlerts: true } && restored.MarchWarnCount == b.MarchWarnCount && restored.ActiveMarchMarks().Count == b.ActiveMarchMarks().Count,
                $"Image save/load preserves march alert state (alerts={restored?.MarchAlerts}, count={restored?.MarchWarnCount}, marks={restored?.ActiveMarchMarks().Count})");
        }

        // Clean recorded battle: both image and journal-replay saves restore MarchAlerts.
        foreach (bool image in new[] { true, false })
            using (var clean = StrongBattle(1, 1))
            {
                clean.Recording = true; clean.TakeHostile(); clean.TakeMarchAlerts(); Steps(clean, 128);
                using var restored = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(clean, "march-clean", image: image));
                Check(restored is { MarchAlerts: true, Hostile: true } && restored.UpdatesRun == clean.UpdatesRun,
                    $"Save/load restores MarchAlerts from {(image ? "image" : "journal")} (alerts={restored?.MarchAlerts})");
            }
    }

    private async System.Threading.Tasks.Task MarchSceneChecks()
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        async System.Threading.Tasks.Task Press(InputEvent e) { Input.ParseInputEvent(e); await Frames(2); }
        InputEventKey KeyOf(Key code) => new() { PhysicalKeycode = code, Keycode = code, Pressed = true };

        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        MapAssets.Current = 1;
        var packed = GD.Load<PackedScene>("res://scenes/skirmish.tscn");

        // Pure port scene: no overlay, MarchAlerts is off.
        var alone = packed.Instantiate<SkirmishMain>(); AddChild(alone); await Frames(2);
        Check(!alone.Battle.MarchAlerts && !alone.GetChildren().OfType<RemakeOverlay>().Any(), "Pure port scene has no MarchAlerts or Neighbours window");
        alone.QueueFree(); await Frames(2);

        // Remake scene: Neighbours window, Home key, Alerts and MapMarks integration.
        var director = RemakeDirector.Install(GetTree());
        var game = packed.Instantiate<SkirmishMain>(); AddChild(game); await Frames(3);
        var overlay = game.GetChildren().OfType<RemakeOverlay>().Single();
        var b = game.Battle;
        int he = b.Rules.EnemySlot;

        Check(b.MarchAlerts, "RemakeOverlay enables MarchAlerts");
        Check(overlay.Panel.Neighbours().All(n => n.Slot != he), "Unmet neighbour does not appear in Neighbours window");

        // Open/close via Home key and left-edge button; mutually exclusive with HousesOpen; battle does not pause.
        await Press(KeyOf(Key.Home));
        Check(overlay.Panel.NeighboursOpen && !overlay.WindowOpen, "Home key opens Neighbours without pausing the battle");
        await Press(KeyOf(Key.Escape));
        Check(!overlay.Panel.NeighboursOpen, "Escape closes Neighbours window");
        overlay.Panel.Press(overlay.Panel.NeighboursButton.GetCenter(), MouseButton.Left);
        Check(overlay.Panel.NeighboursOpen, "Left-edge button opens Neighbours window");
        overlay.Panel.Press(overlay.Panel.HousesButton.GetCenter(), MouseButton.Left);
        Check(overlay.Panel.HousesOpen && !overlay.Panel.NeighboursOpen, "Opening Houses closes Neighbours");
        overlay.Panel.Press(overlay.Panel.NeighboursButton.GetCenter(), MouseButton.Left);
        Check(overlay.Panel.NeighboursOpen && !overlay.Panel.HousesOpen, "Opening Neighbours closes Houses");

        // Meet Илья, let WatchPeace record the peace start, lower war thresholds (as in PeaceBattle), then expire peace so Hostile launches a real campaign.
        b.MeetForTest(he);
        foreach (int at in new[] { 0x35, 0x3d, 0x41 }) System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(b.AiBlockForTest(he).AsSpan(at), 1000);
        Steps(b, 40);
        b.AgePeaceForTest(he, 5000);
        await Frames(2);
        Check(overlay.Panel.Neighbours().Any(n => n.Slot == he && n.Name == "Илья"), "Met neighbour appears in Neighbours window");

        Steps(b, 2600, () => b.MarchWarnCount > 0);
        await Frames(2);
        Check(b.MarchWarnCount == 1, $"Remake scene receives one march warning ({b.MarchWarnCount})");
        Check(overlay.Alerts.Fresh.Any(a => a.Text.Contains("Илья") && a.Text.Contains("с ")),
            $"Alerts.Fresh displays the march warning ({string.Join(" | ", overlay.Alerts.Fresh.Select(a => a.Text))})");
        Steps(b, 12);
        Check(overlay.Marks.Marks.Any(m => m.Kind == MapMarks.Kind.March), "MapMarks exposes a Kind.March mark on the minimap");
        RemakeSettings.Turn("marches", false);
        Steps(b, 12);
        Check(!overlay.Marks.Marks.Any(m => m.Kind == MapMarks.Kind.March), "Setting 'marches' hides march marks on the minimap");

        director.QueueFree(); game.QueueFree(); await Frames(2); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
}
