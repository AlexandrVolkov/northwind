using Northwind;
using System.Linq;
using Godot;

/// <summary>The window of the campaign map (docs/campaign-map.md): the background of the map (HISTORY.SPR, 640x480) and the flags of <see cref="CampaignMapFlags"/> over it; a click on a flag shows the strength and the
/// population of its army. The window of the settlement (1AA12, 50/51) is not ported yet.</summary>
public partial class CampaignMapWindow : Control
{
    private Texture2D? _map, _flags;
    public CampaignState? State { get; set; }
    public byte Player { get; set; }
    public CampaignMapFlags.Flag? Selected { get; private set; }

    public CampaignMapFlags.Flag[] Flags() => State == null ? [] : CampaignMapFlags.Build(State.Regions, CampaignState.Columns, CampaignState.Armies, Player).ToArray();

    public override void _Ready()
    {
        CustomMinimumSize = new Vector2(640, 480); Size = CustomMinimumSize; MouseFilter = MouseFilterEnum.Stop;
        _map = GD.Load<Texture2D>("res://assets/imported/interface/campaign_map.png"); _flags = GD.Load<Texture2D>("res://assets/imported/interface/campaign_flags.png");
    }

    /// <summary>The flag under the point (1A840: the distance to the centre is below 16).</summary>
    public CampaignMapFlags.Flag? FlagAt(Vector2 point)
    {
        foreach (var f in Flags()) if (new Vector2(f.X, f.Y).DistanceTo(point) < 16) return f;
        return null;
    }

    public override void _GuiInput(InputEvent e)
    {
        if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } b) { Selected = FlagAt(b.Position); QueueRedraw(); AcceptEvent(); }
    }

    public override void _Draw()
    {
        if (_map != null) DrawTexture(_map, Vector2.Zero);
        foreach (var f in Flags())
        {
            int s = f.Sprite & 0x7f; if (_flags != null) DrawTextureRectRegion(_flags, new Rect2(f.X - 8, f.Y - 8, 16, 16), new Rect2(s % 8 * 16, s / 8 * 16, 16, 16));
            if (f.Own) DrawRect(new Rect2(f.X - 9, f.Y - 9, 18, 18), Colors.Yellow, false);
        }
        if (Selected is { } sel && State != null)
        {
            int rec = sel.Region * OriginalCampaignRegions.Region + 1 + sel.Army * OriginalCampaignRegions.Record;
            string text = $"Население: {System.BitConverter.ToUInt32(State.Regions, rec + 0x17)}  Сила: {State.Regions[rec + 0x1b]}";
            DrawString(ThemeDB.FallbackFont, new Vector2(8, 470), text, HorizontalAlignment.Left, -1, 16, Colors.White);
        }
    }
}
