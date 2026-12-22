using Godot;
using Northwind;
using System.Text.Json;
using System.Threading.Tasks;

public partial class TestRunner
{
    private async Task CampaignMapUiChecks()
    {
        string report = System.Environment.GetEnvironmentVariable("NORTHWIND_MAP_UI_REPORT") ?? "build/campaign-map-ui.json";
        string root = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "northwind-c122-" + Guid.NewGuid().ToString("N")); System.IO.Directory.CreateDirectory(root);
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        SkirmishMain? scene = null; var rows = new List<object>();
        void Row(string action, string expected, string actual) => rows.Add(new { action, expected, actual, match = expected == actual });
        try
        {
            int slot = 9950; while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
            GameSession.Slot = slot; GameSession.HeroName = "Олег"; GameSession.HeroRecord = 0; GameSession.TestMode = false; GameSession.NewGame = true; GameSession.StartMap = 1; GameSession.LoadPath = null; MapAssets.Current = 1;
            scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.CampaignSavePath = System.IO.Path.Combine(root, "campaign.sav"); AddChild(scene);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); Check(scene.ReadyToPlay && !scene.Battle.Rules.TestMode, "C122 ordinary scene starts");
            var window = scene.ToggleCampaignMap(); var mark = window.Marks().First(); var point = new Vector2(mark.X, mark.Y);
            Row("left opens summary", "True", OpenLeft().ToString());
            window.Click(point, true); Row("right closes open summary", "False", (window.Selected != null).ToString());
            window.Click(point, true); Row("right on closed summary", "False", (window.Selected != null).ToString());
            window.Click(Vector2.Zero, true); window.Click(point, false);
            window._GuiInput(new InputEventMouseMotion { Position = Vector2.Zero }); Row("hover outside closes summary", "False", (window.Selected != null).ToString());
            window.Click(Vector2.Zero, true);
            scene._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.Escape, Pressed = true }); Row("Escape closes map", "False", scene.CampaignMapOpen.ToString());
            if (!scene.CampaignMapOpen) scene.ToggleCampaignMap();
            scene._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.Tab, Pressed = true }); Row("Tab closes map", "False", scene.CampaignMapOpen.ToString());
            if (!scene.CampaignMapOpen) scene.ToggleCampaignMap();
            scene._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.Space, Pressed = true }); Row("Space keeps world pause state while showing overlay", "False", scene.Battle.Paused.ToString());
            if (scene.Battle.Paused) scene._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.Space, Pressed = true });
            scene._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.M, Pressed = true }); Row("M toggles map (port shortcut)", "False", scene.CampaignMapOpen.ToString());
            if (!scene.CampaignMapOpen) scene.ToggleCampaignMap();
            long updates = scene.Battle.UpdatesRun; scene._Process(1.0); Row("world updates during map view", "0", (scene.Battle.UpdatesRun - updates).ToString());
            System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(System.IO.Path.GetFullPath(report))!); System.IO.File.WriteAllText(report, JsonSerializer.Serialize(new { formatVersion = 1, rows }, new JsonSerializerOptions { WriteIndented = true }));
            Check(rows.Count == 9, "C122 UI diagnostic records all nine interactions without claiming campaign parity");
            bool OpenLeft() { window.Click(point, false); return window.Selected != null; }
        }
        finally
        {
            if (scene != null) { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before; System.IO.Directory.Delete(root, true);
        }
    }
}
