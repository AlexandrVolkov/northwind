using System;
using System.Buffers.Binary;
using System.Collections.Generic;

namespace Northwind;

/// <summary>The list «Выбор» of a producing building (the button mode 7: 538D sets the tool state L3[2] = 7 and queues the block L3:1D1h). 58CA lays one row per line of the building's WRK table (AH = 6)
/// that A5F4 accepts: the record of the owner's development tree is open (80h) and has no unmet conditions, the other lines are not queued at all. The rows are copies of L3:1F8h (type 5, key 2Ch, callback 6294)
/// in ONE column: +8 = E0h − 1Bh · rows + 32h · row. Every pass runs the ported callbacks: 5C2E of the controller L3:1DAh (a column longer than the window rolls while the pointer stands at its top or bottom edge),
/// 6294 of every row (<see cref="OriginalUnitActions.F6294"/>: the slide in, the grey picture table 1Ah of a building that cannot be paid for, the choice) and 5CD9 of the record 2A0h (name and prices).
/// A chosen building goes to 5573: the tool state becomes 0Ah, on which 5C2E closes the list (5CC2); when the placing ends (4938: placed, Esc or the right button) 5580 calls 538D and the list comes back.</summary>
public sealed class OriginalBuildPanel
{
    /// <summary>L3:1F8h of NORWIND.EXE: the row 58CA queues per accepted line.</summary>
    public static readonly byte[] RowTemplate = Convert.FromHexString("852C0000" + "C0010000" + "00000000" + "94620000" + "0808" + "5032" + "0000000000" + "00" + "00" + "F9" + "0000");
    /// <summary>L3:1DAh of NORWIND.EXE: the controller of the block 1D1h (type 0Bh: the strip 17Ch..1CCh × 0..1E0h of the screen, callback 5C2E).</summary>
    public static readonly byte[] ControlTemplate = Convert.FromHexString("0B2CFF00" + "7C010000" + "00000000" + "2E5C0000" + "0000" + "5000E001" + "0000000000000000");
    /// <summary>What a choice does: nothing, a unit put into the first free slot of the queue +22..+26 (6330), or a building to place (6342 → 5573).</summary>
    public enum Choice { None, Unit, Building }
    /// <summary>The four stocks +18..+24 of the owner in the order of the prices +7C..+88 of a template.</summary>
    public readonly record struct Stocks(uint First, uint Second, uint Third, uint Fourth);

    public List<byte[]> Rows { get; } = [];
    public byte[] Control { get; } = (byte[])ControlTemplate.Clone();
    public byte[] Info { get; } = (byte[])OriginalGroupPanel.InfoTemplate.Clone();
    /// <summary>The template whose name and prices 5CD9 shows on the line under the map, or null.</summary>
    public byte? Shown => _world.Shown;
    private readonly PanelWorld _world;
    private readonly ActionRegs _regs = new();

    /// <summary>The templates of the table (its lines in their order) that A5F4 accepts for the tree of the owner.</summary>
    public static List<byte> Accepted(IEnumerable<byte> table, ReadOnlySpan<byte> tree)
    {
        var list = new List<byte>();
        foreach (byte template in table)
        {
            int at = 0;
            while (tree[at + 1] != 0xff && tree[at + 1] != template) at += 0x10 + 2 * tree[at + 0xf];   // A621..A633: the first record of the id decides
            if (tree[at + 1] != 0xff && tree[at + 2] == 0 && tree[at] == 0x80) list.Add(template);
        }
        return list;
    }

    /// <summary>58CA: <paramref name="templates"/> are the accepted lines; <paramref name="raw"/> gives the DAT record of a template of the army <paramref name="army"/>.</summary>
    public OriginalBuildPanel(IReadOnlyList<byte> templates, byte army, Func<byte, byte[]> raw)
    {
        Info[0x1a] = 0xff; Info[0x1b] = 0xff;   // 5960
        Control[0x1c] = (byte)templates.Count; int top = 0xe0 - 0x1b * templates.Count;
        BinaryPrimitives.WriteInt16LittleEndian(Control.AsSpan(0x1a), (short)top);
        foreach (byte template in templates)
        {
            var row = (byte[])RowTemplate.Clone(); row[2] = template; row[0x14] = army;
            raw(template).AsSpan(5, 2).CopyTo(row.AsSpan(0x15));
            BinaryPrimitives.WriteInt32LittleEndian(row.AsSpan(8), top); top += 0x32; Rows.Add(row);
        }
        _world = new PanelWorld(this, raw);
    }

    /// <summary>One pass of the mission loop: the poll, the callbacks E559 with the timer flags <paramref name="flags"/> ([19E7]), the mouse state of E08B. <paramref name="producer"/> is the record of the selected
    /// building; it is not written, the caller gives the order of the returned choice.</summary>
    public (Choice Kind, int Row) Pass(byte[] producer, Stocks stocks, byte flags, uint buttons, ushort x, ushort y)
    {
        var ds = _world.Ds; OriginalDefeatInput.Poll(ds, buttons, x, y);
        ds[0x19e7] = flags; BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x1969), PanelWorld.ProducerPointer); _world.L3[2] = 7;
        _world.SetProducer(producer, stocks);
        _regs.Esi = PanelWorld.ControlPointer; if (Rows.Count > 0) OriginalUnitActions.F5C2E(_world, _regs);
        var choice = (Choice.None, -1);
        for (int k = 0; k < Rows.Count; k++)
        {
            _world.Row = Rows[k]; _world.Placed = false; _regs.Esi = 0;
            var before = _world.Producer.AsSpan(0x22, 5).ToArray();
            OriginalUnitActions.F6294(_world, _regs, Rows[k]);
            if (_world.Placed) choice = (Choice.Building, k);
            else if (!_world.Producer.AsSpan(0x22, 5).SequenceEqual(before)) choice = (Choice.Unit, k);
        }
        _regs.Esi = PanelWorld.InfoPointer; OriginalUnitActions.F5CD9(_world, _regs);
        byte state = (byte)((byte)(((byte)(ds[0x194b] << 2)) | ds[0x193a]) << 1);
        int px = BinaryPrimitives.ReadInt32LittleEndian(ds.AsSpan(0x194d)), py = BinaryPrimitives.ReadInt32LittleEndian(ds.AsSpan(0x1951));
        Control[3] = state; if (px >= 0x17c && px < 0x17c + 0x50 && py >= 0 && py < 0x1e0) Control[3] |= 1;   // type 0Bh: the rectangle of the screen (E33D → E50F)
        foreach (var row in Rows)
        {
            row[3] = state;
            if (OriginalGroupPanel.Visible(row) is { } r && px >= r.X && py >= r.Y && px < r.X + r.Width && py < r.Y + r.Height) row[3] |= 1;
        }
        return choice;
    }

    /// <summary>A click (press and release at one point) between the passes of the clock: the port takes the press event of the window, so a click shorter than a frame is not lost.</summary>
    public (Choice Kind, int Row) Click(byte[] producer, Stocks stocks, ushort x, ushort y)
    {
        var choice = (Kind: Choice.None, Row: -1);
        foreach (uint buttons in new uint[] { 0, 1, 1, 0, 0 })
        {
            var next = Pass(producer, stocks, 0, buttons, x, y);
            if (choice.Kind == Choice.None) choice = next;
        }
        return choice;
    }

    /// <summary>The world of 5C2E, 6294 and 5CD9: the controller and the rows lie one after another (1Eh bytes each) as in the queue, the building and its owner are copies, the templates are the DAT records.</summary>
    private sealed class PanelWorld(OriginalBuildPanel panel, Func<byte, byte[]> raw) : IUnitActionWorld
    {
        public const uint InfoPointer = 0x7f2, ControlPointer = 0x1000, ProducerPointer = 0x100000, TemplatePointer = 0x80000;
        private const uint TemplateSize = 0xab;   // 68A0: 0ABh bytes per template
        private readonly Dictionary<byte, byte[]> _templates = [];
        private readonly byte[] _part = new byte[0xf5];
        private byte _asked;
        public byte[] Producer { get; private set; } = [];
        public byte[] Row = [];
        public byte? Shown;
        public bool Placed;
        public void SetProducer(byte[] record, Stocks stocks)
        {
            Producer = (byte[])record.Clone();
            BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(0x18), stocks.First); BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(0x1c), stocks.Second);
            BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(0x20), stocks.Third); BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(0x24), stocks.Fourth);
        }
        private byte[] TemplateAt(byte index) => _templates.TryGetValue(index, out var known) ? known : _templates[index] = raw(index);
        public byte[] Ds { get; } = new byte[0x10000];
        public byte[] L3 { get; } = new byte[0x1000];
        public uint PoolBase => ProducerPointer;
        public byte[] ObjectAt(uint pointer) => pointer == InfoPointer ? panel.Info : pointer == ProducerPointer ? Producer
            : pointer >= TemplatePointer && pointer < ProducerPointer ? TemplateAt((byte)((pointer - TemplatePointer) / TemplateSize)) : throw new InvalidOperationException($"object {pointer:X}");
        public byte[] PartOf(byte owner) => _part;
        public void Call(uint address, ActionRegs g)
        {
            switch (address)
            {
                case 0xe03c:   // the queue holds the record 2A0: found when its word +1 is AX
                    if ((g.Eax & 0xffff) == BinaryPrimitives.ReadUInt16LittleEndian(panel.Info.AsSpan(1))) { g.Edi = InfoPointer; g.Al = 0xff; g.Logic(0xff, 8); }
                    else { g.Edi = 0; g.Logic(0, 8); }
                    break;
                case 0x674f: Shown = null; break;
                case 0x68a0: _asked = g.Al; g.Edi = TemplatePointer + g.Al * TemplateSize; break;
                case 0x6c66: Shown = _asked; break;
                case 0x1e133 or 0x1e098 or 0xac23: break;   // the pictures and the figures of the prices: the HUD draws them (DrawPrice)
                case 0xe571: OriginalUnitActions.FE571(this, g, Row); break;
                case 0xe5ab: OriginalUnitActions.FE5AB(this, g, Row); break;
                case 0x5573: Placed = true; break;
                default: throw new InvalidOperationException($"call {address:X}");
            }
        }
        private (byte[] Bytes, int At)? Find(uint address)
        {
            if (address >= InfoPointer && address < InfoPointer + 0x1e) return (panel.Info, (int)(address - InfoPointer));
            if (address >= ControlPointer && address < ControlPointer + 0x1e * (uint)(panel.Rows.Count + 1))
            { int at = (int)(address - ControlPointer), k = at / 0x1e; return (k == 0 ? panel.Control : panel.Rows[k - 1], at % 0x1e); }
            if (address >= TemplatePointer && address < ProducerPointer)
            { var t = TemplateAt((byte)((address - TemplatePointer) / TemplateSize)); int at = (int)((address - TemplatePointer) % TemplateSize); return at < t.Length ? (t, at) : null; }
            return null;
        }
        public byte Peek(uint address) => Find(address) is { } p ? p.Bytes[p.At] : (byte)0;
        public void Poke(uint address, byte value) { if (Find(address) is { } p) p.Bytes[p.At] = value; }
        public void Out(ushort port, byte value) { }
        public byte[] Template => throw new NotSupportedException();
        public byte[] Stats => throw new NotSupportedException();
        public uint G512 { get; set; } public uint G51A => 0; public uint G51E => 0; public byte G1C9F { get; set; } public byte G522 => 0; public uint G50E { get; set; }
        public uint PlanePointer(uint k) => 0;
        public uint PlaneRead(uint address) => 0;
        public void PlaneWrite(uint address, uint value) { }
        public uint ArmyTable(byte army) => TemplatePointer;
        public byte TableByte(uint address) => 0xff;
        public byte Fs13D { get; set; } public byte Fs10 { get; set; } public byte G525 => 0; public byte G526 => 0; public byte G1C61 { get; set; } public uint G2730 => 0;
        public byte[] Route => throw new NotSupportedException();
        public uint TileDescriptor(uint cell) => 0;
        public uint TileProperty(uint cell, int offset) => 0;
        public uint Fs17F { get; set; }
        public void CallHandler(uint mode, ActionRegs g) { }
        public void SetG1CCB(int index, byte value) { }
    }
}
