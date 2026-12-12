using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>Watcom 1CC and 246..37C. Input values come from DOS and the active extender.</summary>
public static class OriginalExtender
{
    public readonly record struct Input(uint Stack, ushort Ds, ushort Es, ushort Gs, ushort Version,
        ushort Signature, byte VersionBl, uint PspSize, uint ControlBlock, uint MemoryBase,
        uint PspAddress, ushort EnvironmentSegment, bool HasDpmiBaseQuery, uint SegmentBase);

    public readonly record struct Result(uint Stack, uint Tail, uint? Resize);

    public static Result Prepare(Span<byte> data, Input input)
    {
        uint stack = input.Stack & ~3u;
        uint tail = 0x81, environment = 0;
        ushort psp = 0x24, selector = 0x2c;
        uint? resize = null;
        ushort mode;
        WriteUInt32LittleEndian(data[0x2af4..], stack);
        WriteUInt32LittleEndian(data[0x2ae0..], stack);
        WriteUInt16LittleEndian(data[0x2b17..], input.Version);
        switch (input.Signature)
        {
            case 0x4458:
                mode = unchecked((byte)(input.VersionBl - 0x30));
                uint size = unchecked(input.PspSize + 0xfffu) & ~0xfffu;
                WriteUInt32LittleEndian(data[0x2ae0..], size);
                resize = size >> 12;
                break;
            case 0x4243:
                WriteUInt32LittleEndian(data[0x2ad4..], input.ControlBlock);
                resize = unchecked(stack - input.MemoryBase);
                psp = selector = input.Ds;
                tail = unchecked(tail + input.PspAddress);
                environment = (uint)input.EnvironmentSegment << 4;
                mode = 9;
                break;
            default:
                mode = 0;
                if (input.HasDpmiBaseQuery)
                {
                    if (input.Gs != 0) WriteUInt16LittleEndian(data[0x2ad8..], input.Gs);
                    mode = (ushort)(input.SegmentBase == 0 ? 1 : 0x101);
                    psp = input.Es;
                    selector = input.EnvironmentSegment;
                }
                break;
        }
        WriteUInt16LittleEndian(data[0x2aec..], psp);
        WriteUInt16LittleEndian(data[0x2b0e..], mode);
        WriteUInt16LittleEndian(data[0x240..], input.Ds);
        WriteUInt32LittleEndian(data[0x2b11..], environment);
        WriteUInt16LittleEndian(data[0x2b15..], selector);
        return new(stack, tail, resize);
    }
}
