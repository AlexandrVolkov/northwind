using System.Buffers.Binary;

namespace Northwind;

/// <summary>ARMY__00.WRK 6FE / 735. AH=1 updates ESI. All other events initialize EDI.</summary>
public static class OriginalEffectSparks
{
    public static void Run(Func<byte> random, byte[] source, byte[] destination, int ah, bool kind5)
    {
        if (ah != 1)
        {
            ushort frame = kind5 ? (ushort)0x7d : (ushort)(0x62 + (random() & 8));
            BinaryPrimitives.WriteUInt16LittleEndian(destination.AsSpan(3), frame);
            destination[0] = kind5 ? (byte)5 : (byte)4;
            destination[0x16] = 2;
            destination[0x17] = 8;
            return;
        }

        if (--source[0x16] != 0) return;
        source[0x16] = 2;
        var field = source.AsSpan(3, 2);
        BinaryPrimitives.WriteUInt16LittleEndian(field, (ushort)(BinaryPrimitives.ReadUInt16LittleEndian(field) + 1));
        if (--source[0x17] == 0) source[0] = 0xff;
    }
}
