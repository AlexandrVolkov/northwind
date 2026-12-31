using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>31.12 (<c>remake-legend-look</c>): the legends are drawn by their own models (remake/LegendModels.cs), every other unit by its own frames.
/// With a display it leaves build/legend-look-*.png: each legend beside a knight and a ballista.</summary>
public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeLegendLookChecks()
    {
        async System.Threading.Tasks.Task Frames(int count = 2) { for (int n = 0; n < count; n++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false; bool drawn = DisplayServer.GetName() != "headless"; if (drawn) GetWindow().Size = new(1280, 960);
        await Frames(); var director = RemakeDirector.Install(GetTree()); SkirmishMain? game = null;
        string campaign = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"northwind-legend-look-{System.Guid.NewGuid():N}.sav");
        try
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath) = (9969, "Олег", 0, false, false, true, 1, null);
            game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); game.CampaignSavePath = campaign; AddChild(game); await Frames(3);
            var b = game.Battle; b.AiEnabled = false; b.Paused = true; game.ShowFog = false; b.SetCheats(SkirmishCheats.OpenMap);
            Check(b.Legends && b.LocalLegends.Count == 3, "Three legends on map 1");
            foreach (var site in b.LocalLegends)
            {
                var actor = site.Actor!; var picture = game.PictureOf(actor);
                Check(SkirmishMain.LookOf?.Invoke(b, actor) is (LegendModels.File, _) && picture?.Frame.TemplateFile == LegendModels.File, $"{site.Name} is drawn by its own model ({picture?.Frame.TemplateFile} {picture?.Frame.TemplateIndex}:{actor.Frame})");
                var knight = b.SpawnForTest(18, actor.Cell + new Vector2I(-3, 1), 0); var ballista = b.SpawnForTest(26, actor.Cell + new Vector2I(4, 1), 0);
                Check(game.PictureOf(knight)?.Frame.TemplateFile == "ARMY__02.DAT" && SkirmishMain.LookOf?.Invoke(b, knight) == null, "a knight beside it keeps his own frames");
                if (!drawn) continue;
                game.Camera.Zoom = Vector2.One * game.HudScale * 1.3f; Input.WarpMouse(new Vector2(5, 5)); game.FocusWorld(actor.Position); await Frames(4); await RemakeShot($"legend-look-{site.Key}");
            }
            var bear = b.SpawnForTest(3, new(100, 100), 7, "ARMY__05.DAT"); Check(SkirmishMain.LookOf?.Invoke(b, bear) == null, "An ordinary bear is no legend");
        }
        finally
        {
            game?.QueueFree(); director.QueueFree(); await Frames(2); RemakeSettings.Keep = kept; System.IO.File.Delete(campaign);
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
        }
    }
}
