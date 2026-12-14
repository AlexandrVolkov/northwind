namespace Northwind;

/// <summary>D453 walks each owner's pool chain from +0E to +09 before D40C grows the population.</summary>
public static class OriginalPopulationPool
{
    private sealed class Territory(byte width, byte height) : IParticipantStatsWorld
    {
        public (ushort Center, ushort Size) FitTerritory(uint center, uint size)
        {
            var (x, y, right, bottom) = OriginalTargetRules.Clip((byte)center, (byte)(center >> 8),
                (byte)size, (byte)(size >> 8), width, height);
            return ((ushort)(x | y << 8), (ushort)(right | bottom << 8));
        }
        public void Notice() => throw new NotSupportedException();
        public void Pulse() => throw new NotSupportedException();
    }

    public static OriginalParticipantStats.Box Recount(byte[][] owners, byte[] pool,
        Func<byte, byte, byte[]> template, byte width, byte height)
    {
        IEnumerable<(byte[], byte[])> Records(int owner)
        {
            var p = owners[owner];
            uint cursor = BitConverter.ToUInt32(p, 14), end = BitConverter.ToUInt32(p, 9);
            if (end > pool.Length || cursor > end) throw new InvalidDataException("Invalid owner chain bounds");
            var header = new byte[0x1a];
            while (cursor != end)
            {
                if (end-cursor < header.Length) throw new InvalidDataException("Truncated object header");
                uint step = BitConverter.ToUInt32(pool, (int)cursor+16);
                if (step < header.Length || step > end-cursor) throw new InvalidDataException("Invalid object stride");
                Array.Copy(pool, (int)cursor, header, 0, header.Length);
                yield return (header, template(header[0], header[14]));
                cursor += step;
            }
        }
        var box = new OriginalParticipantStats.Box();
        OriginalParticipantStats.Recompute(owners, Records, box, new Territory(width, height));
        return box;
    }
}
