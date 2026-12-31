using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeLegendAutoChecks()
    {
        async System.Threading.Tasks.Task Frames(int n = 2) { for (int k = 0; k < n; k++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false;
        int slot = 9975; while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        string root = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"northwind-c167-auto-{Guid.NewGuid():N}"); System.IO.Directory.CreateDirectory(root);
        SkirmishMain? game = null; RemakeDirector? director = null;
        async System.Threading.Tasks.Task<RemakeOverlay?> Fresh(bool survival = false, string? load = null, int map = 1)
        {
            game?.QueueFree(); await Frames();
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath) = (slot, "Олег", 0, map != 1, survival, load == null, map, load);
            game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); game.ProcessMode = ProcessModeEnum.Disabled;
            game.CampaignSavePath = System.IO.Path.Combine(root, $"campaign-{Guid.NewGuid():N}.sav"); AddChild(game); await Frames(3);
            Check(game.ReadyToPlay, "The actual campaign scene is ready");
            GD.Print($"C167 auto scene: map={game.Battle.Map.MapNumber}, survival={game.Battle.Survival}, image={game.Battle.LoadedFromImage}, legends={game.Battle.Legends}");
            var overlay = game.GetChildren().OfType<RemakeOverlay>().SingleOrDefault(); overlay?.SetProcess(false); return overlay;
        }
        try
        {
            Check(await Fresh() == null && !game!.Battle.Legends && game.Battle.LocalLegends.Count == 0 && SkirmishMain.ExtraFrames == null, "The actual port scene has neither automatic legends nor remake frames");
            game!.QueueFree(); game = null; await Frames(); director = RemakeDirector.Install(GetTree());
            var overlay = (await Fresh())!; var battle = game!.Battle;
            Check(battle.Legends && battle.LocalLegends.Count == 3 && battle.LocalLegends.All(s => s.Actor is { Health: 300 }), "The ordinary campaign overlay creates all three without a manual order");
            int count = battle.Actors.Count; overlay.TickLegends(); overlay.TickLegends();
            Check(battle.Actors.Count == count && battle.Journal.Count(e => e.Op == "Legends") == 1, "Repeated policy ticks keep exactly one recorded birth order");
            if (DisplayServer.GetName() != "headless") { game.SelectOne(battle.LocalLegends[0].Actor!.Id); game.FocusWorld(battle.LocalLegends[0].Actor!.Position); game.QueueRedraw(); overlay.Panel.QueueRedraw(); await RemakeShot("remake-legends-enabled"); }
            var bytes = Godot.FileAccess.GetFileAsBytes("res://tests/fixtures/save-compatibility/1101-map1-500.sav");
            string old = System.IO.Path.Combine(root, "actual-1101.sav");
            // The historical fixture is a packed body, not a physical save container.
            // Preserve its old image and journal while writing the outer file with the normal API.
            var legacy = SkirmishSave.Unpack(bytes); MapAssets.Current = 1;
            using (var source = SkirmishMain.RestoreSkirmish(legacy)) SkirmishSave.Write(old, legacy, source);
            overlay = (await Fresh(load: old))!; battle = game!.Battle;
            Check(battle.LoadedFromImage && battle.Legends && battle.LocalLegends.Count == 3 && battle.Journal.Count(e => e.Op == "Legends") == 1, "The actual pre-rule1101 image gains legends automatically on its already-started map1");
            string occupied = System.IO.Path.Combine(root, "occupied-1101.sav"); MapAssets.Current = 1;
            using (var source = SkirmishMain.RestoreSkirmish(SkirmishSave.Unpack(bytes)))
            {
                var other = source.SpawnForTest(18, new(16, 64), 15);
                Check(!source.Legends && other.Record[3] == Skirmish.LegendOwner, "The occupied control is a real old image with a controlled extra resident");
                SkirmishSave.Write(occupied, SkirmishSave.Capture(source, "C167 occupied", 1, image: true), source);
            }
            overlay = (await Fresh(load: occupied))!; battle = game!.Battle; overlay.TickLegends();
            Check(overlay.MapActive && !battle.Legends && battle.Actors.Any(a => a.Record[3] == Skirmish.LegendOwner && a.LegendName == null) && battle.Journal.All(e => e.Op != "Legends"), "An occupied old scene stays playable and keeps its original resident without an activation order");
            Check(overlay.Notice == RemakeOverlay.LegendBusyNotice, "The occupied-save notice uses player-facing language");
            var image = WorldImage.Write(battle); overlay.Tell("Другой сигнал"); overlay.TickLegends(); overlay.TickLegends();
            Check(overlay.Notice == "Другой сигнал" && image.SequenceEqual(WorldImage.Write(battle)), "Later policy ticks neither flood the notice nor mutate the refused world");
            if (DisplayServer.GetName() != "headless") { overlay.Tell(RemakeOverlay.LegendBusyNotice); overlay.QueueRedraw(); await RemakeShot("remake-legends-busy-save"); }
            overlay = (await Fresh(survival: true))!;
            Check(game!.Battle.Survival && !game.Battle.Legends && game.Battle.LocalLegends.Count == 0 && game.Battle.Journal.All(e => e.Op != "Legends"), "Survival keeps its own encounters and does not inherit campaign legends");
            overlay = (await Fresh(map: 4))!;
            Check(game!.Battle.Map.MapNumber == 4 && !game.Battle.Legends && game.Battle.LocalLegends.Count == 0, "The map1 trio is not enabled on another actual scene map");
            GD.Print("C167 overlay activation, actual legacy image, occupied save/one notice, port/Survival/other-map isolation PASS");
        }
        finally
        {
            game?.QueueFree(); director?.QueueFree(); await Frames();
            foreach (string kind in new[] { "game", "campaign", "auto" }) { string p = SkirmishMain.SlotFile(kind, slot); if (System.IO.File.Exists(p)) System.IO.File.Delete(p); }
            if (System.IO.Directory.Exists(root)) System.IO.Directory.Delete(root, true);
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before; RemakeSettings.Keep = kept;
        }
    }
    private async System.Threading.Tasks.Task RemakeLegendsChecks()
    {
        RemakeLegendSiteChecks(); RemakeLegendHealthChecks(); RemakeLegendSpawnChecks(); RemakeLegendHitChecks();
        RemakeLegendTerritoryChecks(); RemakeLegendReturnChecks(); RemakeLegendBuildingChecks();
        await RemakeLegendUiChecks(); await RemakeLegendTravelChecks(); await RemakeLegendAutoChecks();
    }
}
