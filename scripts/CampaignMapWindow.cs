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

    private CampaignWindowFont? _font;

    /// <summary>186C6: the HISTORY sprite of a mark at its corner. HISTORY 35.. (the leader marks of the armies 3..7) are large pictures that are not imported: a yellow dot (adapter).</summary>
    private void Sprite(OriginalCampaignWindows.Call c)
    {
        int s = (int)c.Value & 0x7f; var at = new Rect2(c.X, c.Y, 16, 16);
        if (s == 52) { if (_link != null) DrawTexture(_link, at.Position); }
        else if (s > 34) DrawCircle(at.GetCenter(), 4, Colors.Yellow);
        else if (_flags != null) DrawTextureRectRegion(_flags, at, new Rect2(s % 8 * 16, s / 8 * 16, 16, 16));
    }

    /// <summary>DS:C953..CA0D (LE:3 of NORWIND.EXE): the labels of the summary window («Население : », «Постройки : », «Ваши потери», «Потери врага», «Добыто», «Уничтожено», «Наций»,
    /// «Варварских поселений», «Порабощено наций»), the tables C9CD.. and the names «Олег», «Игорь», «Эйрик» (FFh ends a string).</summary>
    private static readonly byte[] Strings = System.Convert.FromHexString("8da0e1a5aba5ada8a5203a20ff8faee1e2e0aea9aaa8203a20ff82a0e8a820afaee2a5e0a8ff8faee2a5e0a820a2e0a0a3a0ff84aea1ebe2aeff93ada8e7e2aea6a5adaeff8da0e6a8a9ff82a0e0a2a0e0e1aaa8e520afaee1a5aba5ada8a9ff8faee0a0a1aee9a5adae20ada0e6a8a9ff8fe0a5a4aca5e2ebff720000006e000000f101000026000000a501000056010000fdc9000002ca000008ca00000100000000000000020000008eaba5a3ff88a3aee0ecff9da9e0a8aaff");
    private const uint StringsAt = 0xc953, RegionText = 0x80000000;

    /// <summary>The record 58h of the mark as the original holds it: x, y (+0, +4), the name pointer (+1Ch) and the portrait (+20h). The summary of the player (1A2FF: C9E5/C9F1) gets the sums of
    /// the nine squares (OriginalCampaignTotals, 1A40B, Codex C39); the mark of another leader (1A60A: a new cleared record) has the note of its region record (+23h) and zero sums.</summary>
    public static byte[] SummaryMark(byte[] regions, CampaignMapFlags.Flag mark, byte player)
    {
        var m = new byte[0x58];
        System.BitConverter.GetBytes(mark.X).CopyTo(m, 0); System.BitConverter.GetBytes(mark.Y).CopyTo(m, 4);
        m[8] = m[0xc] = 0x10; System.BitConverter.GetBytes((uint)mark.Sprite).CopyTo(m, 0x10); System.BitConverter.GetBytes((uint)OriginalCampaignMarks.Leader).CopyTo(m, 0x14);
        if (mark.Own)
        {
            System.BitConverter.GetBytes(CampaignMapFlags.SummaryWord(0x18 + player * 4)).CopyTo(m, 0x1c); m[0x20] = (byte)CampaignMapFlags.SummaryWord(0x24 + player * 4);
            OriginalCampaignTotals.Populate(m, regions, CampaignState.Armies, player);
            if (mark.Region >= 0) System.BitConverter.GetBytes(RegionText + (uint)(mark.Region * OriginalCampaignRegions.Region + 1 + player * OriginalCampaignRegions.Record + 0x23)).CopyTo(m, 0x1c);   // 1A60A writes the note of the region over the name
        }
        else System.BitConverter.GetBytes(RegionText + (uint)(mark.Region * OriginalCampaignRegions.Region + 1 + mark.Army * OriginalCampaignRegions.Record + 0x23)).CopyTo(m, 0x1c);
        return m;
    }

    /// <summary>The services the ported 1AE0C asks for, drawn on the map: 1E098 (HISTORY 51, WORK portraits 195 + n), 19465 (the resource icons 137h..139h of C40), 1B301/1B2C9/1B31F (MENU2.FNT).</summary>
    private sealed class SummaryDisplay(CampaignMapWindow map, CampaignWindowFont font, byte[] regions) : OriginalCampaignWindows.IDisplay
    {
        private System.ReadOnlySpan<byte> Bytes(uint text) => text >= RegionText ? regions.AsSpan((int)(text - RegionText), System.Math.Min(20, regions.Length - (int)(text - RegionText)))
            : text >= StringsAt && text - StringsAt < Strings.Length ? Strings.AsSpan((int)(text - StringsAt)) : default;
        public int Measure(uint text) => font.Measure(Bytes(text));
        public int Text(uint text, int x, int y) => font.Draw(map, Bytes(text), x, y);
        public void Emit(OriginalCampaignWindows.Call c)
        {
            switch (c.Service)
            {
                case 0x186c6: map.Sprite(c); break;
                case 0x1b2e5: font.Draw(map, Bytes(c.Value), c.X, c.Y, 0xf9); break;   // 1B2E5: the label of the mark with the shift [1F10] = F9h that Handle sets before it (6C6D keeps it)
                case 0x1e098 when c.Value == 50: if (map._small != null) map.DrawTexture(map._small, new Vector2(c.X, c.Y)); break;
                case 0x1e098 when c.Value is >= 0x137 and <= 0x139: map.DrawTextureRectRegion(font.Resources, new Rect2(c.X, c.Y, 32, 16), new Rect2((c.Value - 0x137) * 32, 0, 32, 16)); break;
                case 0x1e098 when c.Value == 51: if (map._large != null) map.DrawTexture(map._large, new Vector2(c.X, c.Y)); break;
                case 0x1e098 when c.Value >= 195: if (map._portraits != null) { int n = (int)(c.Value - 195) & 31; map.DrawTextureRectRegion(map._portraits, new Rect2(c.X, c.Y, 64, 70), new Rect2(n % 8 * 64, n / 8 * 70, 64, 70)); } break;
                case 0x19465: map.DrawTextureRectRegion(font.Resources, new Rect2(c.X, c.Y, 32, 16), new Rect2((c.Value - 0x137) * 32, 0, 32, 16)); break;
                case 0x1b301: font.Number(map, c.Value, c.X, c.Y); break;
            }
        }
    }

    /// <summary>The record 58h of a mark of the list as the original makes it (OriginalCampaignMarks, Codex): a flag by 1A553 (AddFlag: the name +18h and the note +1Ch of the region record, the values
    /// +22h.. of the settlement), a line by 1A69B, a leader mark or the summary by <see cref="SummaryMark"/>; the place is the one after the push-apart; bit 0 of +21h is the open window.</summary>
    public static byte[] MarkRecord(byte[] regions, CampaignMapFlags.Flag f, byte player, bool open)
    {
        byte[] m;
        if (f.Kind == CampaignMapFlags.Kind.Leader) m = SummaryMark(regions, f, player);
        else
        {
            var list = new byte[1 + OriginalCampaignMarks.Size];
            int rec = f.Region * OriginalCampaignRegions.Region + 1 + f.Army * OriginalCampaignRegions.Record;
            var army = regions.AsSpan(rec, OriginalCampaignRegions.Record);
            if (f.Kind == CampaignMapFlags.Kind.Flag) OriginalCampaignMarks.AddFlag(list, army, RegionText + (uint)rec, player, 0, 0);
            else OriginalCampaignMarks.AddLink(list, army, army, 0, 0);
            m = list.AsSpan(1, OriginalCampaignMarks.Size).ToArray();
            System.BitConverter.GetBytes(f.X).CopyTo(m, 0); System.BitConverter.GetBytes(f.Y).CopyTo(m, 4);
        }
        if (open) m[0x21] |= 1;
        return m;
    }

    /// <summary>1A8A4: every record of the list draws itself in mode 2 in the order of the list (OriginalCampaignWindows.Handle: 1A8D1, 1A901, 1AA12, Codex C32): its sprite (186C6), its label (1B2E5) and,
    /// when open, its window (1AA12: 50/51; 1A901: 1AE0C), so a later mark is drawn over an earlier window as in the original.</summary>
    public override void _Draw()
    {
        if (_map != null) DrawTexture(_map, Vector2.Zero);
        if (State == null) return;
        _font ??= CampaignWindowFont.Load();
        var display = new SummaryDisplay(this, _font, State.Regions);
        foreach (var f in Marks())
        {
            var record = MarkRecord(State.Regions, f, Player, Selected == f);
            uint selected = 0; byte color = 0;
            OriginalCampaignWindows.Handle(record, 0, 2, default, ref selected, ref color, new MarkDisplay(display, record));
        }
    }

    /// <summary>Mode 2 of one record: 1AE0C draws the summary of this record; everything else goes to <see cref="SummaryDisplay"/>.</summary>
    private sealed class MarkDisplay(SummaryDisplay inner, byte[] record) : OriginalCampaignWindows.IDisplay
    {
        public int Measure(uint text) => inner.Measure(text);
        public int Text(uint text, int x, int y) => inner.Text(text, x, y);
        public void Emit(OriginalCampaignWindows.Call c) { if (c.Service == 0x1ae0c) OriginalCampaignSummary.Draw(record, inner); else inner.Emit(c); }
    }
}
