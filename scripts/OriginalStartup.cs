using System.Buffers.Binary;

namespace Northwind;

/// <summary>Watcom LE:1 37D..450, after the DOS extender supplied the selectors.</summary>
public static class OriginalStartup
{
    public static void Initialize(Span<byte> data, ReadOnlySpan<byte> tail,
        ReadOnlySpan<byte> environment, uint stack)
    {
        // The PSP supplies the tail length separately. SCASB tests only ASCII space.
        tail = tail.TrimStart((byte)0x20);
        ushort no87 = 0;
        while (true)
        {
            int end = environment.IndexOf((byte)0);
            if (end < 0 || end + 1 >= environment.Length)
                throw new ArgumentException("Incomplete DOS environment");
            if (end >= 5 && (BinaryPrimitives.ReadUInt32LittleEndian(environment) | 0x20202020u)
                == 0x37386f6eu && environment[4] == '=')
                no87++;
            environment = environment[(end+1)..];
            if (environment[0] == 0) break;
        }
        // Skip the second NUL and the DOS word preceding the executable path.
        if (environment.Length < 4 || environment[3..].IndexOf((byte)0) < 0)
            throw new ArgumentException("Missing DOS executable path");
        var path = environment[3..];
        path = path[..(path.IndexOf((byte)0)+1)];

        const int command = 0x2e00;
        int program = command + tail.Length + 1;
        int next = program + path.Length;
        if (data.Length < next) throw new ArgumentException("Startup data buffer too small");
        tail.CopyTo(data[command..]);
        data[program-1] = 0;
        path.CopyTo(data[program..]);
        BinaryPrimitives.WriteUInt16LittleEndian(data[0x2b0c..], no87);
        BinaryPrimitives.WriteUInt32LittleEndian(data[0x2af0..], (uint)next);
        BinaryPrimitives.WriteUInt32LittleEndian(data[0x2adc..], stack);
        data[0x2de0..command].Clear();
        BinaryPrimitives.WriteInt32LittleEndian(data[0x2ae4..], command);
        BinaryPrimitives.WriteInt32LittleEndian(data[0x2ae8..], program);
    }
}
