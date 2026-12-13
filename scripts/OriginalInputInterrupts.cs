using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 40EE and 41C6. The caller models port I/O and the saved vectors.</summary>
public static class OriginalInputInterrupts
{
    public static void Keyboard(Span<byte> memory, Func<byte> readScan, Action<uint, uint> output)
    {
        if (memory[0x1c34] != 0)
        {
            byte scan = readScan();
            ushort key = (ushort)((memory[0x1c41] == 0xe0 ? 0xe000 : 0) | (scan & 0x7f));
            memory[0x1c41] = scan;
            var current = memory[0x1c35..];
            var previous = memory[0x1c39..];
            ushort down = ReadUInt16LittleEndian(current);
            if ((scan & 0x80) == 0)
            {
                if (down != 0 && key != down) WriteUInt16LittleEndian(previous, down);
                WriteUInt16LittleEndian(current, key);
                WriteUInt16LittleEndian(memory[0x1c37..], key);
            }
            else
            {
                if (ReadUInt16LittleEndian(previous) == key) WriteUInt16LittleEndian(previous, 0);
                if (down == key) WriteUInt16LittleEndian(current, 0);
            }
        }
        output(0x20, 0x20);
    }

    // 413F is a separate entry, bypassed by the unconditional jump at 413D.
    public static void DebugExit(ushort ax, Action<uint, uint> output)
    {
        output(0x20, 0x20);
        if (ax != 0) output(1, 0);
    }

    public static void Timer(Span<byte> memory, Action<uint, uint> output)
    {
        byte tick = unchecked((byte)(memory[0x19e4] + 1));
        memory[0x19e4] = tick;
        if ((tick & 3) == 0) output(0x1c42, 0);
        output(0x20, 0x20);
    }

    public static void Restore(ReadOnlySpan<byte> memory, bool timer, Action<uint, uint> output)
    {
        if (timer)
        {
            output(0x43, 0x3c);
            output(0x40, 0xff);
            output(0x40, 0xff);
        }
        output(timer ? 0x2508u : 0x2509u, ReadUInt32LittleEndian(memory[(timer ? 0x1c42 : 0x1c3b)..]));
    }
}
