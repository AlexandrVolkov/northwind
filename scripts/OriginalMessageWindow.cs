using System;
using System.Collections.Generic;
using System.Linq;
using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

public sealed class MessageWidgetData
{
    public sealed class Range { public int At { get; set; } public string Hex { get; set; } = ""; }
    public int Types { get; set; }
    public Range[] Ranges { get; set; } = [];
}

/// <summary>The messages to the player and the windows of the diplomacy over the widget queue of LE:3 (7F2h..[DCE]), run by the ported functions of <see cref="OriginalUnitActions"/>:
/// F5CE → F629 queues a popup (the text 3CDE with the handlers F7A1 / F7D0 / F862 and, for another sender, his portrait EAD8 that slides in by F8C9) for every message to [1972] newer than the
/// last scan [3CDA], at most four at once (14h..17h); the button «Дипломатия» 1B3 (EBD8) opens the block 3B27 (E65B: the peoples to talk to), a portrait (EC38) the block 3B5D (E717: their
/// messages), the portrait again (EC82) the block 3B94 (E81A: what can be said to them) and a message with two answers the block 3BCC (E9F0). A line taken goes out by EDD5 (ED64, ED93).
/// One pass of the mission loop is the poll, E559 (<see cref="Pass"/>), F5CE (<see cref="Scan"/>) and E08B (<see cref="Track"/>). EDD5 itself, the clearing of the queues and the view belong to the
/// caller: <see cref="Sends"/>, <see cref="Clears"/>, <see cref="View"/>. Checked against the machine code by tools/make_message_window_oracle.py (tests/fixtures/message-window.json).</summary>
public sealed class OriginalMessageWindow
{
    public const int Queue = 0x7f2, QueueEnd = 0xdce, Size = 0x1e, Button = 0x1b3, Slots = 16, Participant = 0xf5, Stats = 0x1a35;
    private const uint Text = 0x300000, Stat = 0x40a000, Buffer = 0x500000, Font = 0x600000;
    /// <summary>What EDD5 is asked for: AL, AH (the participant the message is about) and BL (whose queue takes it).</summary>
    public readonly record struct Send(byte Type, byte Other, byte Owner);
    /// <summary>A message a handler took out of the queue of <paramref name="Owner"/> (EE49 and FFh into its slot).</summary>
    public readonly record struct Clear(byte Owner, int Slot, byte Type);
    /// <summary>The globals the pass reads: [1CA9] and [19E9] the world steps (10E2E adds the time spent on other maps to the first only), [19EA] the object updates, [19E7] the flags of the timer, [1C35] the key.</summary>
    public readonly record struct Clock(uint Time, byte Steps, byte Updates, byte Flags, ushort Key, bool Step);

    private readonly World _w;
    private readonly ActionRegs _g = new();
    public byte[] Ds { get; } = new byte[0x10000];
    public byte[] L3 { get; } = new byte[0x10000];
    /// <summary>The records of the participants (0F5h each), filled in by the caller before a pass: +12, the queue +34, the name +A4, the portrait +B8, the relations +B9.</summary>
    public byte[][] Participants { get; } = Enumerable.Range(0, Slots).Select(_ => new byte[Participant]).ToArray();
    /// <summary>The blocks [6BA] + 1A35h · participant: only +5 and +19F1 are read.</summary>
    public byte[] StatsBlocks { get; } = new byte[Slots * Stats];
    public List<Send> Sends { get; } = [];
    public List<Clear> Clears { get; } = [];
    /// <summary>The effects A4A9 asked for (WORK.FX); the caller picks the variant.</summary>
    public List<uint> Sounds { get; } = [];
    /// <summary>The cell of the corner of the view after A320 moved it (F862), or null.</summary>
    public (uint X, uint Y)? View { get; private set; }

    /// <param name="data">LE:3 (<c>data/message_widgets.json</c>).</param><param name="random">The table DS:297E of 9E69.</param><param name="glyph">The widths of FONT_01 by code.</param>
    public OriginalMessageWindow(MessageWidgetData data, byte[] random, byte[] glyph)
    {
        foreach (var range in data.Ranges) Convert.FromHexString(range.Hex).CopyTo(L3, range.At);
        // the pointers to the strings (a fixup of the loader): the table +0 and the captions of the four windows +12h
        for (int t = 0; t < data.Types; t++) Relocate(0xefb + 0x13 * t);
        foreach (int block in new[] { 0x3b27, 0x3b5d, 0x3b94, 0x3bcc }) Relocate(block + 9 + 0x12);
        random.AsSpan(0, 256).CopyTo(Ds.AsSpan(0x297e));
        W32(Ds, 0x696, Buffer); W32(Ds, 0x6ba, Stat); W32(Ds, 0x19ee, Font); W32(L3, QueueEnd, Queue);
        _w = new World(this, glyph);
        void Relocate(int at) => W32(L3, at, U32(L3, at) + Text);
    }

    /// <summary>The window with the data of the game: LE:3, the random table and FONT_01.</summary>
    public static OriginalMessageWindow Load() => new(GameData.Read<MessageWidgetData>("res://data/message_widgets.json"), GameData.Read<OriginalTerrainData>("res://data/original_terrain.json").RandomValues.ToArray(),
        InterfaceData.Load().Fonts.Single(f => f.File == "FONT_01.FNT") is var font ? Enumerable.Range(0, 256).Select(c => font.Glyphs.TryGetValue(c.ToString(), out var g) ? (byte)g[0] : (byte)0).ToArray() : []);
    private static uint U32(byte[] b, int at) => ReadUInt32LittleEndian(b.AsSpan(at));
    private static void W32(byte[] b, int at, uint v) => WriteUInt32LittleEndian(b.AsSpan(at), v);
    private int End => (int)U32(L3, QueueEnd);

    /// <summary>L3[0]: 0 nothing, 1 the peoples, 2 their messages, 3 ours, 5 the answers, 14h..17h a popup under the pointer.</summary>
    public byte Mode => L3[0];
    /// <summary>One of the four windows is open.</summary>
    public bool Open { get { for (int at = Queue; at < End; at += Size) if (L3[at + 1] is >= 1 and <= 5) return true; return false; } }
    /// <summary>The cursor frames [1946] a handler of the last pass set, or 0.</summary>
    public uint Cursor => U32(Ds, 0x1946);

    /// <summary>[3CDA]: a message is shown when its time is above it.</summary>
    public uint Scanned { get => U32(L3, 0x3cda); set => W32(L3, 0x3cda, value); }

    /// <summary>A mission starts: the queue holds the button only.</summary>
    public void Reset(byte player, byte count, uint time)
    {
        Ds[0x1972] = player; Ds[0x6c6] = count; Scanned = time; L3[0] = L3[1] = 0; Ds[0x19ed] = 0;
        L3.AsSpan(Button, Size).CopyTo(L3.AsSpan(Queue)); W32(L3, QueueEnd, Queue + Size);
    }

    private void Take(Clock clock)
    {
        Ds[0x19e9] = clock.Steps; W32(Ds, 0x1ca9, clock.Time); Ds[0x19ea] = clock.Updates; Ds[0x19e7] = clock.Flags; Ds[0x1c4e] = clock.Step ? (byte)1 : (byte)0;
        WriteUInt16LittleEndian(Ds.AsSpan(0x1c35), clock.Key);
    }

    /// <summary>The poll and E559. <paramref name="view"/>: the corner cell of the view and <paramref name="size"/> the map in cells ([1906]/[190A], [18DE]/[18E2]).</summary>
    public void Pass(Clock clock, uint buttons, ushort x, ushort y, (uint X, uint Y) view, (uint Width, uint Height) size)
    {
        Sends.Clear(); Clears.Clear(); Sounds.Clear(); View = null; Take(clock);
        W32(Ds, 0x1906, view.X); W32(Ds, 0x190a, view.Y); W32(Ds, 0x190e, view.X << 5); W32(Ds, 0x1912, view.Y << 5);
        W32(Ds, 0x18de, size.Width); W32(Ds, 0x18e2, size.Height); W32(Ds, 0x18e6, size.Width << 5); W32(Ds, 0x18ea, size.Height << 5);
        OriginalDefeatInput.Poll(Ds, buttons, x, y);
        W32(Ds, 0x1946, 0); W32(Ds, 0x1965, 0);
        var before = Participants.Select(p => p.AsSpan(0x34, 0x70).ToArray()).ToArray();
        // E559: the push/pop of ESI keeps the place in the queue; a handler that takes records out leaves the one that moves into the place to the next pass
        for (int at = Queue; at < End; at += Size) Handler(at);
        for (byte p = 0; p < Slots; p++)
            for (int s = 0; s < 8; s++)
                if (Participants[p][0x34 + 0xe * s] == 0xff && before[p][0xe * s] != 0xff) Clears.Add(new(p, s, before[p][0xe * s]));
        if (U32(Ds, 0x1906) != view.X || U32(Ds, 0x190a) != view.Y) View = (U32(Ds, 0x1906), U32(Ds, 0x190a));
    }

    private void Handler(int at)
    {
        int end = End; uint handler = U32(L3, at + 0xc);
        byte[] r = L3.AsSpan(at, end - at).ToArray(), was = (byte[])r.Clone(), queue = L3.AsSpan(Queue, QueueEnd - Queue).ToArray();
        _w.Record = r; _w.RecordAt = (uint)at; _g.Esi = (uint)at;
        switch (handler)
        {
            case 0xebd8: OriginalUnitActions.FEBD8(_w, _g); break;
            case 0xe636: OriginalUnitActions.FE636(_w, _g, r); break;
            case 0xec38: OriginalUnitActions.FEC38(_w, _g, r); break;
            case 0xec61: OriginalUnitActions.FEC61(_w, _g); break;
            case 0xec82: OriginalUnitActions.FEC82(_w, _g); break;
            case 0xeca3: OriginalUnitActions.FECA3(_w, _g, r); break;
            case 0xecc8: OriginalUnitActions.FECC8(_w, _g, r); break;
            case 0xecd8: OriginalUnitActions.FECD8(_w, _g, r); break;
            case 0xed01: OriginalUnitActions.FED01(_w, _g, r); break;
            case 0xed32: OriginalUnitActions.FED32(_w, _g, r); break;
            case 0xed64: OriginalUnitActions.FED64(_w, _g, r); break;
            case 0xed93: OriginalUnitActions.FED93(_w, _g, r); break;
            case 0xf7a1: OriginalUnitActions.FF7A1(_w, _g, r); break;
            case 0xf7d0: OriginalUnitActions.FF7D0(_w, _g, r); break;
            case 0xf862: OriginalUnitActions.FF862(_w, _g, r); break;
            case 0xf8c9: OriginalUnitActions.FF8C9(_w, _g, r); break;
            case 0xe65a: return;
            default: throw new InvalidOperationException($"The handler {handler:X} of a widget of the messages");
        }
        // The ported handlers change a copy of the record. It goes back into the queue unless the handler took records out or added a window (the button has its picture already when EBD8 opens one).
        if (!queue.AsSpan().SequenceEqual(L3.AsSpan(Queue, QueueEnd - Queue))) return;
        for (int k = 0; k < r.Length; k++) if (r[k] != was[k]) L3[at + k] = r[k];
    }

    /// <summary>F5CE after the callbacks: looks for new messages on a permitted world step.</summary>
    public void Scan(Clock clock)
    {
        Take(clock); _w.Record = []; _w.RecordAt = 0;
        OriginalUnitActions.FF5CE(_w, _g);
    }
    /// <summary>E08B at the end of the pass: the mouse state +3 of every widget for the next one, the letters of the popups (+16h grows by two).</summary>
    public void Track() => OriginalUnitActions.FE08B(_w, _g);

    /// <summary>The queued widgets, in the order they are drawn.</summary>
    public IEnumerable<byte[]> Widgets() { for (int at = Queue; at < End; at += Size) yield return L3.AsSpan(at, Size).ToArray(); }

    /// <summary>The text of a widget of the types 2 and 9 as E08B draws it: 7069 puts the names in, a popup shows its first +16h characters.</summary>
    public byte[] TextOf(byte[] widget)
    {
        var g = new ActionRegs { Esi = U32(widget, 0x12), Eax = widget[0x17], Ebx = widget[0x18], Ecx = widget[0x19], Edi = Buffer };
        OriginalUnitActions.F7069(_w, g);
        int n = Array.IndexOf(_w.Line, (byte)0xff); if (n < 0) n = _w.Line.Length;
        if ((widget[0] & 0x3f) == 9) n = Math.Min(n, widget[0x16]);
        return _w.Line.AsSpan(0, n).ToArray();
    }

    /// <summary>A visible widget of a popup or of a window lies under the point (the map does not get this click: 486D leaves the state of the mouse at 0 while L3[0] is set).</summary>
    public bool Hit(int x, int y)
    {
        for (int at = Queue; at < End; at += Size)   // the button (type 0, on the panel) is not always the first: the popups of F629 may stand before it
        {
            if ((L3[at] & 0x40) != 0 || (L3[at] & 0x3f) is not (2 or 5 or 9)) continue;
            var w = L3.AsSpan(at, Size).ToArray(); int left = (int)U32(w, 4), top = (int)U32(w, 8), width, height;
            if ((w[0] & 0x3f) == 5) { if (OriginalGroupPanel.Visible(w) is not { } r) continue; (left, top, width, height) = (r.X, r.Y, r.Width, r.Height); }
            else (width, height) = Measure(TextOf(w));
            if (x >= left && x < left + width && y >= top && y < top + height) return true;
        }
        return false;
    }
    /// <summary>6CD6 measures: the longest line (each glyph and one more column) and one, 12h for every line but 10h for the last.</summary>
    private (int Width, int Height) Measure(byte[] text)
    {
        int width = 0, line = 0, height = 0x10;
        for (int k = 0; k < text.Length; k++)
            if (text[k] == 0x0d) { line = 0; height += 0x12; } else if (text[k] == 0x7e) k++; else width = Math.Max(width, line += _w.Glyph(text[k]) + 1);
        return (width + 1, height);
    }

    private sealed class World(OriginalMessageWindow window, byte[] glyph) : IUnitActionWorld
    {
        public byte[] Ds => window.Ds;
        public byte[] L3 => window.L3;
        public byte[] Line { get; } = new byte[0x400];
        public byte[] Record = [];
        public uint RecordAt;
        public byte Glyph(byte code) => glyph[code >= 0xb0 ? code - 0x30 : code];
        private byte[] At(ActionRegs g) => Record.Length > 0 && g.Esi == RecordAt ? Record : L3.AsSpan((int)g.Esi, Size).ToArray();   // E9F0 calls E5E6 with ESI = the block it was opened by
        public void Call(uint address, ActionRegs g)
        {
            switch (address)
            {
                case 0xdee4: OriginalUnitActions.FDEE4(this, g); break;
                case 0xdf2a: OriginalUnitActions.FDF2A(this, g); break;
                case 0xe65a: break;
                case 0xe65b: OriginalUnitActions.FE65B(this, g); break;
                case 0xe717: OriginalUnitActions.FE717(this, g); break;
                case 0xe81a: OriginalUnitActions.FE81A(this, g); break;
                case 0xe9f0: OriginalUnitActions.FE9F0(this, g); break;
                case 0xead8: OriginalUnitActions.FEAD8(this, g); break;
                case 0xf629: OriginalUnitActions.FF629(this, g); break;
                case 0xf781: OriginalUnitActions.FF781(this, g, true); break;
                case 0xf791: OriginalUnitActions.FF791(this, g, true); break;
                case 0xe571: OriginalUnitActions.FE571(this, g, Record); break;
                case 0xe5ab: OriginalUnitActions.FE5AB(this, g, Record); break;
                case 0xe5e6: OriginalUnitActions.FE5E6(this, g, At(g)); break;
                case 0xe5f6: OriginalUnitActions.FE5F6(this, g, Record); break;
                case 0xee69: OriginalUnitActions.FEE69(this, g); break;
                case 0x6cd6: OriginalUnitActions.F6CD6(this, g); break;
                case 0x7012: OriginalUnitActions.F7012(this, g); break;
                case 0x704f: OriginalUnitActions.F704F(this, g); break;
                case 0x7069: OriginalUnitActions.F7069(this, g); break;
                case 0x111c5: OriginalUnitActions.F111C5(this, g, Record); break;
                case 0x21a3d: OriginalUnitActions.F21A3D(this, g); break;
                case 0x1ead8: g.Edx = Stat + (uint)(Stats * g.Al); break;   // 1EAD8: EDX = [6BA] + 1A35h · AL
                case 0x9e69: g.Eax = Ds[0x297e + Ds[0x19ed]]; Ds[0x19ed]++; break;
                case 0x1416b: window.Sounds.Add(g.Eax); break;
                case 0xedd5: window.Sends.Add(new(g.Al, g.Ah, g.Bl)); g.Al = 0; g.Zf = true; break;
                default: break;   // the drawing services of E08B: the scene draws the queue
            }
        }
        public void Out(ushort port, byte value) { }
        public byte[] ObjectAt(uint pointer) { int at = (int)pointer - 0x97a; return window.Participants[at / Participant].AsSpan(at % Participant, 0xe).ToArray(); }   // F862: EDI = the message EE69 found
        public byte[] Template => throw new NotSupportedException();
        byte[] IUnitActionWorld.Stats => window.StatsBlocks;
        public uint PoolBase => 0;
        public uint G512 { get; set; } public uint G51A => 0; public uint G51E => 0; public byte G1C9F { get; set; } public byte G522 => 0; public uint G50E { get; set; }
        public byte[] PartOf(byte owner) => window.Participants[owner & 15];
        public uint PlanePointer(uint k) => 0; public uint PlaneRead(uint address) => 0; public void PlaneWrite(uint address, uint value) { }
        public uint ArmyTable(byte army) => 0; public byte TableByte(uint address) => 0xff;
        public byte Fs13D { get; set; } public byte Fs10 { get; set; } public uint Fs17F { get; set; } public byte G525 => 0; public byte G526 => 0; public byte G1C61 { get; set; } public uint G2730 => 0;
        public byte[] Route => throw new NotSupportedException();
        public uint TileDescriptor(uint cell) => 0; public uint TileProperty(uint cell, int offset) => 0;
        public void CallHandler(uint mode, ActionRegs g) { }
        /// <summary>Flat memory: the strings of LE:3, the line of 7069, the font of 7012, the records of the participants, the copy of the popup text DS:1F45 and the widgets of LE:3 (DF7E, DEE4).</summary>
        public byte Peek(uint address) => address switch
        {
            >= Font and < Font + 0x200 => (byte)(0x200 + 2 * ((address - Font) & ~1u) >> (int)(address & 1) * 8),   // the offsets of the glyphs, four bytes each here: top, width, height 0 (nothing to draw), a pad
            >= Font and < Font + 0x600 => (address & 3) == 1 ? glyph[(address - Font - 0x200) >> 2] : (byte)0,
            >= Buffer and < Font => address - Buffer < Line.Length ? Line[address - Buffer] : (byte)0xff,
            >= Text and < Text + 0x10000 => L3[address - Text],
            >= 0x97a and < 0x97a + Participant * Slots => window.Participants[(address - 0x97a) / Participant][(address - 0x97a) % Participant],
            >= 0x1f45 and < 0x2145 => Ds[address],
            >= 0x3b00 and < 0x3d00 => L3[address],
            < 0x100 => 0xff,   // six types of the computer's participants have no text (+0 = 0): the original reads the memory at 0, here the string is empty
            _ => throw new InvalidOperationException($"Peek {address:X}"),
        };
        public void Poke(uint address, byte value)
        {
            if (address - Buffer < Line.Length) Line[address - Buffer] = value;
            else throw new InvalidOperationException($"Poke {address:X}");
        }
        public void SetG1CCB(int index, byte value) { }
    }
}
