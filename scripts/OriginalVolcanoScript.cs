using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>ARMY__04.WRK A0, D3 and 10A. OriginalVolcano emits these effects.
/// The services operate on the same effect record as the caller.</summary>
public static class OriginalVolcanoScript
{
    public interface IWorld
    {
        byte Random();                        // FS:109
        void Scatter(byte radius, byte speed); // FS:AD
        bool Landed();                        // FS:A5, ZF
        byte Strike(ushort ax);               // FS:A9, AL
    }

    private static void Advance(Span<byte> r, int delta)
        => WriteUInt16LittleEndian(r[3..], unchecked((ushort)(ReadUInt16LittleEndian(r[3..])+delta)));

    public static void Run(IWorld world, Span<byte> r, byte kind, byte ah, byte tick)
    {
        if (kind > 2) throw new ArgumentOutOfRangeException(nameof(kind));
        if (ah != 1)
        {
            r[0] = kind;
            if (kind == 0)
            {
                WriteUInt16LittleEndian(r[3..], 1);
                r[0x16] = 2; r[0x17] = 35; r[0x11] = 0;
            }
            else if (kind == 1)
            {
                WriteUInt16LittleEndian(r[3..], 0x24);
                r[0x16] = 3; r[0x17] = 20;
            }
            else
            {
                WriteUInt16LittleEndian(r[3..], (ushort)((world.Random() & 1) != 0 ? 0x38 : 0x48));
                r[0x16] = 0; r[0x17] = 6;
                world.Scatter(5, 4);
            }
            return;
        }
        if (kind != 2)
        {
            if (--r[0x16] != 0) return;
            r[0x16] = (byte)(kind == 0 ? 2 : r[0x17] <= 5 ? 220 : 3);
            Advance(r, 1);
            if (--r[0x17] == 0) r[0] = 255;
            return;
        }
        if (r[0x16] != 0)
        {
            if ((tick & 1) != 0) return;
            Advance(r, 1);
            if (--r[0x17] == 0) r[0] = 255;
            return;
        }
        if ((tick & 1) == 0)
        {
            Advance(r, 1);
            if (--r[0x17] == 0) { Advance(r, -6); r[0x17] = 6; }
        }
        if (!world.Landed()) return;
        if (world.Strike(0x30a) == 2) { r[0] = 255; return; }
        r[0x16] = 1;
        Advance(r, r[0x17]);
        r[0x17] = 10;
    }
}
