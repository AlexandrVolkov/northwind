using System;
using System.Buffers.Binary;
using System.Collections.Generic;

namespace Northwind;

/// <summary>The group panel of the original (mode L3[0] = 33h): 59DE (<see cref="OriginalUnitActions.F59DE"/>) queues one widget per distinct kind (army +0, template +0E) of the
/// living objects (+19 &gt; 0) of the selected group, a copy of L3:472h (type 5, key 33h, x = 1C0h, callback 608E, picture table +10 = +11 = 8, size +12 × +13 = 80 × 50, speed +1B = F9h):
/// +2 = template, +14 = army, +15 = the picture word +5 of the template, +8 = E0h − 1Bh · kinds + 32h · row. Every pass of the mission loop runs the ported callback
/// <see cref="OriginalUnitActions.F608E"/> of every row (the slide by the speed on the bit 2 of [19E7], slowed from 186h; the picture table fade E571/E5AB with C04h: 4 over the row,
/// 0Ch pressed, 8 else; a release over the row (+3 = 9) takes the kind out of the group by clearing +1B of its objects in the participant's chain), then the mouse state of E08B for
/// type 5: the rectangle (+4, +8, +12, +13) clipped to the 1C0h × 1C0h view (21A3D) and moved by 10h to the screen, where 1E153 draws it ([68E] + 2810h).</summary>
public sealed class OriginalGroupPanel
{
    /// <summary>L3:472h of NORWIND.EXE (the record 59DE queues per kind).</summary>
    public static readonly byte[] RowTemplate = Convert.FromHexString("853300" + "00" + "C0010000" + "00000000" + "8E600000" + "0808" + "5032" + "00" + "0000" + "000000" + "00" + "F9" + "0000");
    public const byte Key = 0x33;
    /// <summary>A member of the group: its record (+0 army, +0E template, +19 condition) and its id in the port.</summary>
    public readonly record struct Member(uint Id, byte[] Record);

    public List<byte[]> Rows { get; } = [];
    /// <summary>The number of living members 59DE counts ([1F31], kept in +16 of the panel widget).</summary>
    public int Count { get; private set; }
    private readonly PanelWorld _world = new();
    private readonly ActionRegs _regs = new();

    /// <summary>59DE over the members in chain order; <paramref name="picture"/> gives the word +5 of the template (army, template) (68A0).</summary>
    public OriginalGroupPanel(IReadOnlyList<Member> members, Func<byte, byte, ushort> picture)
    {
        var kinds = new List<(byte Template, byte Army)>();
        foreach (var m in members)
        {
            if ((sbyte)m.Record[0x19] <= 0) continue;
            Count++;
            var kind = (m.Record[0xe], m.Record[0]);
            if (!kinds.Contains(kind)) kinds.Add(kind);
        }
        int top = 0xe0 - 0x1b * kinds.Count;
        foreach (var (template, army) in kinds)
        {
            var row = (byte[])RowTemplate.Clone();
            row[2] = template; row[0x14] = army;
            BinaryPrimitives.WriteUInt16LittleEndian(row.AsSpan(0x15), picture(army, template));
            BinaryPrimitives.WriteInt32LittleEndian(row.AsSpan(8), top);
            top += 0x32; Rows.Add(row);
        }
    }

    /// <summary>One pass: the poll (<paramref name="buttons"/> the INT 33h mask), the callbacks 608E with the timer flags <paramref name="flags"/> ([19E7]), then the mouse state of E08B.
    /// Returns the ids of the members whose +1B the callbacks cleared (the kinds taken out of the group).</summary>
    public List<uint> Pass(IReadOnlyList<Member> members, byte flags, uint buttons, ushort x, ushort y)
    {
        var ds = _world.Ds; OriginalDefeatInput.Poll(ds, buttons, x, y);
        ds[0x19e7] = flags; ds[0x1972] = 0; ds[0x1c87] = 1;
        _world.SetChain(members);
        foreach (var row in Rows) { _world.Row = row; _regs.Esi = 0; OriginalUnitActions.F608E(_world, _regs, row); }
        var removed = new List<uint>();
        for (int k = 0; k < members.Count; k++) if (_world.Chain[k][0x1b] == 0) removed.Add(members[k].Id);
        byte state = (byte)((byte)(((byte)(ds[0x194b] << 2)) | ds[0x193a]) << 1);
        int px = BinaryPrimitives.ReadInt32LittleEndian(ds.AsSpan(0x194d)), py = BinaryPrimitives.ReadInt32LittleEndian(ds.AsSpan(0x1951));
        foreach (var row in Rows)
        {
            row[3] = state;
            if (Visible(row) is { } r && px >= r.X && py >= r.Y && px < r.X + r.Width && py < r.Y + r.Height) row[3] |= 1;
        }
        return removed;
    }

    /// <summary>The screen rectangle of a row (21A3D: clipped to the 1C0h × 1C0h view, then + 10h), or null when nothing is left.</summary>
    public static (int X, int Y, int Width, int Height, int SourceX, int SourceY)? Visible(byte[] row)
    {
        int x = BinaryPrimitives.ReadInt32LittleEndian(row.AsSpan(4)), y = BinaryPrimitives.ReadInt32LittleEndian(row.AsSpan(8)), w = row[0x12], h = row[0x13], sx = 0, sy = 0;
        if (x < 0) { sx = -x; w += x; x = 0; }
        if (y < 0) { sy = -y; h += y; y = 0; }
        w = Math.Min(w, 0x1c0 - x); h = Math.Min(h, 0x1c0 - y);
        if (w <= 0 || h <= 0) return null;
        return (x + 0x10, y + 0x10, w, h, sx, sy);
    }

    /// <summary>The world of 608E: E03C finds no widget 2Ch/FAh (the port's object panel is not in the queue), E571 and E5AB are the ported ones on the row, and the participant's
    /// chain is a pool of copies of the members' records (+1B = the group [1C87] = 1, +10 = the step to the next).</summary>
    private sealed class PanelWorld : IUnitActionWorld
    {
        private const int Stride = 0x60;
        public byte[] Row = [];
        public List<byte[]> Chain { get; } = [];
        private readonly byte[] _part = new byte[0xf5];
        public byte[] Ds { get; } = new byte[0x10000];
        public uint PoolBase => 0x100000;
        public void SetChain(IReadOnlyList<Member> members)
        {
            Chain.Clear();
            foreach (var m in members)
            {
                var copy = new byte[Stride]; Array.Copy(m.Record, copy, Math.Min(Stride, m.Record.Length));
                copy[0x1b] = 1; BinaryPrimitives.WriteUInt32LittleEndian(copy.AsSpan(0x10), Stride); Chain.Add(copy);
            }
            BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(0xe), 0);
            BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(9), (uint)(Stride * Chain.Count));
        }
        public byte[] ObjectAt(uint pointer)
        {
            int at = (int)(pointer - PoolBase);
            if (at < 0 || at % Stride != 0 || at / Stride >= Chain.Count) throw new InvalidOperationException($"object {pointer:X}");
            return Chain[at / Stride];
        }
        public byte[] PartOf(byte owner) => _part;
        public void Call(uint address, ActionRegs g)
        {
            switch (address)
            {
                case 0xe03c: g.Edi = 0; g.Al = 0; g.Logic(0, 8); break;   // ZF = 1: no widget 2Ch with FAh in the queue
                case 0xe571: OriginalUnitActions.FE571(this, g, Row); break;
                case 0xe5ab: OriginalUnitActions.FE5AB(this, g, Row); break;
                default: throw new InvalidOperationException($"call {address:X}");
            }
        }
        public void Out(ushort port, byte value) { }
        public byte[] Template => throw new NotSupportedException();
        public byte[] Stats => throw new NotSupportedException();
        public uint G512 { get; set; } public uint G51A => 0; public uint G51E => 0; public byte G1C9F { get; set; } public byte G522 => 0; public uint G50E { get; set; }
        public uint PlanePointer(uint k) => 0;
        public uint PlaneRead(uint address) => 0;
        public void PlaneWrite(uint address, uint value) { }
        public uint ArmyTable(byte army) => 0;
        public byte TableByte(uint address) => 0xff;
        public byte Fs13D { get; set; } public byte Fs10 { get; set; } public byte G525 => 0; public byte G526 => 0; public byte G1C61 { get; set; } public uint G2730 => 0;
        public byte[] Route => throw new NotSupportedException();
        public uint TileDescriptor(uint cell) => 0;
        public uint TileProperty(uint cell, int offset) => 0;
        public uint Fs17F { get; set; }
        public byte[] L3 { get; } = new byte[0x1000];
        public void CallHandler(uint mode, ActionRegs g) { }
        public byte Peek(uint address) => 0;
        public void Poke(uint address, byte value) { }
        public void SetG1CCB(int index, byte value) { }
    }
}
