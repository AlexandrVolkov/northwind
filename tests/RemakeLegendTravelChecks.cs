using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeLegendTravelChecks()
    {
        async System.Threading.Tasks.Task Frames(int count = 2) { for (int n = 0; n < count; n++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false; await Frames();
        int slot = 9960; while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        var director = RemakeDirector.Install(GetTree()); SkirmishMain? game = null;
        string root = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"northwind-c167-travel-{Guid.NewGuid():N}"); System.IO.Directory.CreateDirectory(root);
        try
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath) = (slot, "Олег", 0, false, false, true, 1, null);
            game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); game.ProcessMode = ProcessModeEnum.Disabled;
            game.CampaignSavePath = System.IO.Path.Combine(root, "campaign.sav"); AddChild(game); await Frames(3);
            var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); overlay.SetProcess(false);
            var home = game.Battle; home.FrameBudgetMs = home.SearchTimeLimitMs = 0; home.AiEnabled = false;
            Check(home.Map.MapNumber == 1 && home.TryTakeLegends() && home.LocalLegends.Count == 3, "C167 real campaign begins with all three legend births");
            QuietLegendNeighbours(home); HordeSteps(home, 3); // Complete actual first native turns before combat.
            // Controlled melee impacts bypass reach, but damage and death are the actual game resolvers.
            foreach (var site in home.LocalLegends)
            {
                int hits = 0;
                while (site.Actor!.Alive && hits++ < 1000) LegendControlledHit(home, home.Hero, site.Actor);
                GD.Print($"C167 travel impact {site.Key}: hits={hits}, hp={site.Actor!.Health}, removed={site.Actor.Removed}, dying={site.Actor.Dying}, hit={site.WasHit}");
                Check(site.Actor.Health == 0 && site.WasHit, $"{site.Key}: actual damage reaches zero, not a direct HP assignment");
                int tail = 0;
                for (; tail < 300 && !site.Actor.Removed; tail++) HordeSteps(home, 1);
                Check(site.Actor is { Health: 0, Removed: true }, $"{site.Key}: the real native death script completes removal in {tail} updates");
                GD.Print($"C167 travel death {site.Key}: {hits} actual melee impacts, {tail} native death updates");
            }
            void Play(int count)
            {
                game.Battle.FrameBudgetMs = game.Battle.SearchTimeLimitMs = 0;
                for (int n = 0; n < count; n++) { long was = game.Battle.UpdatesRun; HordeSteps(game.Battle, 1); game.Campaign.Count((int)(game.Battle.UpdatesRun - was)); }
            }
            bool Cross(int target)
            {
                var here = game.Battle.CampaignPlace!.Value; var there = CampaignEpisode.Load().PlaceOf(target)!.Value;
                int direction = new[] { 0, 2, 4, 6 }.First(k => (here.X + OriginalCampaignExit.Steps[k].Dx, here.Y + OriginalCampaignExit.Steps[k].Dy) == (there.X, there.Y));
                var edge = WalkEdge(game.Battle, direction, target) ?? throw new InvalidDataException("C167 controlled campaign edge unavailable");
                Put32(game.Battle.Hero.Record, 4, edge.X); Put32(game.Battle.Hero.Record, 8, edge.Y);
                return game.CheckBorderCrossing() && MapAssets.Current == target;
            }
            void StillDead(string stage)
            {
                var b = game.Battle; Check(b.Legends && b.LocalLegends.Count == 3, $"{stage}: the once-only site plan remains active");
                foreach (var site in b.LocalLegends)
                    Check(site.Actor is { Health: 0 } && b.Actors.Count(a => a.LegendName == site.Name) <= 1 && !b.Actors.Any(a => a.LegendName == site.Name && a.Alive), $"{stage}: {site.Key} stays dead without a replacement");
            }
            Play(100); StillDead("before departure");
            Check(Cross(4) && game.LeftWorldAt((0, 0)) == home && game.Battle.Map.MapNumber == 4, "Real Depart/FirstArrival keeps the dead map-1 world on map 4");
            Play(100); string save = System.IO.Path.Combine(root, "outer.sav");
            Check(game.SaveGame(save, "C167 dead legends"), "The outer game save on map 4 writes the parked map 1");
            Check(Cross(1) && ReferenceEquals(game.Battle, home), "Unsaved return reopens the actual original world reference");
            StillDead("in-memory return"); home = game.Battle; Play(100); StillDead("continued in-memory return");
            Check(game.LoadGame(save) && MapAssets.Current == 4 && game.LeftPlaces.Contains((0, 0)) && game.LeftWorldAt((0, 0)) == null, "Outer LoadGame discards the live map-1 reference and leaves only its packed save");
            Check(Cross(1) && !ReferenceEquals(game.Battle, home) && game.Battle.LoadedFromImage, "Packed return really restores the saved image through ComeBack");
            StillDead("packed return"); game.Battle.TakeLegends(); Play(300); StillDead("reapplied order after packed return");
            var restored = game.Battle; string again = System.IO.Path.Combine(root, "returned.sav");
            Check(game.SaveGame(again, "C167 returned") && game.LoadGame(again) && !ReferenceEquals(game.Battle, restored), "A second full save/load after return reconstructs the active world");
            StillDead("active-map reload");
            GD.Print("C167 real deaths, in-memory and packed campaign returns, active save/load PASS; automatic campaign activation");
        }
        finally
        {
            game?.QueueFree(); director.QueueFree(); await Frames();
            foreach (string kind in new[] { "game", "campaign", "auto" }) { string p = SkirmishMain.SlotFile(kind, slot); if (System.IO.File.Exists(p)) System.IO.File.Delete(p); }
            if (System.IO.Directory.Exists(root)) System.IO.Directory.Delete(root, true);
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
            RemakeSettings.Keep = kept;
        }
    }
}
