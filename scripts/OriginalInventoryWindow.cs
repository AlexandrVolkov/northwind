using System;
using System.Buffers.Binary;
using System.Collections.Generic;

namespace Northwind;

/// <summary>The inventory window of the original (tool state L3[2] = 0Bh) over one data segment (LE:3: the cursor state L3[0..13h], the widget queue 7F2h..[DCE],
/// the globals of the mouse and the item table 4191h). It opens by 5593 (<see cref="OriginalUnitActions.F5593"/>: L3[2] = L3[12] = 0Bh, DF2A 30h, DEE4 of the block 466E):
/// the callback 125CE of the block lays out the panel 4677 and one row 4695 per held item (<see cref="OriginalInventory.Open"/>), then queues the block 46B3 (the hint 46BC,
/// callback E65A = ret). 5593 is reached from the button «Выбор» (mode 0Bh) of the leader (ARMY__02 template 20; dispatcher 61C7..6228) and from the pickup 12462
/// when the player [1972] takes an item (12491). One pass of the mission loop (5525) is the poll, the callbacks E559 in queue order — 12676 (the scroll; in any other
/// state 12712 takes the window down: 674F, DF2A 30h), 12729 per row (the hover writes +2 to +1A of the hint, E5AB answers a release: 55D1 / 566A set the target states
/// 0Ch / 0Dh, otherwise 124FD uses the item), 127AD (the name of the hovered item) —, then 486D (<see cref="OriginalUnitActions.F486D"/>: L3[4] the buttons over the 1C0h view at 10h, the object
/// under the pointer L3[5] by 67C0 and its kind L3[0D]; the handler of the state: 55B5 ends 0Bh on Esc or a right release, 55E0 / 5679 aim the item at the ground / an object), then E08B
/// (<see cref="OriginalUnitActions.FE08B"/>: the mouse state +3 of every widget for the next pass). 124FD itself is <see cref="OriginalInventory.Apply"/>, run by the caller.</summary>
public sealed class OriginalInventoryWindow
{
    /// <summary>The headers of the blocks of LE:3 466E (DEE4: size 1Eh, callback 125CE, mode 30h) and 46B3 (size 1Eh, callback E65A, mode 30h) of NORWIND.EXE.</summary>
    public static readonly byte[] PanelHeader = Convert.FromHexString("1e000000ce25010030"), HintHeader = Convert.FromHexString("1e0000005ae6000030");
    public const byte Key = 0x30;
    public const int PanelBlock = 0x466e, RowTemplate = 0x4695, HintBlock = 0x46b3, ItemTable = 0x4191, ItemEntry = 0x19, Queue = 0x7f2, QueueEnd = 0xdce;
    /// <summary>Where 127AD writes the name: 6C66 with ECX = 14h (x) and EDX = 1D0h (y); 674F clears the line first.</summary>
    public const int NameX = 0x14, NameY = 0x1d0;
    /// <summary>The fake name pointers of the item table entries (+8): 127AD hands one to 6C66, which tells the code it names.</summary>
    private const uint NamePointer = 0x90000;
    /// <summary>The fake addresses of the map memory 67C0 reads: the fog [18DA], the planes [18CE..18D6] and the template tables.</summary>
    private const uint FogBase = 0x50000000, PlaneBase = 0x60000000, PlaneStride = 0x1000000;

    private readonly OriginalInventory _inventory = new();
    private readonly World _world;
    private readonly ActionRegs _regs = new();
    public byte[] Ds => _world.Ds;
    public OriginalInventoryWindow()
    {
        _world = new World(this);
        PanelHeader.CopyTo(Ds, PanelBlock); _inventory.Panel.CopyTo(Ds, PanelBlock + 9);
        _inventory.Item.CopyTo(Ds, RowTemplate);
        HintHeader.CopyTo(Ds, HintBlock); _inventory.Hint.CopyTo(Ds, HintBlock + 9);
        BinaryPrimitives.WriteUInt32LittleEndian(Ds.AsSpan(QueueEnd), Queue);
    }

    /// <summary>The state L3[2]: 0Bh the window, 0Ch / 0Dh aiming at the ground / an object, 0 none of them.</summary>
    public byte State => Ds[2];
    public bool Active => State is 0xb or 0xc or 0xd;
    /// <summary>The code whose name 127AD shows, or null after 674F cleared the line.</summary>
    public byte? Shown { get; private set; }
    /// <summary>The cursor frames [1946] (first in the low word) a handler of this pass set, or 0.</summary>
    public uint Cursor => BinaryPrimitives.ReadUInt32LittleEndian(Ds.AsSpan(0x1946));
    /// <summary>The effects A4A9 asked for in the last call (EAX ≠ 0).</summary>
    public List<uint> Sounds { get; } = [];

    /// <summary>The queued widgets of the window (copies, in queue order: the panel, the rows, the hint).</summary>
    public List<byte[]> Widgets()
    {
        var list = new List<byte[]>();
        for (int at = Queue; at < End; at += 0x1e) if (Ds[at + 1] == Key) list.Add(Ds.AsSpan(at, 0x1e).ToArray());
        return list;
    }
    private int End => (int)BinaryPrimitives.ReadUInt32LittleEndian(Ds.AsSpan(QueueEnd));

    /// <summary>4938: the tool is over; the next pass takes the rows down (12712).</summary>
    public void Leave() { if (Active) OriginalUnitActions.F4938(_world, _regs); }

    private void Load(byte owner, ReadOnlySpan<byte> inventory, byte[][] entries)
    {
        Ds[0x1972] = owner; inventory[..OriginalItemRules.Slots].CopyTo(_world.Part.AsSpan(0xcd));
        for (int code = 0; code < entries.Length; code++)
        {
            var at = ItemTable + ItemEntry * code;
            entries[code].AsSpan(0xc).CopyTo(Ds.AsSpan(at + 0xc, ItemEntry - 0xc));
            BinaryPrimitives.WriteUInt32LittleEndian(Ds.AsSpan(at + 8), NamePointer + (uint)code);
        }
    }

    /// <summary>5593 for the participant <paramref name="owner"/> ([1972]) holding <paramref name="inventory"/> (+CD, 20 slots); <paramref name="entries"/> are the item table entries.</summary>
    public void Open(byte owner, ReadOnlySpan<byte> inventory, byte[][] entries)
    {
        Load(owner, inventory, entries); Sounds.Clear(); Log.Clear();
        OriginalUnitActions.F5593(_world, _regs);
    }

    /// <summary>The map side of 486D / 67C0 (<see cref="OriginalUnitActions.F67C0"/>): the pool base [6AA], the template tables [6CA + 56h · army + 4], the objects,
    /// the occupancy planes [18CE + 4 · plane], the tile descriptors of the cells, the fog [18DA] and its width [18DE], the visibility mask [1CA8] and the war mask +12
    /// of the participant [1972] and the last participant [1971].</summary>
    public interface IMap
    {
        uint PoolBase { get; }
        uint ArmyTable(byte army);
        byte[] ObjectAt(uint pointer);
        uint PlaneRead(int plane, int cell);
        uint TileProperty(uint cell, int offset);
        byte Fog(int cell);
        byte Width { get; }
        byte Visible { get; }
        uint War { get; }
        /// <summary>[1971]: the last participant (2DF8: the count of the SCN header − 1).</summary>
        byte Last { get; }
    }
    /// <summary>The calls to the services outside the window, in order (address, value): 674F (0), 6C66 (the code), A4A9 / 1416B (the effect), 124FD (AL | AH &lt;&lt; 8 | CX &lt;&lt; 16, then EDI).</summary>
    public List<(uint Address, uint Value)> Log { get; } = [];

    /// <summary>One pass (see the class). <paramref name="buttons"/> is the INT 33h mask, (<paramref name="x"/>, <paramref name="y"/>) the pointer in the 640 × 480 frame,
    /// <paramref name="view"/> the cell at the corner of the view ([1906]/[190A]; [190E]/[1912] are its pixel) and <paramref name="size"/> the map in pixels ([18E6]/[18EA])
    /// — the poll makes the pixel under the pointer [1955]/[1959] of them —, <paramref name="key"/> the scan code word [1C35], <paramref name="map"/> what 67C0 reads.
    /// Returns the use 124FD asks for (null when none).</summary>
    public OriginalInventory.UseRequest? Pass(byte owner, ReadOnlySpan<byte> inventory, byte[][] entries, byte flags, uint buttons, ushort x, ushort y,
        (uint X, uint Y) view, (uint Width, uint Height) size, ushort key, IMap map)
    {
        Load(owner, inventory, entries); Sounds.Clear(); Log.Clear(); _world.Use = null;
        var ds = Ds; _world.Map = map;
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x1906), view.X); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x190a), view.Y);
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x190e), view.X << 5); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x1912), view.Y << 5);
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x6aa), map.PoolBase); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x18da), FogBase);
        ds[0x18de] = map.Width; ds[0x1ca8] = map.Visible; ds[0x1971] = map.Last; BinaryPrimitives.WriteUInt32LittleEndian(_world.Part.AsSpan(0x12), map.War);
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x18e6), size.Width); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x18ea), size.Height);
        OriginalDefeatInput.Poll(ds, buttons, x, y);
        BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan(0x1c35), key); ds[0x19e7] = flags;
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x1946), 0); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x1965), 0);
        // E559: the callback +0C of every record with ESI = the record; a callback that changes the queue (12712) leaves the records behind it to the next pass.
        for (int at = Queue; at < End; at += 0x1e)
        {
            uint handler = BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at + 0xc)); int end = End;
            var r = ds.AsSpan(at, end - at).ToArray(); _world.Record = r; _regs.Esi = (uint)at;
            switch (handler)
            {
                case 0x12676: OriginalUnitActions.F12676(_world, _regs, r); break;
                case 0x12729: OriginalUnitActions.F12729(_world, _regs, r); break;
                case 0x127ad: OriginalUnitActions.F127AD(_world, _regs, r); break;
                default: continue;   // the records of other keys belong to other windows of the port
            }
            if (End == end) r.CopyTo(ds, at);
        }
        OriginalUnitActions.F486D(_world, _regs);   // the handler of the state through the table L3+14h: World.CallHandler
        OriginalUnitActions.FE08B(_world, _regs);
        _world.Map = null;
        return _world.Use;
    }

    /// <summary>The screen rectangle of a row (21A3D: clipped to the 1C0h × 1C0h view, then + 10h), or null when nothing is left.</summary>
    public static (int X, int Y, int Width, int Height, int SourceX, int SourceY)? Visible(byte[] row) => OriginalGroupPanel.Visible(row);

    /// <summary>The world of the handlers: DS and L3 are one array (LE:3), the participant record holds the inventory at +CD, the queue routines and E08B run as ported;
    /// the drawing services of E08B are recorded stubs (the scene draws the queue).</summary>
    private sealed class World(OriginalInventoryWindow window) : IUnitActionWorld
    {
        public byte[] Ds { get; } = new byte[0x10000];
        public byte[] L3 => Ds;
        public byte[] Part { get; } = new byte[0xf5];
        public byte[] Record = [];
        public OriginalInventory.UseRequest? Use;
        public IMap? Map;
        private IMap M => Map ?? throw new InvalidOperationException("67C0 outside a pass");
        public uint PoolBase => M.PoolBase;
        public void Call(uint address, ActionRegs g)
        {
            switch (address)
            {
                case 0xdee4: OriginalUnitActions.FDEE4(this, g); break;
                case 0xdf2a: OriginalUnitActions.FDF2A(this, g); break;
                case 0x125ce: Layout(g); break;
                case 0xe65a: break;
                case 0xa4a9: case 0x1416b: if (g.Eax != 0) { window.Sounds.Add(g.Eax); window.Log.Add((0xa4a9, g.Eax)); } break;
                case 0xe03c: OriginalUnitActions.FE03C(this, g); break;
                case 0xe571: OriginalUnitActions.FE571(this, g, Record); break;
                case 0xe5ab: OriginalUnitActions.FE5AB(this, g, Record); break;
                case 0x674f: window.Shown = null; window.Log.Add((0x674f, 0)); break;
                case 0x6c66: window.Shown = (byte)(g.Esi - NamePointer); window.Log.Add((0x6c66, window.Shown.Value)); break;
                case 0x124d8:   // the slot of AL in the inventory of DL: found - BH |= FFh (ZF = 0), else ZF from the last compare (1)
                    g.Logic(Array.IndexOf(Part, g.Al, 0xcd, OriginalItemRules.Slots) >= 0 ? 0xffu : 0u, 8); break;
                case 0x124fd:
                {
                    window.Log.Add((0x124fd, (g.Eax & 0xffff) | (g.Ecx << 16))); window.Log.Add((0x124fd, g.Edi));
                    int slot = Array.IndexOf(Part, g.Al, 0xcd, OriginalItemRules.Slots);
                    if (slot >= 0) Use = new(g.Al, g.Ah, (byte)(slot - 0xcd), g.Cl, g.Ch, g.Edi - BinaryPrimitives.ReadUInt32LittleEndian(Ds.AsSpan(0x6aa)));
                    break;
                }
                case 0x4938: OriginalUnitActions.F4938(this, g); break;
                case 0x21a3d: OriginalUnitActions.F21A3D(this, g); break;
                default: break;   // the drawing services of E08B (1E133, 1E153, 1DF08, 1DF3C, 1E098, 1E0DE, 1DF7B, 3EEA, 3F32, the text and the frames)
            }
        }

        // 125CE: the panel EDI gets the top +1A and the count +1C, one row per item is appended (DF7E with AL = 1), then DEE4 46B3 and A4A9 with 0.
        private void Layout(ActionRegs g)
        {
            var rows = window._inventory.Open(Part.AsSpan(0xcd, OriginalItemRules.Slots), _ => { });
            int panel = (int)g.Edi; rows.AsSpan(0x1a, 3).CopyTo(Ds.AsSpan(panel + 0x1a));
            for (int p = 0x1e; p < rows.Length; p += 0x1e)
            {
                int end = (int)BinaryPrimitives.ReadUInt32LittleEndian(Ds.AsSpan(QueueEnd));
                if (QueueEnd - end < 0x1e) break;
                rows.AsSpan(p, 0x1e).CopyTo(Ds.AsSpan(end)); BinaryPrimitives.WriteUInt32LittleEndian(Ds.AsSpan(QueueEnd), (uint)(end + 0x1e));
            }
            g.Esi = HintBlock; OriginalUnitActions.FDEE4(this, g); g.Eax = 0; Call(0xa4a9, g);
        }

        public void Out(ushort port, byte value) { }
        public byte[] ObjectAt(uint pointer) => M.ObjectAt(pointer);
        public byte[] Template => throw new NotSupportedException();
        public byte[] Stats => throw new NotSupportedException();
        public uint G512 { get; set; } public uint G51A => 0; public uint G51E => 0; public byte G1C9F { get; set; } public byte G522 => 0; public uint G50E { get; set; }
        public byte[] PartOf(byte owner) => Part;
        public uint PlanePointer(uint k) => PlaneBase + k * PlaneStride;
        public uint PlaneRead(uint address) => M.PlaneRead((int)((address - PlaneBase) / PlaneStride), (int)((address - PlaneBase) % PlaneStride / 4));
        public void PlaneWrite(uint address, uint value) { }
        public uint ArmyTable(byte army) => M.ArmyTable(army);
        public byte TableByte(uint address) => 0xff;
        public byte Fs13D { get; set; } public byte Fs10 { get; set; } public byte G525 => 0; public byte G526 => 0; public byte G1C61 { get; set; } public uint G2730 => 0;
        public byte[] Route => throw new NotSupportedException();
        public uint TileDescriptor(uint cell) => 0;
        public uint TileProperty(uint cell, int offset) => M.TileProperty(cell, offset);
        public uint Fs17F { get; set; }
        // 486D: call [L3 + 14h + 4 · mode]; the other states (the play mode 4965, the orders) are the scene's.
        public void CallHandler(uint mode, ActionRegs g)
        {
            switch (mode)
            {
                case 0xb: OriginalUnitActions.F55B5(this, g); break;
                case 0xc: OriginalUnitActions.F55E0(this, g); break;
                case 0xd: OriginalUnitActions.F5679(this, g); break;
            }
        }
        public byte Peek(uint address) => address >= FogBase && address < PlaneBase ? M.Fog((int)(address - FogBase)) : address < Ds.Length ? Ds[address] : (byte)0;
        public void Poke(uint address, byte value) { if (address < Ds.Length) Ds[address] = value; }
        public void SetG1CCB(int index, byte value) { }
    }
}
