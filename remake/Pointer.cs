using Godot;
namespace Northwind.Remake;

/// <summary>The pointer of the original over every window of the remake. The letters of the port, which draw it, are hidden under a window and lie below the map of the campaign.</summary>
public partial class Pointer(SkirmishMain game, RemakeOverlay overlay) : Control
{
    public override void _Ready() { SetAnchorsPreset(LayoutPreset.FullRect); MouseFilter = MouseFilterEnum.Ignore; TextureFilter = TextureFilterEnum.Nearest; game.Hud.PointerElsewhere = true; }
    public override void _Process(double delta) => QueueRedraw();
    /// <summary>A window has the plain arrow, whatever order waits under it.</summary>
    public bool Plain => overlay.WindowOpen || game.CampaignMapOpen;
    /// <summary>The settings of the port draw their own.</summary>
    public bool Shown => IsVisibleInTree() && !DisplaySettings.WindowOpen;
    public override void _Draw()
    {
        if (!Shown || !GetViewport().GetVisibleRect().HasPoint(GetViewport().GetMousePosition())) return;
        float scale = game.Hud.GetGlobalTransformWithCanvas().Scale.X; DrawSetTransform(GetLocalMousePosition(), 0, Vector2.One * scale); game.Hud.DrawPointer(this, Vector2.Zero, Plain);
    }
}
