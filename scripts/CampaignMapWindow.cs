using Northwind;
using System.Linq;
using Godot;

/// <summary>The window of the campaign map (docs/campaign-map.md): the background of the map (HISTORY.SPR, 640x480) and the flags of <see cref="CampaignMapFlags"/> over it; a click on a flag shows the strength and the
/// population of its army. The window of the settlement (1AA12, 50/51) is not ported yet.</summary>
public partial class CampaignMapWindow : Control
{
    private Texture2D? _link, _map, _flags, _small, _large, _portraits;
    public CampaignState? State { get; set; }
    public byte Player { get; set; }
    /// <summary>The region the map shows: the one of the last snapshot (1A3E3 takes the region of the mission).</summary>
    public int Region => State?.LastRegion ?? -1;
    public CampaignMapFlags.Flag? Selected { get; private set; }

    public CampaignMapFlags.Flag[] Marks() => State == null ? [] : CampaignMapFlags.Build(State.Regions, Region, CampaignState.Armies, Player).ToArray();
    public CampaignMapFlags.Flag[] Flags() => State == null ? [] : CampaignMapFlags.Build(State.Regions, Region, CampaignState.Armies, Player).Where(f => f.Kind == CampaignMapFlags.Kind.Flag).ToArray();

    public override void _Ready()
    {
        CustomMinimumSize = new Vector2(640, 480); Size = CustomMinimumSize; MouseFilter = MouseFilterEnum.Stop;
        _map = GD.Load<Texture2D>("res://assets/imported/interface/campaign_map.png"); _flags = GD.Load<Texture2D>("res://assets/imported/interface/campaign_flags.png");
        _link = GD.Load<Texture2D>("res://assets/imported/interface/campaign_link.png");
        _small = GD.Load<Texture2D>("res://assets/imported/interface/window_settlement.png"); _large = GD.Load<Texture2D>("res://assets/imported/interface/window_scroll.png");
        _portraits = GD.Load<Texture2D>("res://assets/imported/interface/hero_portraits.png");
    }

    /// <summary>The flag under the point (1A840: the distance to the centre is below 16).</summary>
    public CampaignMapFlags.Flag? FlagAt(Vector2 point)
    {
        foreach (var f in Flags()) if (new Vector2(f.X, f.Y).DistanceTo(point) < 16) return f;
        return null;
    }

    /// <summary>1B0D9: the window of size (w, h) centred on (x, y), moved onto the screen 640x480.</summary>
    public static Rect2I Place(int x, int y, int w, int h)
    {
        int left = System.Math.Max(0, x - w / 2) + w, top = System.Math.Max(0, y - h / 2) + h;
        if (left >= 0x280) left = 0x280; if (top >= 0x1e0) top = 0x1e0;
        return new Rect2I(left - w, top - h, w, h);
    }

    /// <summary>1AA12 mode 2 / 1AA71: the window of the selected flag is 250x150 (50), the one of the own army 250x200 (51), placed from the flag minus 8 (1AB2A, 1AC2C).</summary>
    public Rect2I WindowRect() => Selected is { } f ? Place(f.X - 8, f.Y - 8, 250, f.Own ? 200 : 150) : default;

    /// <summary>1AA12 mode 1 (click): without an open window a click inside the flag (16x16 around its centre, 18699: the interior) opens it; with an open window a click outside it or a right click closes it (1AAC1..1AAD5).</summary>
    public void Click(Vector2 point, bool right)
    {
        if (Selected is { } open)
        {
            var r = WindowRect(); bool inside = point.X > r.Position.X && point.Y > r.Position.Y && point.X < r.End.X && point.Y < r.End.Y;
            if (!inside || right) Selected = null;
        }
        else foreach (var f in Flags())
            if (point.X > f.X - 8 && point.Y > f.Y - 8 && point.X < f.X + 8 && point.Y < f.Y + 8) { Selected = f; break; }
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent e)
    {
        if (e is InputEventMouseButton { Pressed: true } b && b.ButtonIndex is MouseButton.Left or MouseButton.Right) { Click(b.Position, b.ButtonIndex == MouseButton.Right); AcceptEvent(); }
    }

    private static string Cp866(byte[] data, int at, int length)
    {
        var sb = new System.Text.StringBuilder();
        for (int i = 0; i < length && data[at + i] != 0; i++)
        {
            int c = data[at + i];
            sb.Append(c < 0x80 ? (char)c : c < 0xb0 ? (char)(0x410 + c - 0x80) : c >= 0xe0 && c < 0xf0 ? (char)(0x440 + c - 0xe0) : '?');
        }
        return sb.ToString();
    }

    public override void _Draw()
    {
        if (_map != null) DrawTexture(_map, Vector2.Zero);
        foreach (var f in Marks())
        {
            var at = new Rect2(f.X - 8, f.Y - 8, 16, 16);
            if (f.Kind == CampaignMapFlags.Kind.Link) { if (_link != null) DrawTexture(_link, at.Position); continue; }
            int s = f.Sprite & 0x7f;
            if (s > 34) { DrawCircle(at.GetCenter(), 4, Colors.Yellow); continue; }   // HISTORY 35.. (leader marks of the armies 3..7) are large pictures: not imported, adapter
            if (_flags != null) DrawTextureRectRegion(_flags, at, new Rect2(s % 8 * 16, s / 8 * 16, 16, 16));
            if (f.Own && f.Kind == CampaignMapFlags.Kind.Flag) DrawRect(new Rect2(f.X - 9, f.Y - 9, 18, 18), Colors.Yellow, false);
        }
        if (Selected is { } sel && State != null)
        {
            var r = WindowRect(); var font = ThemeDB.FallbackFont;
            int rec = sel.Region * OriginalCampaignRegions.Region + 1 + sel.Army * OriginalCampaignRegions.Record;
            var back = sel.Own ? _large : _small; if (back != null) DrawTexture(back, r.Position);
            string name = Cp866(State.Regions, rec + 0x37, 20), note = Cp866(State.Regions, rec + 0x23, 20);
            DrawString(font, new Vector2(r.Position.X + 5, r.Position.Y + 18), name, HorizontalAlignment.Center, 240, 16, Colors.White);   // 1AB66: the name over the width of the window
            if (_portraits != null) { int n = State.Regions[rec + 0x22] & 31; DrawTextureRectRegion(_portraits, new Rect2(r.Position.X + 0xa2, r.Position.Y + 0x28, 64, 70), new Rect2(n % 8 * 64, n / 8 * 70, 64, 70)); }
            DrawString(font, new Vector2(r.Position.X + 0x10, r.Position.Y + 0x73 + 12), note, HorizontalAlignment.Left, -1, 14, Colors.White);
            DrawString(font, new Vector2(r.Position.X + 0x10, r.Position.Y + 0x25 + 12), $"Население : {System.BitConverter.ToUInt32(State.Regions, rec + 0x1c)}", HorizontalAlignment.Left, -1, 14, Colors.White);
            DrawString(font, new Vector2(r.Position.X + 0x10, r.Position.Y + 0x35 + 12), $"Постройки : {State.Regions[rec + 0x1b]}", HorizontalAlignment.Left, -1, 14, Colors.White);
        }
    }
}
