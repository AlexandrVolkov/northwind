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

    private CampaignWindowFont? _font;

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
        if (mark.Own)
        {
            System.BitConverter.GetBytes(CampaignMapFlags.SummaryWord(0x18 + player * 4)).CopyTo(m, 0x1c); m[0x20] = (byte)CampaignMapFlags.SummaryWord(0x24 + player * 4);
            OriginalCampaignTotals.Populate(m, regions, CampaignState.Armies, player);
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
                case 0x1e098 when c.Value == 51: if (map._large != null) map.DrawTexture(map._large, new Vector2(c.X, c.Y)); break;
                case 0x1e098 when c.Value >= 195: if (map._portraits != null) { int n = (int)(c.Value - 195) & 31; map.DrawTextureRectRegion(map._portraits, new Rect2(c.X, c.Y, 64, 70), new Rect2(n % 8 * 64, n / 8 * 70, 64, 70)); } break;
                case 0x19465: map.DrawTextureRectRegion(font.Resources, new Rect2(c.X, c.Y, 32, 16), new Rect2((c.Value - 0x137) * 32, 0, 32, 16)); break;
                case 0x1b301: font.Number(map, c.Value, c.X, c.Y); break;
            }
        }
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
        if (Selected is { Kind: CampaignMapFlags.Kind.Leader } lead && State != null)
        {   // 1A901 mode 2 with bit 0: 1AE0C (OriginalCampaignSummary, Codex) draws the window 250x200 of the mark
            _font ??= CampaignWindowFont.Load();
            OriginalCampaignSummary.Draw(SummaryMark(State.Regions, lead, Player), new SummaryDisplay(this, _font, State.Regions));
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
