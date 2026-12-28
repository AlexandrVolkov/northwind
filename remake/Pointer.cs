using System;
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
    /// <summary>A blow of the axe in ms; the middle of its blade in the picture, which hits the place of the pointer.</summary>
    private const int Beat = 450; private static readonly Vector2 Edge = new(25, 22);
    public override void _Draw()
    {
        if (!Shown || !GetViewport().GetVisibleRect().HasPoint(GetViewport().GetMousePosition())) return;
        float scale = game.Hud.GetGlobalTransformWithCanvas().Scale.X; var at = GetLocalMousePosition();
        if (!Plain && game.CursorFamily == OriginalOrderCursor.Timber)
        {   // the chips of the original are hardly seen before the firs: the axe that cuts them, from the raised one to the blow
            double beat = Time.GetTicksMsec() % Beat / (double)Beat; float turn = beat < .6 ? Mathf.Lerp(0, -.75f, (float)Mathf.SmoothStep(0, .6, beat)) : Mathf.Lerp(-.75f, 0, (float)Math.Min(1, (beat - .6) / .15));
            DrawSetTransform(at - Edge * scale * 1.25f, turn, Vector2.One * scale * 1.25f); game.Hud.DrawCursorFrame(this, Vector2.Zero, OriginalOrderCursor.Select.First);
        }
        DrawSetTransform(at, 0, Vector2.One * scale); game.Hud.DrawPointer(this, Vector2.Zero, Plain); DrawSetTransform(Vector2.Zero);
    }
}
