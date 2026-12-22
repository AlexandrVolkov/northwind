using Northwind;
using System.Linq;
using Godot;

/// <summary>The map of the campaign (docs/campaign-map.md, 199B9): the background HISTORY.SPR 640x480 and the list [B1BC] of marks (<see cref="CampaignMapFlags"/>), which is built once when the map opens (1A0DD)
/// and then draws itself and hears the mouse through the ported handlers (1A8A4: only the mark [C94F] while its window is open).</summary>
public partial class CampaignMapWindow : Control
{
    public static readonly Vector2 Screen = new(640, 480);
    private Texture2D? _link, _map, _flags, _small, _large, _portraits, _free;
    public CampaignState? State { get; set; }
    public byte Player { get; set; }
    private CampaignMapFlags.Flag[]? _marks; private byte[][] _records = [];
    private uint _selected;   // [C94F]: the number of the record from 1
    private byte _buttons;    // [193A]
    private bool _showFree;
    /// <summary>[1C35] = 39h: Space is held.</summary>
    public bool ShowFree { get => _showFree; set { _showFree = value; QueueRedraw(); } }
    public CampaignMapFlags.Flag? Selected => _selected == 0 ? null : Marks()[_selected - 1];

    /// <summary>199BA..19A38: a new list, no open window, no key.</summary>
    public void Open() { _marks = null; _selected = 0; _buttons = 0; ShowFree = false; }
    public CampaignMapFlags.Flag[] Marks()
    {
        if (_marks != null || State == null) return _marks ?? [];
        _marks = CampaignMapFlags.Build(State.Regions, State.EpisodeArmies, Player).ToArray();
        _records = _marks.Select(m => MarkRecord(State.Regions, m, Player, false, State.EpisodeArmies)).ToArray();
        return _marks;
    }
    public CampaignMapFlags.Flag[] Flags() => Marks().Where(f => f.Kind == CampaignMapFlags.Kind.Flag).ToArray();

    public override void _Ready()
    {
        CustomMinimumSize = Screen; Size = CustomMinimumSize; MouseFilter = MouseFilterEnum.Stop;
        _map = GD.Load<Texture2D>("res://assets/imported/interface/campaign_map.png"); _flags = GD.Load<Texture2D>("res://assets/imported/interface/campaign_flags.png");
        _link = GD.Load<Texture2D>("res://assets/imported/interface/campaign_link.png");
        _small = GD.Load<Texture2D>("res://assets/imported/interface/window_settlement.png"); _large = GD.Load<Texture2D>("res://assets/imported/interface/window_scroll.png");
        _portraits = GD.Load<Texture2D>("res://assets/imported/interface/hero_portraits.png"); _free = GD.Load<Texture2D>(OriginalCampaignLeaderFrames.OverlayAtlas);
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

    /// <summary>1A8A4: the records it calls (numbers from 1): all in the order of the list, or only the open one.</summary>
    public System.Collections.Generic.IEnumerable<uint> Turn() { int all = Marks().Length; return _selected != 0 ? [_selected] : Enumerable.Range(1, all).Select(k => (uint)k); }

    /// <summary>One turn of the loop with the mouse at the point and the buttons held (bit 0 left, bit 1 right). 11531: [193A] = the buttons, [194B] = the ones held before when they have changed, else 0; so a mark opens
    /// while the left button is down over it and its window closes when the right one is let go, or as soon as the pointer is outside it. 1A8A4 with AL = 1: every record hears the mouse, or only the open one.</summary>
    public void Pass(Vector2 point, byte buttons)
    {
        byte changed = buttons == _buttons ? (byte)0 : _buttons; _buttons = buttons;
        var mouse = new OriginalCampaignWindows.Input((uint)System.Math.Clamp((int)point.X, 0, 639), (uint)System.Math.Clamp((int)point.Y, 0, 479), (buttons & 1) != 0, (changed & 2) != 0);
        byte color = 0;
        foreach (uint k in Turn().ToArray()) OriginalCampaignWindows.Handle(_records[k - 1], k, 1, mouse, ref _selected, ref color, NoDisplay.Instance);
        QueueRedraw();
    }
    /// <summary>A click: the button goes down, stays for a turn of the loop and goes up (tests).</summary>
    public void Click(Vector2 point, bool right) { byte b = (byte)(right ? 2 : 1); Pass(point, b); Pass(point, b); Pass(point, 0); }

    private Vector2 _pointer;
    public override void _GuiInput(InputEvent e)
    {
        if (e is not InputEventMouse mouse) return;
        _pointer = mouse.Position; byte buttons = _buttons;
        if (e is InputEventMouseButton { ButtonIndex: MouseButton.Left or MouseButton.Right } b) { byte bit = (byte)(b.ButtonIndex == MouseButton.Left ? 1 : 2); buttons = (byte)(b.Pressed ? buttons | bit : buttons & ~bit); }
        Pass(_pointer, buttons); AcceptEvent();
    }
    public override void _Notification(int what)
    {
        if (what == NotificationMouseExit && Visible) { _pointer = GetLocalMousePosition(); Pass(_pointer, _buttons); }   // the original keeps the pointer at the edge of its screen
    }
    public override void _Process(double delta) { if (Visible && (_selected != 0 || _buttons != 0)) Pass(_pointer, _buttons); }
    private sealed class NoDisplay : OriginalCampaignWindows.IDisplay
    {
        public static readonly NoDisplay Instance = new();
        public void Emit(OriginalCampaignWindows.Call call) { }
        public int Measure(uint text) => 0;
        public int Text(uint text, int x, int y) => 0;
    }

    /// <summary>1A14E..1A21F: the squares of the 3x3 map (row * 4 + column) that exist and hold no populated army of another participant with the relation 0, 1, 2 or 4 of the player: only the player, those at peace (3)
    /// and the dead ones. Space covers them with HISTORY 35 + square.</summary>
    public static System.Collections.Generic.IEnumerable<int> FreeSquares(byte[] regions, int armies, byte player)
    {
        for (int square = 0; square < 9; square++)
        {
            int region = (square / 3 * 4 + square % 3) * OriginalCampaignRegions.Region; if ((regions[region] & 1) == 0) continue;
            int mine = region + 1 + player * OriginalCampaignRegions.Record + 1; bool free = true;
            for (int a = 0, rec = region + 1; a < armies && free; a++, rec += OriginalCampaignRegions.Record)
                if (System.BitConverter.ToUInt32(regions, rec + 0x17) > 0x7cf && regions[rec] != player && regions[mine + regions[rec]] is 0 or 1 or 2 or 4) free = false;
            if (free) yield return square;
        }
    }

    private CampaignWindowFont? _font;

    /// <summary>186C6: the HISTORY sprite of a mark at its corner. ADAPTER: for the armies 3..7 the sprite 20h + army is a picture
    /// 182x182 of the free squares, which 19465 reads as 16x16 and draws as rubbish; the port draws a yellow dot.</summary>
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
    public static byte[] SummaryMark(byte[] regions, CampaignMapFlags.Flag mark, byte player, int participants = CampaignState.Armies)
    {
        var m = new byte[0x58];
        System.BitConverter.GetBytes(mark.X).CopyTo(m, 0); System.BitConverter.GetBytes(mark.Y).CopyTo(m, 4);
        m[8] = m[0xc] = 0x10; System.BitConverter.GetBytes((uint)mark.Sprite).CopyTo(m, 0x10); System.BitConverter.GetBytes((uint)OriginalCampaignMarks.Leader).CopyTo(m, 0x14);
        if (mark.Own)
        {
            System.BitConverter.GetBytes(CampaignMapFlags.SummaryWord(0x18 + player * 4)).CopyTo(m, 0x1c); m[0x20] = (byte)CampaignMapFlags.SummaryWord(0x24 + player * 4);
            OriginalCampaignTotals.Populate(m, regions, participants, player);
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
    public static byte[] MarkRecord(byte[] regions, CampaignMapFlags.Flag f, byte player, bool open, int participants = CampaignState.Armies)
    {
        byte[] m;
        if (f.Kind == CampaignMapFlags.Kind.Leader) m = SummaryMark(regions, f, player, participants);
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

    /// <summary>19A41..19A61: the background, the free squares while Space is held (1A10E), then 1A8A4 with AL = 2: every record of the list draws its sprite (186C6) and its label (1B2E5) in the order of the list, or only the
    /// open one with its window (1AA12: 50/51; 1A901: 1AE0C).</summary>
    public override void _Draw()
    {
        DrawRect(new Rect2(-4000, -4000, 8640, 8480), Colors.Black);   // the original fills its whole screen with the map
        if (_map != null) DrawTexture(_map, Vector2.Zero);
        if (State == null) return;
        if (ShowFree && _free != null)
            foreach (int square in FreeSquares(State.Regions, State.EpisodeArmies, Player))
                DrawTextureRectRegion(_free, new Rect2(square % 3 * 150 + 70, square / 3 * 150, 182, 182), new Rect2(square % 3 * 182, square / 3 * 182, 182, 182));
        _font ??= CampaignWindowFont.Load();
        var display = new SummaryDisplay(this, _font, State.Regions);
        foreach (uint k in Turn())
        {
            uint selected = _selected; byte color = 0;
            OriginalCampaignWindows.Handle(_records[k - 1], k, 2, default, ref selected, ref color, new MarkDisplay(display, _records[k - 1]));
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
