using Godot;
namespace Northwind.Remake;

/// <summary>Lives beside the current scene for the whole game and adds a <see cref="RemakeOverlay"/> to every mission scene of the port. The port itself knows nothing about the remake.</summary>
public partial class RemakeDirector : Node
{
    public static RemakeDirector Install(SceneTree tree)
    {
        if (tree.Root.GetNodeOrNull<RemakeDirector>("Remake") is { } running) return running;
        var director = new RemakeDirector { Name = "Remake" }; tree.Root.AddChild(director); return director;
    }
    public override void _EnterTree() { GetTree().NodeAdded += Attach; SkirmishMain.ExtraRules = Rules; SkirmishMain.SoftPanorama = true; SkirmishMain.TowerLook = (TowerTops.Frame, TowerTops.Draw); SkirmishMain.SmithyLook = SmithyLook.Draw; SkirmishMain.GradeLook = GradeLook.Draw; SkirmishMain.ExtraFrames = LegendPictures.Frames; SkirmishMain.LookOf = LegendModels.Look; SkirmishMain.CorpseLookOf = LegendModels.CorpseLook; SkirmishMain.OverTreesOf = LegendModels.OverTrees; /* C167: existing warrior guise for Leshy, alongside the horde frames. */ }
    public override void _ExitTree() { GetTree().NodeAdded -= Attach; SkirmishMain.ExtraRules = null; SkirmishMain.SoftPanorama = false; SkirmishMain.TowerLook = null; SkirmishMain.SmithyLook = null; SkirmishMain.GradeLook = null; SkirmishMain.ExtraFrames = null; SkirmishMain.LookOf = null; SkirmishMain.CorpseLookOf = null; SkirmishMain.OverTreesOf = null; }
    /// <summary>The rules of the remake (docs/remake.md, «Новые правила»): all of them are off in the port.</summary>
    public static void Rules(SkirmishRules rules) { rules.HeroReturns = true; rules.AutoRepair = true; rules.TowerKinds = true; rules.Smithy = true; rules.Grades = true; rules.Skills = true; rules.Bribes = true; rules.Balance = 1; rules.WoundedHome = true; rules.CarefulAxes = true; rules.PaceTogether = true; rules.Retreats = true; rules.ExtraTribute = true; rules.Trades = true; rules.FreeOrdersReturnNothing = true; rules.HeroSkills = true; rules.RichStart = true; rules.ClearBushes = true; rules.GrowingReach = true; rules.ChooseResearch = true; rules.AiLevel = DisplaySettings.OriginalAi ? 0 : Math.Min(10, 1 + SkirmishMain.MapsBehind); }
    private static void Attach(Node node)
    {
        if (node is not SkirmishMain game) return;
        if (GameSession.NewGame && System.IO.Directory.Exists(System.IO.Path.GetDirectoryName(ReturnPoints.PathOf(0)))) ReturnPoints.Clear();
        // After its own _Ready, so that the overlay is the last child: drawn over the world of the port and first to get the input.
        game.Ready += () => game.AddChild(new RemakeOverlay(game));
    }
}
