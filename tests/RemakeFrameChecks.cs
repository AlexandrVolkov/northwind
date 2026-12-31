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
    /// <summary>G195 (<c>remake-frame</c>): benchmarks frame speed at 200, 1000, and 2000 warriors in view on Map 1 (1920×1080) with per-subsystem breakdown
    /// (objects, overlay, shades, panel, minimap) and verifies pixel-for-pixel equality between original (<c>FastDraw = false</c>) and fast (<c>FastDraw = true</c>) rendering on 3 shots.</summary>
    private async Task RemakeFrameChecks()
    {
        async Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        bool drawn = DisplayServer.GetName() != "headless";
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        if (drawn) GetWindow().Size = new(1920, 1080);
        GD.Print($"remake-frame: adapter={RenderingServer.GetVideoAdapterName()} drawn={drawn} window={(drawn ? GetWindow().Size : Vector2I.Zero)} hd={RemakeSettings.Hd}");

        try
        {
            await Frames(2);
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current)
                = (9972, "Олег", 0, true, true, 1, null, 1);

            // 1. Verify pure port leaves FastDraw off.
            var packed = GD.Load<PackedScene>("res://scenes/skirmish.tscn");
            var port = packed.Instantiate<SkirmishMain>();
            AddChild(port);
            await Frames(3);
            Check(!port.FastDraw, "Pure port keeps FastDraw disabled");
            port.QueueFree();
            await Frames(2);

            // 2. Remake scene with 200 / 1000 / 2000 warriors in view.
            var director = RemakeDirector.Install(GetTree());
            var game = packed.Instantiate<SkirmishMain>();
            AddChild(game);
            await Frames(5);
            var overlay = game.GetChildren().OfType<RemakeOverlay>().Single();
            var shades = overlay.GetChildren().OfType<Shades>().Single();
            var panel = overlay.Panel;
            var b = game.Battle;
            Check(game.FastDraw, "RemakeOverlay enables FastDraw");

            b.TakeBigPools();
            b.TakeLongRoutes();
            b.SetCheats(SkirmishCheats.OpenMap);

            // Shot 2 (partial fog before OpenMap? No: test partial fog on a fresh fog region by clearing cheats briefly or restoring fog).
            // Zoom out enough to fit >= 2000 open non-forest walkable tiles inside VisibleWorld at 1920x1080.
            game.Camera.Zoom = Vector2.One * game.HudScale * 0.32f;
            game.FocusWorld(new Vector2(56 * 32, 48 * 32));
            await Frames(3);
            var view = game.VisibleWorld().Grow(-32);

            var openCells = new List<Vector2I>();
            int minX = Math.Max(2, (int)MathF.Floor(view.Position.X / 32));
            int maxX = Math.Min(b.Map.Width - 3, (int)MathF.Ceiling(view.End.X / 32));
            int minY = Math.Max(2, (int)MathF.Floor(view.Position.Y / 32));
            int maxY = Math.Min(b.Map.Height - 3, (int)MathF.Ceiling(view.End.Y / 32));
            for (int y = minY; y <= maxY; y++)
                for (int x = minX; x <= maxX; x++)
                {
                    var cell = new Vector2I(x, y);
                    var pos = (Vector2)cell * 32 + Vector2.One * 16;
                    if (!view.HasPoint(pos)) continue;
                    if ((b.TerrainByte(cell) & 7) == 1) continue;
                    if (!b.CanStand(b.Hero, cell)) continue;
                    openCells.Add(cell);
                }

            int[] hordeTemplates = [0, 1, 5, 7, 12];
            int spawned = 0;
            void SpawnUpTo(int target)
            {
                while (spawned < target && spawned < openCells.Count)
                {
                    var cell = openCells[spawned];
                    int team = (spawned % 5 == 0) ? 0 : 1;
                    string file = team == 0 ? "ARMY__02.DAT" : "ARMY__01.DAT";
                    int tmpl = team == 0 ? (spawned % 2) : hordeTemplates[spawned % hordeTemplates.Length];
                    var unit = b.SpawnForTest(tmpl, cell, team, file, (byte)(spawned & 7));
                    if (spawned % 3 == 0 && unit.MaxHealth > 4) unit.Record[0x19] = (byte)(unit.MaxHealth / 2);
                    spawned++;
                }
            }

            async Task<(double Fps, double FrameMs, double Calls)> MeasureTier(string label, int count, bool paused, bool fastDraw, int frames = 15)
            {
                SpawnUpTo(count);
                game.FastDraw = fastDraw;
                b.Paused = paused;
                await Frames(3);
                game.ProcessMs = game.DrawMs = game.ProcessMaxMs = game.SmallMapMs = 0;
                game.ProfiledFrames = 0;
                overlay.DrawMs = shades.DrawMs = panel.DrawMs = 0;
                double calls = 0, items = 0;
                long t0 = Stopwatch.GetTimestamp();
                for (int i = 0; i < frames; i++)
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    if (drawn)
                    {
                        calls += Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame);
                        items += Performance.GetMonitor(Performance.Monitor.RenderTotalObjectsInFrame);
                    }
                }
                double totalMs = (Stopwatch.GetTimestamp() - t0) * 1000.0 / Stopwatch.Frequency;
                double frameMs = totalMs / frames;
                double fps = 1000.0 / Math.Max(0.001, frameMs);
                int f = Math.Max(1, game.ProfiledFrames);
                int vis = game.VisibleDrawn(view).Count(a => view.HasPoint(a.Position));
                GD.Print($"FRAME_BENCH {label} n={count} vis={vis} paused={paused} fast={fastDraw} hd={RemakeSettings.Hd} | fps={fps:0.0} frame={frameMs:0.00}ms | world={game.DrawMs / f:0.00}ms overlay={overlay.DrawMs / f:0.00}ms shades={shades.DrawMs / f:0.00}ms panel={panel.DrawMs / f:0.00}ms minimap={game.SmallMapMs / f:0.00}ms proc={game.ProcessMs / f:0.00}ms | calls={calls / frames:0} items={items / frames:0}");
                return (fps, frameMs, calls / frames);
            }

            foreach (int tier in new[] { 200, 1000, 2000 })
            {
                await MeasureTier("after_paused", tier, paused: true, fastDraw: true, frames: 15);
                await MeasureTier("after_live", tier, paused: false, fastDraw: true, frames: 15);
            }
            // Direct A/B at 2000 warriors (paused) on this exact run:
            var (_, _, oldCalls) = await MeasureTier("ab_old_2000", 2000, paused: true, fastDraw: false, frames: 10);
            var (_, _, newCalls) = await MeasureTier("ab_new_2000", 2000, paused: true, fastDraw: true, frames: 10);
            Check(spawned >= 2000, $"Spawned 2000 warriors in view ({spawned})");
            if (drawn) Check(newCalls < oldCalls / 3.0, $"Batched draw calls dropped >3x ({oldCalls:0} -> {newCalls:0})");

            // 3. Pixel-for-pixel comparison on 3 distinct shots (FastDraw = false vs FastDraw = true).
            if (drawn)
            {
                async Task<byte[]> CaptureShot(bool fast)
                {
                    game.FastDraw = fast;
                    await Frames(4);
                    await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                    return GetViewport().GetTexture().GetImage().GetData();
                }

                static (int DiffPixels, int MaxChannelDiff) CompareRgb(byte[] a, byte[] bData)
                {
                    int len = Math.Min(a.Length, bData.Length);
                    int diffPx = 0, maxCh = 0;
                    for (int i = 0; i + 2 < len; i += 3)
                    {
                        int d0 = Math.Abs(a[i] - bData[i]), d1 = Math.Abs(a[i + 1] - bData[i + 1]), d2 = Math.Abs(a[i + 2] - bData[i + 2]);
                        int m = Math.Max(d0, Math.Max(d1, d2));
                        if (m > 0) { diffPx++; if (m > maxCh) maxCh = m; }
                    }
                    return (diffPx, maxCh);
                }

                b.Paused = true;
                // Shot 1: 2000 warriors in view, HD mode, zoomed out.
                var s1Old = await CaptureShot(false);
                var s1New = await CaptureShot(true);
                var (d1, m1) = CompareRgb(s1Old, s1New);
                GD.Print($"PIXEL_DIFF shot=1_crowd_hd bytes={s1Old.Length} diffPx={d1} maxCh={m1}");
                Check(s1Old.Length == s1New.Length && d1 == 0, $"Shot 1 (2000 warriors HD) pixel-exact (diff={d1}, max={m1})");

                // Shot 2: Player castle + selection + partial fog of war at standard 1x zoom (HD mode).
                b.SetCheats(SkirmishCheats.None);
                // Re-darken the eastern half of the visible area so partial fog shader + dark-cell clipping are both exercised.
                int wMap = b.Map.Width;
                for (int y = 0; y < b.Map.Height; y++)
                    for (int x = 26; x < wMap; x++)
                        b.FogMap[y * wMap + x] = 0xff;
                game.Camera.Zoom = Vector2.One * game.HudScale;
                game.FocusWorld(b.PlayerCastle.Position + new Vector2(180, 40));
                game.SelectOne(b.Hero.Id);
                var s2Old = await CaptureShot(false);
                var s2New = await CaptureShot(true);
                var (d2, m2) = CompareRgb(s2Old, s2New);
                GD.Print($"PIXEL_DIFF shot=2_castle_fog_hd bytes={s2Old.Length} diffPx={d2} maxCh={m2}");
                Check(s2Old.Length == s2New.Length && d2 == 0, $"Shot 2 (castle + partial fog HD) pixel-exact (diff={d2}, max={m2})");

                // Shot 3: Classic 1999 pixel sprites (Pictures = null) on dense crowd with selection.
                var savedPics = game.Pictures;
                game.Pictures = null;
                b.SetCheats(SkirmishCheats.OpenMap);
                game.Camera.Zoom = Vector2.One * game.HudScale * 0.5f;
                game.FocusWorld(new Vector2(56 * 32, 48 * 32));
                var s3Old = await CaptureShot(false);
                var s3New = await CaptureShot(true);
                game.Pictures = savedPics;
                var (d3, m3) = CompareRgb(s3Old, s3New);
                GD.Print($"PIXEL_DIFF shot=3_crowd_classic bytes={s3Old.Length} diffPx={d3} maxCh={m3}");
                Check(s3Old.Length == s3New.Length && d3 == 0, $"Shot 3 (classic crowd) pixel-exact (diff={d3}, max={m3})");
            }

            director.QueueFree();
            game.QueueFree();
            await Frames(2);
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
            foreach (var kind in new[] { "game", "campaign", "auto" }) System.IO.File.Delete(SkirmishMain.SlotFile(kind, 9972));
        }
    }
}
