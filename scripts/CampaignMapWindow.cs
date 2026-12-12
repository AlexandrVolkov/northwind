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
    public CampaignMapFlags.Flag? Selected { get; private set; }

    public CampaignMapFlags.Flag[] Marks() => State == null ? [] : CampaignMapFlags.Build(State.Regions, CampaignState.Armies, Player).ToArray();
    public CampaignMapFlags.Flag[] Flags() => State == null ? [] : CampaignMapFlags.Build(State.Regions, CampaignState.Armies, Player).Where(f => f.Kind == CampaignMapFlags.Kind.Flag).ToArray();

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
    public Rect2I WindowRect() => Selected is { } f ? Place(f.X - 8, f.Y - 8, 250, f.Own || f.Kind == CampaignMapFlags.Kind.Leader ? 200 : 150) : default;

    /// <summary>1AA12 mode 1 (click): without an open window a click inside the flag (16x16 around its centre, 18699: the interior) opens it; with an open window a click outside it or a right click closes it (1AAC1..1AAD5).</summary>
    public void Click(Vector2 point, bool right)
    {
        if (Selected is { } open)
        {
            var r = WindowRect(); bool inside = point.X > r.Position.X && point.Y > r.Position.Y && point.X < r.End.X && point.Y < r.End.Y;
            if (!inside || right) Selected = null;
        }
        else foreach (var f in Marks().Where(m => m.Kind != CampaignMapFlags.Kind.Link))   // 1A8A4 asks every record of the list; lines (1A8D1) ignore clicks, leader marks and the summary (1A901) open like flags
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

    /// <summary>One element of the settlement window: a text or a number at a place inside the window, or a picture (HISTORY/WORK number) of a size.</summary>
    public readonly record struct Item(string Kind, int X, int Y, uint Value, int W = 0, int H = 0);

    /// <summary>1AA12 mode 2 (OriginalCampaignWindows.DrawSettlement, verified in Unicorn by Codex, C32): the places inside the window, relative to its corner. The own window (51, 250x200) has the portrait at 64, the note at 139,
    /// the rows at 40/56 and three rows of resources (pictures 137h, 139h, 138h with the values +4Fh, +53h, +4Bh of the army record); the other one (50, 250x150) the portrait at 40, the note at 115, the rows at 37/53.</summary>
    public static Item[] SettlementLayout(byte[] regions, int record, bool large)
    {
        uint U32(int o) => System.BitConverter.ToUInt32(regions, record + o);
        int row = large ? 40 : 37;
        var items = new System.Collections.Generic.List<Item>
        {
            new("window", 0, 0, large ? 51u : 50u, 250, large ? 200 : 150),
            new("name", 0, 5, 0), new("portrait", 162, large ? 64 : 40, 195u + regions[record + 0x22], 64, 70), new("note", 194, large ? 139 : 115, 0),
            new("population", 16, row, U32(0x1c)), new("buildings", 16, row + 16, regions[record + 0x1b]),
        };
        if (large)
        {
            items.Add(new("picture", 16, 112, 0x137, 32, 16)); items.Add(new("number", 50, 116, U32(0x4f)));
            items.Add(new("picture", 16, 132, 0x139, 32, 16)); items.Add(new("number", 50, 136, U32(0x53)));
            items.Add(new("picture", 16, 152, 0x138, 32, 16)); items.Add(new("number", 50, 156, U32(0x4b)));
        }
        return items.ToArray();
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
        if (Selected is { Kind: CampaignMapFlags.Kind.Leader } lead)
        {   // 1A901 mode 2 with bit 0: 1AE0C draws the summary window 250x200; its contents (the sums [B1C0]+22h.., 1A40B) are not ported yet (Codex C39): the port shows the empty window (adapter)
            if (_large != null) DrawTexture(_large, WindowRect().Position);
        }
        else if (Selected is { } sel && State != null)
        {
            var r = WindowRect(); var font = ThemeDB.FallbackFont;
            int rec = sel.Region * OriginalCampaignRegions.Region + 1 + sel.Army * OriginalCampaignRegions.Record;
            var back = sel.Own ? _large : _small; if (back != null) DrawTexture(back, r.Position);
            string name = Cp866(State.Regions, rec + 0x37, 20), note = Cp866(State.Regions, rec + 0x23, 20);
            foreach (var it in SettlementLayout(State.Regions, rec, sel.Own))
            {
                var at = r.Position + new Vector2(it.X, it.Y);
                switch (it.Kind)
                {
                    case "name": DrawString(font, at + new Vector2(5, 13), name, HorizontalAlignment.Center, 240, 16, Colors.White); break;   // 1AB66: centred over the width
                    case "portrait": if (_portraits != null) { int n = State.Regions[rec + 0x22] & 31; DrawTextureRectRegion(_portraits, new Rect2(at, new Vector2(64, 70)), new Rect2(n % 8 * 64, n / 8 * 70, 64, 70)); } break;
                    case "note": DrawString(font, at + new Vector2(-font.GetStringSize(note, HorizontalAlignment.Left, -1, 14).X / 2, 12), note, HorizontalAlignment.Left, -1, 14, Colors.White); break;   // centred on 194
                    case "population": DrawString(font, at + new Vector2(0, 12), $"Население : {it.Value}", HorizontalAlignment.Left, -1, 14, Colors.White); break;
                    case "buildings": DrawString(font, at + new Vector2(0, 12), $"Постройки : {it.Value}", HorizontalAlignment.Left, -1, 14, Colors.White); break;
                    case "picture": DrawRect(new Rect2(at, new Vector2(it.W, it.H)), new Color(0.4f, 0.35f, 0.25f)); break;   // resource pictures 137h..139h are not imported (adapter)
                    case "number": DrawString(font, at + new Vector2(0, 12), it.Value.ToString(), HorizontalAlignment.Left, -1, 14, Colors.White); break;
                }
            }
        }
    }
}
