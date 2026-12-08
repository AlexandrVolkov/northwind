using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>State 3 of the mages and their phantoms: FS:105 (LE:1 878D), the vanishing action. At rest it starts the frame range after the death block — DAT[78] frames from
/// 8·(4A+4B) + 4·ΣDAT[4F..52] — through 8D0B (request 5 in the high nibble of +2D, the range in +22/+23): forwards when +32 = 0 (the mage vanishes, +15 = 1), backwards otherwise
/// (he returns, +15 = 2). A vanishing mage is done when the request is gone (the range has played), +32 = FF and +17 |= 200h; a returning one is done as soon as the playback has
/// begun (+2D low nibble 5): +32 = 0 and the visibility mask +20 = FF — he is visible while the animation still runs. The whole of 878D is <see cref="OriginalUnitActions.F878D"/> (verified by Unicorn); ADAPTER: the rest of 9210 (the idle frame after the range) is
/// <see cref="Motion"/>.</summary>
public static class OriginalVanishAction
{
    /// <returns>true when the action is done (AL = 0), false while it goes on. This is <see cref="OriginalUnitActions.F878D"/>, verified function by function against the original x86
    /// (tools/verify_unit_actions.py, tests/fixtures/unit-actions.json); the callees 8D89 (decode of +2D/+30/+15), 8C98 (clear the pending request) and 8D0B (the frame range request)
    /// are the ported order helpers.</returns>
    public static bool Step(byte[] r, byte[] template)
    {
        var g = new ActionRegs(); OriginalUnitActions.F878D(new VanishWorld(r, template), g, r);
        return g.Al == 0;
    }

    private sealed class VanishWorld(byte[] record, byte[] template) : IUnitActionWorld
    {
        private readonly OriginalUnitOrders.Globals _globals = new();
        public void Call(uint address, ActionRegs g)
        {
            var o = new OrderRegs { Eax = g.Eax, Ebx = g.Ebx, Ecx = g.Ecx, Edx = g.Edx, Edi = g.Edi, Zf = g.Zf };
            switch (address)
            {
                case 0x8d89: OriginalUnitOrders.Decode(record, o, _globals); break;
                case 0x8d0b: OriginalUnitOrders.RequestRange(record, o); break;
                case 0x8c98: record[0x2d] &= 0x0f; o.Zf = record[0x2d] == 0; break;   // clear the pending request
                default: throw new InvalidOperationException($"878D calls {address:X}");
            }
            g.Eax = o.Eax; g.Ebx = o.Ebx; g.Ecx = o.Ecx; g.Edx = o.Edx; g.Edi = o.Edi; g.Zf = o.Zf;
        }
        public byte[] Template => template;
        private static T No<T>() => throw new InvalidOperationException("not used by 878D");
        public void Out(ushort port, byte value) => No<int>();
        public byte[] ObjectAt(uint pointer) => No<byte[]>();
        public byte[] Stats => No<byte[]>();
        public uint PoolBase => No<uint>();
        public uint G512 { get => No<uint>(); set => No<int>(); }
        public uint G51A => No<uint>();
        public uint G51E => No<uint>();
        public byte G1C9F { get => No<byte>(); set => No<int>(); }
        public byte G522 => No<byte>();
        public uint G50E { get => No<uint>(); set => No<int>(); }
        public byte[] PartOf(byte owner) => No<byte[]>();
        public byte[] Ds => No<byte[]>();
        public uint PlanePointer(uint k) => No<uint>();
        public uint PlaneRead(uint address) => No<uint>();
        public void PlaneWrite(uint address, uint value) => No<int>();
        public uint ArmyTable(byte army) => No<uint>();
        public byte TableByte(uint address) => No<byte>();
        public byte Fs13D { get => No<byte>(); set => No<int>(); }
        public byte Fs10 { get => No<byte>(); set => No<int>(); }
        public uint Fs17F { get => No<uint>(); set => No<int>(); }
        public byte G525 => No<byte>();
        public byte G526 => No<byte>();
        public byte G1C61 { get => No<byte>(); set => No<int>(); }
        public uint G2730 => No<uint>();
        public byte[] Route => No<byte[]>();
        public uint TileDescriptor(uint tile) => No<uint>();
        public byte[] L3 => No<byte[]>();
        public void CallHandler(uint mode, ActionRegs g) => No<int>();
        public byte Peek(uint address) => No<byte>();
        public void Poke(uint address, byte value) => No<int>();
        public uint TileProperty(uint cell, int offset) => No<uint>();
        public void SetG1CCB(int index, byte value) => No<int>();
    }

    /// <summary>The slice of the unit machine 9210 these actions need: state 0 with a request of 5 begins the frame range, state 5 plays it, and at its end the request is cleared (9275)
    /// and the standing frame of the heading is shown (92CA).</summary>
    public static class Motion
    {
        public static void Step(Span<byte> r, ReadOnlySpan<byte> template)
        {
            int current = r[0x2d] & 15, requested = r[0x2d] >> 4;
            if (current == 0 && requested == 5) { r[0x24] = 0; OriginalFrameRange.Begin(r, template); return; }
            if (current != 5) return;
            if (OriginalFrameRange.Step(r, template)) return;
            r[0x2d] = 0; r[0x24] = 0;
            BinaryPrimitives.WriteUInt16LittleEndian(r[1..], unchecked((ushort)((r[0x25] & 7) * template[0x4a] + BinaryPrimitives.ReadUInt16LittleEndian(template[0x48..]))));
        }
    }
}
