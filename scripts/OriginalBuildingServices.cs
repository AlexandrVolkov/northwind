using System;
using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>FS services for WRK building scripts. Object references are offsets within the pool.</summary>
public static class OriginalBuildingServices
{
    private static uint D(byte[] a, int p) => ReadUInt32LittleEndian(a.AsSpan(p));

    // FS:1D, 81D9. The caller provides the plane selected by OBE[0D] & 3.
    public static uint Register(byte[] r, byte[] dat, uint offset, byte width, byte height,
        Span<byte> fog, Span<uint> plane, ReadOnlySpan<byte> tiles, ReadOnlySpan<byte> descriptors)
    {
        uint x = D(r, 4), y = D(r, 8);
        OriginalVisibilityRules.Reveal(fog, width, height, r[3], x, y, dat[0x47], r[0x16]);
        int center = (int)((y >> 5) * width + (x >> 5));
        if ((D(dat, 0x40) & 0x40000) == 0)
        {
            int start = (byte)((y >> 5) - (uint)(dat[4] >> 1)) * width +
                        (byte)((x >> 5) - (uint)(dat[3] >> 1));
            for (int row = 0; row < dat[4]; row++)
                plane.Slice(start + row * width, dat[3]).Fill(offset);
        }
        ushort tile = ReadUInt16LittleEndian(tiles[(4 * center)..]);
        return ReadUInt32LittleEndian(descriptors[(8 * tile)..]);
    }

    // FS:19, 9727. All three stack arguments reach the WRK initializer.
    public static bool Effect(EffectMemory pool, BuildingRegs g, uint[] args,
        Action<uint, uint, uint, uint, uint, uint> script)
    {
        var regs = new ActionRegs { Eax = g.Eax, Ebx = g.Ebx, Ecx = g.Ecx, Edx = g.Edx, Esi = g.Esi };
        OriginalEffectPool.Create(pool, regs, args, script);
        return regs.Zf;
    }

    // FS:19F, B319. Read +10 after D1BA because the transfer may change the chain.
    public static void TransferDistant(byte[] r, byte[] participant, byte participantCount,
        Func<uint, byte[]> record, Func<byte[], byte[]> template, Action<uint, byte> transfer)
    {
        uint end = D(participant, 9);
        for (uint p = D(participant, 14); p != end;)
        {
            var o = record(p);
            var t = template(o);
            if ((D(t, 0x40) & 8) != 0 && t[0x4e] != 255 && (sbyte)o[0x19] > (sbyte)t[0x46])
            {
                long dx = Math.Abs((long)D(r, 4) - D(o, 4)), dy = Math.Abs((long)D(r, 8) - D(o, 8));
                if ((byte)(Math.Max(dx, dy) >> 5) > 25) transfer(p, (byte)(participantCount - 1));
            }
            p += D(record(p), 0x10);   // B319 reads +10 of the record after D1BA
        }
    }

    // FS:197, 12588. The drop callback returns ZF from 12546 (true keeps the item).
    public static void DropInventory(BuildingRegs g, Span<byte> participant,
        Func<byte, byte, byte, byte, bool> dropOne)
    {
        var slots = participant.Slice(0xcd, 20);
        for (int i = 0; i < slots.Length; i++)
            if (slots[i] != 0 && !dropOne(slots[i], (byte)(g.Eax >> 8), (byte)g.Ecx, (byte)(g.Ecx >> 8)))
                slots[i] = 0;
    }

    // FS:51, AFDB. returnOffset is the first WRK byte AFTER the far-table call.
    public static int Build(OriginalBuilder engine, IBuilderWorld world, byte[] r, byte[] ownDat,
        Span<byte> participant, ReadOnlySpan<byte> wrk, int returnOffset, BuildingRegs g,
        Func<byte, byte, byte[]> template)
    {
        int data = unchecked(returnOffset + (int)g.Edx + 7);
        if ((D(ownDat, 0x40) & 8) != 0)
        {
            while (wrk[data] != r[0x22]) data += 4;
            engine.Run(world, r, template(r[0], r[0x22]), participant);
        }
        else
        {
            byte index = wrk[data];
            var t = template(r[0], index);
            uint x = (uint)(32 * r[0x32] + 16 * (t[3] & 1));
            uint y = (uint)(32 * r[0x33] + 16 * (t[4] & 1));
            uint packed = (g.Eax & 0xffff0000) | ((uint)r[0] << 8) | index;
            engine.RunAt(world, r, t, participant, index, x, y, packed, packed);
        }
        return data;
    }
}
