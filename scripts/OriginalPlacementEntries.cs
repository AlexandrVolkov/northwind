using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 entry paths for the line preview, single-point build and neighbour probe.</summary>
public static class OriginalPlacementEntries
{
    private static uint Read(byte[] m, int address) => ReadUInt32LittleEndian(m.AsSpan(address));
    private static void Write(byte[] m, int address, uint value) => WriteUInt32LittleEndian(m.AsSpan(address), value);

    // 1D6E3. Compare the cursor delta before projecting the endpoint onto one axis.
    public static bool Preview(byte[] m, int template, uint cursorX, uint cursorY,
        OriginalBuilder builder, Func<uint, uint, bool> place)
    {
        static uint Distance(uint a, uint b)
        {
            uint delta = unchecked(a - b);
            return (int)delta < 0 ? unchecked(0u - delta) : delta;
        }
        builder.Toggle = m[0x50d] = 1;
        uint x = Read(m, 0x4f0), y = Read(m, 0x4f4);
        if (m[template + 0x78] != 0)
        {
            if (Distance(cursorX, x) <= Distance(cursorY, y)) Write(m, 0x4f8, x);
            else Write(m, 0x4fc, y);
        }
        while (true)
        {
            Write(m, 0x2841, x);
            Write(m, 0x2845, y);
            // A rectangular footprint can oscillate. Let the host stop before the next step.
            if (!place(x, y)) return false;
            builder.Toggle = m[0x50d];
            var step = builder.Step(m.AsSpan(checked((int)Read(m, 0x2849))), Read(m, 0x2841),
                Read(m, 0x2845), Read(m, 0x4f8), Read(m, 0x4fc));
            m[0x50d] = builder.Toggle;
            if (step.Done) return true;
            x = step.X;
            y = step.Y;
        }
    }

    public readonly record struct Entry(uint Next, uint Data, uint Packed, uint X, uint Y);

    // AFDB. The B030 path consumes EDX directly. B069 has three copies of EAX under X,Y.
    public static Entry Build(byte[] m, int unit, uint relative, uint returnAddress, uint eax)
    {
        uint data = unchecked(relative + returnAddress);
        if ((Read(m, checked((int)Read(m, 0x1c49)) + 0x40) & 8) != 0)
            return new(0xb030, data, 0, 0, 0);
        data += 7;
        Write(m, 0x504, data);
        byte index = m[data], army = m[unit];
        uint packed = (eax & 0xffff0000) | (uint)(army << 8) | index;
        uint template = Read(m, 0x6ce + army*86) + (uint)index*171;
        Write(m, 0x500, template);
        uint x = (uint)(m[unit+0x32]*32 + (m[template+3] & 1)*16);
        uint y = (uint)(m[unit+0x33]*32 + (m[template+4] & 1)*16);
        return new(0xb069, data, packed, x, y);
    }

    // 7B20. Byte deltas wrap independently before unsigned comparisons.
    public static (uint Map, uint Route)? Neighbour(byte[] m, byte direction)
    {
        byte x = unchecked((byte)(m[0x274e]+m[0x19c7+2*direction]));
        byte y = unchecked((byte)(m[0x274f]+m[0x19c8+2*direction]));
        if (x > m[0x2749] || y > m[0x2748]) return null;
        uint offset = (uint)(x + m[0x18de]*y)*4;
        return (Read(m, 0x18ee)+offset, Read(m, 0x2794)+offset);
    }
}
