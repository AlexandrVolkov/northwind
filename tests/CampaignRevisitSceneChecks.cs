using Godot;
using Northwind;
using System.Text.Json;
using System.Threading.Tasks;

public partial class TestRunner
{
    private sealed record RevisitMarker(string File, int Template, byte Owner, Vector2 Position, int Health, uint Cell);
    private static RevisitMarker SetRevisitMarker(Skirmish battle, int map)
    {
        var actor = battle.Actors.FirstOrDefault(a => !a.Hero && a.Structure && a.Alive)
            ?? battle.Actors.First(a => !a.Hero && a.Alive);
        actor.Health = 37 + map;
        battle.Map.Cells[0] ^= 0x10000;
        return new(actor.Source.TemplateFile, actor.Source.TemplateIndex, actor.Record[3], actor.Position, actor.Health, battle.Map.Cells[0]);
    }
    private static (int? Health, uint Cell) GetRevisitMarker(Skirmish battle, RevisitMarker marker)
    {
        var actor = battle.Actors.FirstOrDefault(a => a.Source.TemplateFile == marker.File && a.Source.TemplateIndex == marker.Template && a.Record[3] == marker.Owner && a.Position == marker.Position);
        return (actor?.Health, battle.Map.Cells[0]);
    }
    private static bool RevisitHasRecord(string path, (int X, int Y) place)
    {
        if (!System.IO.File.Exists(path)) return false;
        byte[] ds = new byte[0x30000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(0x2b8));
        var dos = new FileSaveDos(path);
        try { var box = new OriginalSaveContainer(ds, dos); box.Find(0x11u | (uint)place.X << 16 | (uint)place.Y << 24); bool found = !box.Cf; box.Finish(); return found; }
        finally { dos.Close(); }
    }
    private async Task CampaignRevisitSceneChecks()
    {
        string report = System.Environment.GetEnvironmentVariable("NORTHWIND_REVISIT_REPORT") ?? "build/campaign-revisit-scene.json";
        string root = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "northwind-c120-" + Guid.NewGuid().ToString("N"));
        System.IO.Directory.CreateDirectory(root);
        var previous = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        var rows = new List<object>(); var episode = CampaignEpisode.Load(); int reached = 0;
        try
        {
            string[] names = ["Олег", "Игорь", "Эйрик"];
            for (int hero = 0; hero < 3; hero++)
            {
                int slot = 9800 + hero;
                while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot += 10;
                GameSession.Slot = slot; GameSession.HeroName = names[hero]; GameSession.HeroRecord = hero;
                GameSession.TestMode = false; GameSession.NewGame = true; GameSession.LoadPath = null; GameSession.StartMap = 1; MapAssets.Current = 1;
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled;
                scene.CampaignSavePath = System.IO.Path.Combine(root, $"{hero}.sav"); AddChild(scene);
                try
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    Check(scene.ReadyToPlay && !scene.Battle.Rules.TestMode, $"C120 ordinary scene starts for {names[hero]}");
                    var markers = new Dictionary<int, RevisitMarker>();
                    // the hero's own first map, then the two next ones along its row (since 21.12 every hero starts on his own map)
                    foreach (int target in hero == 0 ? new[] { 2, 3, 2, 3, 2, 1 } : hero == 1 ? [8, 9, 8, 9, 8, 7] : [8, 7, 8, 7, 8, 9])
                    {
                        int from = MapAssets.Current; bool visited = markers.ContainsKey(target); string error = ""; bool crossed = false;
                        (int? Health, uint Cell)? actual = null;
                        var here = scene.Battle.CampaignPlace is { } cp ? (X: (int)cp.X, Y: (int)cp.Y) : episode.PlaceOf(from)!.Value;
                        var there = episode.PlaceOf(target)!.Value;
                        try
                        {
                            if (!markers.ContainsKey(from)) markers[from] = SetRevisitMarker(scene.Battle, from);
                            int direction = Enumerable.Range(0, 8).Where(d => d % 2 == 0).First(d =>
                            { var step = OriginalCampaignExit.Steps[d]; return here.X + step.Dx == there.X && here.Y + step.Dy == there.Y; });
                            var edge = WalkEdge(scene.Battle, direction, target) ?? throw new InvalidOperationException("No usable border cell");
                            Put32(scene.Battle.Hero.Record, 4, edge.X); Put32(scene.Battle.Hero.Record, 8, edge.Y);
                            crossed = scene.CheckBorderCrossing();
                            if (crossed && MapAssets.Current == target) { reached++; if (visited) actual = GetRevisitMarker(scene.Battle, markers[target]); }
                        }
                        catch (Exception e) { error = e.GetType().Name + ": " + e.Message; }
                        RevisitMarker? expected = visited ? markers[target] : null;
                        rows.Add(new { hero = names[hero], from, target, visited, crossed, actualMap = MapAssets.Current,
                            state11Source = RevisitHasRecord(scene.CampaignSavePath, here), state11Target = RevisitHasRecord(scene.CampaignSavePath, there),
                            expectedHealth = expected?.Health, actualHealth = actual?.Health, expectedCell = expected?.Cell, actualCell = actual?.Cell,
                            restored = visited && actual.HasValue && actual.Value.Health == expected!.Health && actual.Value.Cell == expected.Cell, error });
                    }
                }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
            }
            System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(System.IO.Path.GetFullPath(report))!);
            System.IO.File.WriteAllText(report, JsonSerializer.Serialize(new { formatVersion = 1, reached, rows }, new JsonSerializerOptions { WriteIndented = true }));
            Check(rows.Count == 18, "C120 diagnostic attempted all 18 borders; the report records restoration failures");
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = previous;
            System.IO.Directory.Delete(root, true);
        }
    }
}
