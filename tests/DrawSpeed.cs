using Godot;
using Northwind;
using System.Linq;
using System.Threading.Tasks;

public partial class TestRunner
{
    /// <summary>The mode «draw-speed» (docs/performance.md, C142): the time of a frame and the number of the drawing calls at the start of the maps 1, 6, 8 and 9 and after 20000 updates, with the fog and without it, with a hundred soldiers
    /// on the screen. It needs a window (xvfb-run); a software renderer says nothing of the video card of the player, the calls and the work of the processor do. A measurement, not a check.</summary>
    private async Task DrawSpeed()
    {
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int length = int.TryParse(System.Environment.GetEnvironmentVariable("DRAW_UPDATES"), out int given) ? given : 20000;
        GetWindow().Size = new(1920, 1080);
        GD.Print($"draw-speed: {RenderingServer.GetVideoAdapterName()}, {ProjectSettings.GetSetting("rendering/renderer/rendering_method")}, window {GetWindow().Size}");
        try
        {
            foreach (var map in new[] { 1, 6, 8, 9 })
            {
                (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath) = (9970, "Олег", 0, true, true, map, null);
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
                for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                await Measure(scene, map, "start");
                var battle = scene.Battle; for (int n = 0; n < length; n++) battle.Advance(1 / battle.Rules.TicksPerSecond);
                await Measure(scene, map, $"after {length}");
                var home = battle.PlayerCastle.Alive ? battle.PlayerCastle.Cell : battle.Hero.Cell; int put = 0;
                for (int r = 2; r < 14 && put < 100; r++) for (int y = -r; y <= r && put < 100; y++) for (int x = -r; x <= r && put < 100; x++)
                    if (System.Math.Max(System.Math.Abs(x), System.Math.Abs(y)) == r && battle.Inside(home + new Vector2I(x, y)) && battle.CanStand(battle.Hero, home + new Vector2I(x, y))) { battle.SpawnForTest(put % 2, home + new Vector2I(x, y), 0); put++; }
                scene.Camera.Position = home * 32;
                await Measure(scene, map, $"with {put} soldiers");
                scene.ShowFog = false; await Measure(scene, map, "without fog");
                battle.Paused = true; await Measure(scene, map, "paused, without fog"); battle.Paused = false;
                scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
        }
        finally { (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before; foreach (var kind in new[] { "game", "campaign", "auto" }) System.IO.File.Delete(SkirmishMain.SlotFile(kind, 9970)); }
    }

    private async Task Measure(SkirmishMain scene, int map, string name)
    {
        const int frames = 60; for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        scene.ProcessMs = scene.DrawMs = scene.ProcessMaxMs = 0; scene.ProfiledFrames = 0; scene.Battle.Profile.Clear(); scene.Battle.ProfileOn = true; double calls = 0, objects = 0; long t = System.Diagnostics.Stopwatch.GetTimestamp();
        for (int i = 0; i < frames; i++) { await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); calls += Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame); objects += Performance.GetMonitor(Performance.Monitor.RenderTotalObjectsInFrame); }
        double whole = (System.Diagnostics.Stopwatch.GetTimestamp() - t) * 1000.0 / System.Diagnostics.Stopwatch.Frequency / frames;
        GD.Print($"draw-speed: map {map}, {name}: objects {scene.DrawnObjects.Count()}, process {scene.ProcessMs / scene.ProfiledFrames:0.00} ms (most {scene.ProcessMaxMs:0.0}), drawing {scene.DrawMs / scene.ProfiledFrames:0.00} ms, calls {calls / frames:0}, items {objects / frames:0}, frame {whole:0.0} ms");
        scene.Battle.ProfileOn = false; GD.Print("draw-speed:   of the updates, ms a frame: " + string.Join(", ", System.Linq.Enumerable.Take(System.Linq.Enumerable.OrderByDescending(scene.Battle.Profile, e => e.Value.Ms), 6).Select(e => $"{e.Key} {e.Value.Ms / scene.ProfiledFrames:0.00}")));
    }
}
