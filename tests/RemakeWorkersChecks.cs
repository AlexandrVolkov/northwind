using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>G191 checks: «Рабочие» distribution window, top-bar idle counter, +/− worker orders via existing journaled commands, Q03/Q06/Q07 guards, and pure port isolation.</summary>
public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeWorkersChecks()
    {
        int before = MapAssets.Current;
        bool kept = RemakeSettings.Keep;
        RemakeSettings.Keep = false;
        try
        {
            WorkersPortAndSaveChecks();
            await WorkersSceneChecks();
        }
        finally
        {
            RemakeSettings.Keep = kept;
            MapAssets.Current = before;
        }
    }

    private void WorkersPortAndSaveChecks()
    {
        // Pure port: WorkerPanel is off by default.
        using (var port = StrongBattle(1, 1))
            Check(!port.WorkerPanel, "Pure port has WorkerPanel off");

        // Save/load restores WorkerPanel both from image and from journal replay.
        foreach (bool image in new[] { true, false })
            using (var b = StrongBattle(1, 1))
            {
                b.Recording = true;
                b.TakeWorkerPanel();
                Steps(b, 64);
                using var restored = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "workers-save", image: image));
                Check(restored is { WorkerPanel: true } && restored.UpdatesRun == b.UpdatesRun,
                    $"Save/load preserves WorkerPanel (image={image}, panel={restored?.WorkerPanel})");
            }
    }

    private async System.Threading.Tasks.Task WorkersSceneChecks()
    {
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        async System.Threading.Tasks.Task Press(InputEvent e) { Input.ParseInputEvent(e); await Frames(2); }
        InputEventKey KeyOf(Key code) => new() { PhysicalKeycode = code, Keycode = code, Pressed = true };

        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        MapAssets.Current = 1;
        var packed = GD.Load<PackedScene>("res://scenes/skirmish.tscn");

        // Pure port scene: no overlay, no Workers window, WorkerPanel off.
        var alone = packed.Instantiate<SkirmishMain>(); AddChild(alone); await Frames(2);
        Check(!alone.Battle.WorkerPanel && !alone.GetChildren().OfType<RemakeOverlay>().Any(), "Pure port scene has no Workers window");
        alone.QueueFree(); await Frames(2);

        // Remake scene.
        var director = RemakeDirector.Install(GetTree());
        var game = packed.Instantiate<SkirmishMain>(); AddChild(game); await Frames(3);
        var overlay = game.GetChildren().OfType<RemakeOverlay>().Single();
        var b = game.Battle;
        Check(b.WorkerPanel, "RemakeOverlay enables WorkerPanel");
        Check(overlay.Panel.GoodsRect.Encloses(overlay.Panel.IdleTopRect), "Top-bar idle counter sits inside GoodsRect");
        Check(!overlay.Panel.MenuRect.Intersects(overlay.Panel.GoodsRect), "Upper planks do not overlap");

        // Open/close via top-bar counter, PageUp hotkey, Escape, and mutual exclusion with Houses/Neighbours.
        overlay.Panel.Press(overlay.Panel.IdleTopRect.GetCenter(), MouseButton.Left);
        Check(overlay.Panel.WorkersOpen && !overlay.WindowOpen, "Top-bar counter opens Workers without pausing");
        await Press(KeyOf(Key.Escape));
        Check(!overlay.Panel.WorkersOpen, "Escape closes Workers window");
        await Press(KeyOf(Key.Pageup));
        Check(overlay.Panel.WorkersOpen, "PageUp hotkey opens Workers window");
        overlay.Panel.Press(overlay.Panel.NeighboursButton.GetCenter(), MouseButton.Left);
        Check(overlay.Panel.NeighboursOpen && !overlay.Panel.WorkersOpen, "Opening Neighbours closes Workers");
        overlay.Panel.Press(overlay.Panel.IdleTopRect.GetCenter(), MouseButton.Left);
        Check(overlay.Panel.WorkersOpen && !overlay.Panel.NeighboursOpen, "Opening Workers closes Neighbours");

        // Set up 10 idle workers, two gold mines (near and far), one metal mine, and one sawmill.
        var home = b.PlayerCastle.Cell;
        b.SetResources(new ResourceQuad(20000, 20000, 20000, 0));
        b.GrantPeople(40);
        // Remove any pre-existing workers so we start with exactly 10 idle workers.
        foreach (var existing in b.Actors.Where(a => a is { Team: 0, Alive: true, Worker: true }).ToList())
            b.Stop([existing.Id]);
        var spots = new Queue<Vector2I>();
        for (int r = 4; r <= 12 && spots.Count < 12; r++)
            for (int y = -r; y <= r && spots.Count < 12; y++)
                for (int x = -r; x <= r && spots.Count < 12; x++)
                    if (Math.Max(Math.Abs(x), Math.Abs(y)) == r && b.CanStand(b.Hero, home + new Vector2I(x, y)))
                        spots.Enqueue(home + new Vector2I(x, y));
        int currentWorkers = b.Actors.Count(a => a is { Team: 0, Alive: true, Worker: true });
        for (int k = currentWorkers; k < 10; k++) b.SpawnForTest(10, spots.Dequeue(), 0);
        Steps(b, 4);

        SkirmishActor MakeMine(Vector2I offset, byte ore, double remaining = 0)
        {
            var m = b.SpawnForTest(6, home + offset, 0);
            m.ConstructionRemaining = remaining;
            m.Record[0x14] &= 0x7f;
            m.Record[0x23] = ore;
            BinaryPrimitives.WriteUInt32LittleEndian(m.Record.AsSpan(0x24), 40000);
            return m;
        }
        var nearGold = MakeMine(new Vector2I(8, 0), 1);
        var farGold = MakeMine(new Vector2I(18, 0), 1);
        var metalMine = MakeMine(new Vector2I(0, 10), 2);
        var unfinishedMine = MakeMine(new Vector2I(-10, 0), 1, remaining: 30);
        var mill = b.SpawnForTest(4, home + new Vector2I(-8, 6), 0); mill.ConstructionRemaining = 0;

        game.ShowFog = false;
        await Frames(2);

        var startCounts = overlay.Panel.WorkerSummary();
        Check(startCounts.Total == 10 && startCounts.Idle == 10, $"Starts with 10 idle workers ({startCounts})");

        // Press «+» on Gold (row 1) twice -> 2 miners assigned to the nearest gold mine, orders logged in Journal.
        int journalBefore = b.Journal.Count;
        overlay.Panel.Press(overlay.Panel.WorkerPlusRect(1).GetCenter(), MouseButton.Left);
        overlay.Panel.Press(overlay.Panel.WorkerPlusRect(1).GetCenter(), MouseButton.Left);
        var afterGold = overlay.Panel.WorkerSummary();
        Check(afterGold.Gold == 2 && afterGold.Idle == 8, $"Two '+' presses on Gold assign 2 miners ({afterGold})");
        var goldWorkers = b.PlayerWorkersIn(WorkerRole.Gold);
        Check(goldWorkers.Count == 2 && goldWorkers.All(w => w.LastJob is { Kind: WorkerJobKind.Mine } job && job.Id == nearGold.Id && job.Id != farGold.Id),
            $"Both miners are sent to the nearest gold mine (near={nearGold.Id}, far={farGold.Id}, jobs={string.Join(",", goldWorkers.Select(w => w.LastJob?.Id))})");
        Check(b.Journal.Skip(journalBefore).Count(e => e.Op == "WorkMine" && e.Ints[^1] == (int)nearGold.Id) == 2,
            "Both WorkMine orders are recorded in the journal");

        Steps(b, 60);
        await Frames(2);
        Check(overlay.Panel.WorkerSummary().Gold == 2, $"Both gold miners stay on Gold after stepping ({overlay.Panel.WorkerSummary()})");

        // Press «−» on Gold (row 1) once -> 1 worker stopped and stays idle even after Foreman's Patience (10 s).
        uint stoppedId = b.PlayerWorkersIn(WorkerRole.Gold).OrderBy(a => b.CanFell(a) ? 0 : 1).ThenByDescending(a => a.Id).First().Id;
        overlay.Panel.Press(overlay.Panel.WorkerMinusRect(1).GetCenter(), MouseButton.Left);
        var afterMinus = overlay.Panel.WorkerSummary();
        Check(afterMinus.Gold == 1 && afterMinus.Idle == 9, $"'-' on Gold leaves 1 miner and 9 idle ({afterMinus})");
        Check(b.Journal.Any(e => e.Op == "Stop" && e.Ids.Contains(stoppedId)), "'-' issues journaled Stop order");
        Steps(b, 300);
        await Frames(2);
        var stoppedWorker = b.Find(stoppedId)!;
        Check(b.ClassifyWorker(stoppedWorker) == WorkerRole.Idle && Foreman.Idle(stoppedWorker),
            $"Stopped worker stays waiting for an order under Foreman (role={b.ClassifyWorker(stoppedWorker)}, job={stoppedWorker.JobText})");

        // Fill all remaining 9 idle workers into Timber, then press '+' on Metal -> steals 1 from Timber (largest role).
        for (int k = 0; k < 9; k++)
            overlay.Panel.Press(overlay.Panel.WorkerPlusRect(0).GetCenter(), MouseButton.Left);
        var allBusy = overlay.Panel.WorkerSummary();
        Check(allBusy.Idle == 0 && allBusy.Timber == 9 && allBusy.Gold == 1, $"All 9 idle workers assigned to Timber ({allBusy})");

        overlay.Panel.Press(overlay.Panel.WorkerPlusRect(2).GetCenter(), MouseButton.Left);
        var afterSteal = overlay.Panel.WorkerSummary();
        Check(afterSteal.Metal == 1 && afterSteal.Timber == 8 && afterSteal.Gold == 1,
            $"With 0 idle workers, '+' on Metal takes one from the largest job Timber ({afterSteal})");
        var metalWorker = b.PlayerWorkersIn(WorkerRole.Metal).Single();
        Check(metalWorker.LastJob is { Kind: WorkerJobKind.Mine } mjob && mjob.Id == metalMine.Id, "Stolen worker goes to nearest metal mine");

        // Q03: stopped worker with wood cargo beside a sawmill is NOT hijacked by WatchMills.
        var q03Worker = b.SpawnForTest(10, mill.Cell + new Vector2I(0, 2), 0);
        q03Worker.Record[0x31] = 3;
        b.Stop([q03Worker.Id]);
        int jamsBefore = b.MillJams;
        Steps(b, Skirmish.MillLookUpdates * (Skirmish.MillPatience + 2));
        Check(q03Worker.DetourMill == 0 && b.MillJams == jamsBefore, $"Q03: stopped carrier beside sawmill is not detoured (detour={q03Worker.DetourMill})");

        // Q06: RallyPoint on an unfinished mine does NOT issue WorkMine to a new worker.
        OriginalBuildingLifecycle.MarkConstruction(unfinishedMine.Record);
        unfinishedMine.Record[0x19] = 1;
        unfinishedMine.ConstructionRemaining = 30;
        overlay.Rally.Set(b.PlayerCastle, unfinishedMine.Cell);
        var q06Worker = b.SpawnForTest(10, b.PlayerCastle.Cell + new Vector2I(2, 2), 0);
        int workMineBeforeQ06 = b.Journal.Count(e => e.Op == "WorkMine" && e.Ids.Contains(q06Worker.Id));
        Steps(b, 5);
        await Frames(2);
        Check(b.Journal.Count(e => e.Op == "WorkMine" && e.Ids.Contains(q06Worker.Id)) == workMineBeforeQ06,
            "Q06: RallyPoints does not send new worker with WorkMine to unfinished mine");

        // Q07: worker marked Arrived (from ReceiveFromMap) next to a rallied castle is NOT hijacked by RallyPoints.
        overlay.Rally.Set(b.PlayerCastle, nearGold.Cell);
        var q07Worker = b.SpawnForTest(10, b.PlayerCastle.Cell + new Vector2I(2, 1), 0);
        q07Worker.Arrived = true;
        int ordersBeforeQ07 = b.Journal.Count(e => e.Ids.Contains(q07Worker.Id));
        Steps(b, 5);
        await Frames(2);
        Check(b.Journal.Count(e => e.Ids.Contains(q07Worker.Id)) == ordersBeforeQ07 && b.ClassifyWorker(q07Worker) == WorkerRole.Idle,
            "Q07: Arrived worker near rallied producer is not hijacked by RallyPoints");

        game.ShowFog = true;
        director.QueueFree(); game.QueueFree(); await Frames(2); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
}
