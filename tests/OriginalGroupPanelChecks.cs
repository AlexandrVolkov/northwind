using System.Buffers.Binary;
using Northwind;

public partial class TestRunner
{
    /// <summary>The group panel (<see cref="OriginalGroupPanel"/>): its rows equal what the ported 59DE (<see cref="OriginalUnitActions.F59DE"/>, x86-verified in unit-actions.json) queues
    /// for random chains; the passes slide the rows in to rest at x = 16Ch, fade the picture table towards 4 under the pointer and 0Ch pressed, and a release over a row takes its kind out.</summary>
    private void OriginalGroupPanelChecks()
    {
        var rng = new Random(59);
        int cases = 0, mismatches = 0; string first = "";
        static ushort Picture(byte army, byte template) => (ushort)(0x600 + army * 0x40 + template);
        for (int c = 0; c < 300; c++)
        {
            var chain = new List<byte[]>();
            for (int k = rng.Next(0, 14); k > 0; k--)
            {
                var r = new byte[0x60]; r[0] = (byte)rng.Next(3); r[0xe] = (byte)rng.Next(5); r[0x19] = (byte)(sbyte)rng.Next(-3, 5); r[0x1b] = (byte)(rng.Next(4) == 0 ? 2 : 1);
                chain.Add(r);
            }
            var members = chain.Select((r, i) => (r, i)).Where(p => p.r[0x1b] == 1).Select(p => new OriginalGroupPanel.Member((uint)p.i, p.r)).ToList();
            var panel = new OriginalGroupPanel(members, Picture);
            var world = new GroupReplayWorld(chain, Picture); var g = new ActionRegs { Edi = GroupReplayWorld.WidgetPointer };
            OriginalUnitActions.F59DE(world, g);
            var queued = new List<byte[]>();
            for (int at = 0x7f2; at < BinaryPrimitives.ReadUInt32LittleEndian(world.L3.AsSpan(0xdce)); at += 0x1e) queued.Add(world.L3.AsSpan(at, 0x1e).ToArray());
            bool same = queued.Count == panel.Rows.Count && queued.Zip(panel.Rows).All(p => p.First.AsSpan().SequenceEqual(p.Second))
                && (panel.Rows.Count == 0 || BinaryPrimitives.ReadUInt32LittleEndian(world.Widget.AsSpan(0x16)) == panel.Count);
            cases++;
            if (!same) { mismatches++; if (first == "") first = $"case {c}: queued {queued.Count}, rows {panel.Rows.Count}, count {BinaryPrimitives.ReadUInt32LittleEndian(world.Widget.AsSpan(0x16))}/{panel.Count}"; }
        }
        Check(mismatches == 0, $"The group panel queues the rows of 59DE ({cases} chains, {mismatches} mismatches {first})");

        var group = new List<OriginalGroupPanel.Member>();
        for (int k = 0; k < 5; k++) { var r = new byte[0x60]; r[0] = 1; r[0xe] = (byte)(k % 2); r[0x19] = 10; group.Add(new((uint)(100 + k), r)); }
        var two = new OriginalGroupPanel(group, Picture);
        for (int t = 0; t < 40; t++) two.Pass(group, 2, 0, 0, 0);
        int restX = BinaryPrimitives.ReadInt32LittleEndian(two.Rows[0].AsSpan(4));
        Check(two.Rows.Count == 2 && restX == 0x16c && two.Rows[0][0x1b] == 0 && BinaryPrimitives.ReadInt32LittleEndian(two.Rows[0].AsSpan(8)) == 0xe0 - 2 * 0x1b,
            $"Two kinds give two rows that slide in to rest at x = 16Ch ({two.Rows.Count} rows, x {restX:X}, speed {two.Rows[0][0x1b]:X})");
        var spot = OriginalGroupPanel.Visible(two.Rows[1])!.Value; ushort px = (ushort)(spot.X + 5), py = (ushort)(spot.Y + 5);
        var seen = new HashSet<byte> { two.Rows[1][0x10] };
        for (int t = 0; t < 12; t++) { two.Pass(group, 1, 0, px, py); seen.Add(two.Rows[1][0x10]); }
        byte hover = two.Rows[1][0x10], other = two.Rows[0][0x10]; var shownOver = two.Shown;
        for (int t = 0; t < 12; t++) { two.Pass(group, 1, 1, px, py); seen.Add(two.Rows[1][0x10]); }
        byte pressed = two.Rows[1][0x10];
        var removed = two.Pass(group, 1, 0, px, py);
        Check(hover == 4 && other == 8 && pressed == 0xc, $"The picture table fades to 4 under the pointer and to 0Ch pressed, 8 elsewhere ({hover:X}, {pressed:X}, {other:X})");
        var released = two.Pass(group, 1, 0, px, py);
        Check(removed.Count == 0 && released.SequenceEqual(new uint[] { 101, 103 }), $"A release over the row of the template 1 takes its members out of the group ({string.Join(",", released)})");
        var shownAfter = two.Shown;
        for (int t = 0; t < 12; t++) { two.Pass(group, 1, 0, 0, 0); seen.Add(two.Rows[1][0x10]); }   // away: 4 steps up to 8
        Check(shownOver == (1, 1) && shownAfter == (1, 1) && two.Shown == null && two.Info[0x1a] == 0xff && two.Info[0x1b] == 0xff && two.Info[0x1c] == 1,
            $"Over a row 608E gives the record 2A0 (E03C, FA2Ch) its kind and 5CD9 shows the name; away from the rows 674F clears it ({shownOver}, {shownAfter}, {two.Shown})");
        for (int t = 0; t < 12; t++) { two.Pass(group, 1, 1, px, py); seen.Add(two.Rows[1][0x10]); }
        for (int t = 0; t < 12; t++) { two.Pass(group, 1, 1, 0, 0); seen.Add(two.Rows[1][0x10]); }   // pressed, then away: 0Ch steps down to 8
        var faded = InterfaceData.Load().Armies.Single(a => a.Army == 2).FadedPortraits;
        var missing = seen.Where(table => faded.Region(0, table) == null).ToList();
        Check(seen.Contains(4) && seen.Contains(0xc) && seen.Contains(7) && seen.Contains(9) && missing.Count == 0 && faded.Region(0, 3) == null && faded.Region(9, 0xc) == new Godot.Rect2(80, 8 * faded.BandHeight + 50, 80, 50),
            $"Every picture table the row walks through (608E steps it by E571 and again by E5AB: 4..0Ch) has a band of FADE_COL in the exported atlas ({string.Join(",", seen.Order())}; missing {string.Join(",", missing)})");
    }

    /// <summary>The memory of 59DE: the participant's chain (pool records with +10 = the step), the widget EDI, the templates of the armies (word +5 = the picture), the queue of L3 at 7F2h.</summary>
    private sealed class GroupReplayWorld : IUnitActionWorld
    {
        public const uint WidgetPointer = 0x3f0000, TableBase = 0x200000;
        private const int Stride = 0x60;
        private readonly List<byte[]> _chain;
        private readonly Func<byte, byte, ushort> _picture;
        private readonly byte[] _part = new byte[0xf5];
        public byte[] Widget { get; } = new byte[0x1e];
        public GroupReplayWorld(List<byte[]> chain, Func<byte, byte, ushort> picture)
        {
            _chain = chain; _picture = picture;
            foreach (var r in chain) BinaryPrimitives.WriteUInt32LittleEndian(r.AsSpan(0x10), Stride);
            BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(0xe), 0); BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(9), (uint)(Stride * chain.Count));
            Ds[0x1972] = 0; Ds[0x1c87] = 1; BinaryPrimitives.WriteUInt32LittleEndian(L3.AsSpan(0xdce), 0x7f2);
        }
        public byte[] Ds { get; } = new byte[0x10000];
        public byte[] L3 { get; } = new byte[0x1000];
        public uint PoolBase => 0x100000;
        public byte[] ObjectAt(uint pointer)
        {
            if (pointer == WidgetPointer) return Widget;
            if (pointer >= TableBase)
            {
                byte army = (byte)((pointer - TableBase) / 0x10000), template = (byte)((pointer - TableBase) % 0x10000 / 0xab);
                var t = new byte[0xab]; BinaryPrimitives.WriteUInt16LittleEndian(t.AsSpan(5), _picture(army, template)); return t;
            }
            return _chain[(int)((pointer - PoolBase) / Stride)];
        }
        public uint ArmyTable(byte army) => TableBase + army * 0x10000u;
        public byte Peek(uint address) => OriginalGroupPanel.RowTemplate[address - 0x472];
        public byte[] PartOf(byte owner) => _part;
        public void Call(uint address, ActionRegs g) { if (address != 0xdee4) throw new InvalidOperationException($"call {address:X}"); }
        public void Out(ushort port, byte value) { }
        public byte[] Template => throw new NotSupportedException();
        public byte[] Stats => throw new NotSupportedException();
        public uint G512 { get; set; } public uint G51A => 0; public uint G51E => 0; public byte G1C9F { get; set; } public byte G522 => 0; public uint G50E { get; set; }
        public uint PlanePointer(uint k) => 0;
        public uint PlaneRead(uint address) => 0;
        public void PlaneWrite(uint address, uint value) { }
        public byte TableByte(uint address) => 0xff;
        public byte Fs13D { get; set; } public byte Fs10 { get; set; } public byte G525 => 0; public byte G526 => 0; public byte G1C61 { get; set; } public uint G2730 => 0;
        public byte[] Route => throw new NotSupportedException();
        public uint TileDescriptor(uint cell) => 0;
        public uint TileProperty(uint cell, int offset) => 0;
        public uint Fs17F { get; set; }
        public void CallHandler(uint mode, ActionRegs g) { }
        public void Poke(uint address, byte value) { }
        public void SetG1CCB(int index, byte value) { }
    }
}
