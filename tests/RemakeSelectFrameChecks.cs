using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>31.12 (<c>remake-select-frame</c>): the frame with a thousand men of the player in view, without a selection and with all of them selected
    /// (Alexandr: «проседает фпс, когда выбираю всю армию»).</summary>
    private async Task RemakeSelectFrameChecks()
    {
        async Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        bool drawn = DisplayServer.GetName() != "headless";
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        if (drawn) GetWindow().Size = new(1920, 1080);
        try
        {
            await Frames(2);
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current)
                = (9971, "Олег", 0, true, true, 1, null, 1);
            var director = RemakeDirector.Install(GetTree());
            var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>();
            AddChild(game); await Frames(5);
            var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); var panel = overlay.Panel; var b = game.Battle;
            b.TakeBigPools(); b.SetCheats(SkirmishCheats.OpenMap);
            game.Camera.Zoom = Vector2.One * game.HudScale * 0.32f; game.FocusWorld(new Vector2(56 * 32, 48 * 32)); await Frames(3);
            var view = game.VisibleWorld().Grow(-32); int spawned = 0;
            for (int y = (int)(view.Position.Y / 32) + 2; y < view.End.Y / 32 - 2 && spawned < 1000; y++)
                for (int x = (int)(view.Position.X / 32) + 2; x < view.End.X / 32 - 2 && spawned < 1000; x++)
                    if (b.Inside(new(x, y)) && (b.TerrainByte(new(x, y)) & 7) != 1 && b.CanStand(b.Hero, new(x, y))) { b.SpawnForTest(spawned % 2 == 0 ? 18 : 1, new(x, y), 0, "ARMY__02.DAT", (byte)(spawned & 7)); spawned++; }
            async Task<double> Measure(string label, bool paused = true)
            {
                b.Paused = paused; await Frames(3);
                game.ProcessMs = game.DrawMs = game.ProcessMaxMs = game.SmallMapMs = 0; game.ProfiledFrames = 0; overlay.DrawMs = panel.DrawMs = 0;
                var watch = Stopwatch.StartNew(); const int Count = 20; await Frames(Count); double frame = watch.Elapsed.TotalMilliseconds / Count; int f = Math.Max(1, game.ProfiledFrames);
                GD.Print($"SELECT_FRAME {label} men={spawned} selected={game.Selection.Count} | frame={frame:0.00}ms process={game.ProcessMs / f:0.00}ms world={game.DrawMs / f:0.00}ms overlay={overlay.DrawMs / f:0.00}ms panel={panel.DrawMs / f:0.00}ms map={game.SmallMapMs / f:0.00}ms");
                return frame;
            }
            double none = await Measure("none"); await Measure("none-live", false);
            b.Paused = false; game.SelectArmy(); double all = await Measure("army"); await Measure("army-live", false);
            game.Selection.Clear(); double after = await Measure("cleared");
            Check(spawned >= 800, $"Men in view ({spawned})");
            Check(all < none * 1.5 + 4, $"Selecting the whole army costs little: {none:0.0} → {all:0.0} ms a frame ({after:0.0} after clearing)");
            game.QueueFree(); director.QueueFree(); await Frames(2);
        }
        finally { (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before; }
    }
}
