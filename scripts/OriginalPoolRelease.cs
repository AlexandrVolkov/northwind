namespace Northwind;

/// <summary>98DB..996E. Offset is relative to PoolBase, as returned by A758.</summary>
public static class OriginalPoolRelease
{
    public static void Remove(AllocMemory m, uint offset, Span<byte> statistics)
    {
        var r = m.Pool.AsSpan(checked((int)offset), 0x21);
        int owner = r[3];
        uint cursor = m.Hint[owner], end = m.End[owner];
        uint previous = cursor;
        while (cursor < offset && cursor < end)
        {
            previous = cursor;
            uint step = m.U32(m.PoolBase + cursor + 16);
            if (step == 0 || step > end - cursor) throw new InvalidDataException("Invalid chain");
            cursor += step;
        }
        if (cursor != offset || offset >= end) throw new InvalidDataException("Record outside owner chain");
        uint stride = m.U32(m.PoolBase + offset + 16);
        if (stride == 0 || stride > end - offset) throw new InvalidDataException("Invalid record length");
        uint next = offset + stride;
        uint flags = m.Flags[r[0]][r[14]];
        if ((flags & 8) == 0 || (flags & 0x20) == 0)
        {
            var count = statistics[(owner * 0x1a35 + ((flags & 8) == 0 ? 0x19f9 : 0x19f5))..];
            uint old = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(count);
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(count, unchecked(old + 1));
        }
        if (offset == m.Hint[owner])
        {
            if (next == end) m.End[owner] = m.Hint[owner] = m.First[owner] - m.PoolBase;
            else m.Hint[owner] = next;
        }
        else
        {
            if (next == end) next = m.End[owner] = offset;
            m.Put(m.PoolBase + previous + 16, next - previous);
        }
    }
}
