using System.Collections.Generic;
using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>The campaigns of the port's own checks with the remake over them: its rules, its panel and its autosaves (docs/remake.md). The same variables as for campaign-finish and campaign-tour; REMAKE_PART=finish|tour runs one of the two.</summary>
public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeCampaignChecks()
    {
        async System.Threading.Tasks.Task Frames(int count) { for (int i = 0; i < count; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        DisplaySettings.UseStrongAi(); await Frames(2); RemakeOverlay.LegendsOn = System.Environment.GetEnvironmentVariable("REMAKE_LEGENDS") == "1"; var director = RemakeDirector.Install(GetTree()); string part = System.Environment.GetEnvironmentVariable("REMAKE_PART") ?? "";
        // On every map the hero comes to, the rules of the remake are on and its panel lies over the mission.
        var maps = new SortedSet<int>(); var wrong = new SortedSet<int>(); RemakeOverlay? seen = null;
        void Look()
        {
            if (!GodotObject.IsInstanceValid(seen)) seen = null; seen ??= GetChildren().OfType<SkirmishMain>().SelectMany(g => g.GetChildren().OfType<RemakeOverlay>()).FirstOrDefault();
            if (seen is { SummaryOpen: true }) seen.ShowSummary(false);   // the player presses a key: the time stands behind «Где вы остановились» after every load
            if (seen?.GetParent() is not SkirmishMain { Battle: { } b }) return; maps.Add(MapAssets.Current); if (b.Rules is not { HeroReturns: true, AutoRepair: true, TowerKinds: true, AiLevel: > 0 }) wrong.Add(MapAssets.Current);
        }
        GetTree().ProcessFrame += Look;
        try { if (part != "tour") await CampaignFinishChecks(); if (part != "finish") await CampaignTourChecks(); }
        finally { GetTree().ProcessFrame -= Look; director.QueueFree(); await Frames(1); RemakeOverlay.LegendsOn = true; }
        Check(maps.Count >= 2 && wrong.Count == 0, $"The rules of the remake hold on the maps {string.Join(", ", maps)} (without them: {string.Join(", ", wrong)})");
    }
}
