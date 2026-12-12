using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 13C56..13DE1. A driver configuration request via simulated INT 66h.</summary>
public static class OriginalSoundEnvironment
{
    public delegate ushort Driver(ReadOnlySpan<byte> registers);

    // LE:3 ACBC. Lookup swaps both cases, including the CP866 pairs above EF.
    public static byte OtherCase(byte c) => c switch
    {
        >= 0x41 and <= 0x5a or >= 0x80 and <= 0x8f => (byte)(c+32),
        >= 0x61 and <= 0x7a or >= 0xa0 and <= 0xaf => (byte)(c-32),
        >= 0x90 and <= 0x9f => (byte)(c+80),
        >= 0xe0 and <= 0xef => (byte)(c-80),
        >= 0xf0 and <= 0xf7 => (byte)(c^1),
        _ => c
    };

    private static int Find(ReadOnlySpan<byte> env, ReadOnlySpan<byte> name)
    {
        if (name.IsEmpty) throw new ArgumentException("Empty sound environment key");
        int cursor = 0, matched = 0;
        while (cursor < env.Length)
        {
            if (matched == name.Length)
            {
                if (env[cursor] == '=') return cursor+1;
                matched = 0;
            }
            byte c = env[cursor++];
            if (c == 0 && (cursor == env.Length || env[cursor] == 0)) break;
            // 13CF3 resumes at the next byte, even in the middle of an entry.
            matched = c == name[matched] || c == OtherCase(name[matched]) ? matched+1 : 0;
        }
        return -1;
    }

    // Return the carry flag, set on missing key or AX=FFFF from the driver.
    public static bool Configure(ReadOnlySpan<byte> env, ReadOnlySpan<byte> name, ushort selector,
        ushort driverAddress, Span<byte> driver, bool interruptsEnabled, Driver call)
    {
        int start = Find(env, name);
        if (start < 0) return true;
        int length = env[start..].IndexOf((byte)0);
        if (length < 0) throw new ArgumentException("Unterminated sound setting");
        length = Math.Min(length, 127);
        env.Slice(start, length).CopyTo(driver[0x3a..]);
        WriteUInt16LittleEndian(driver[0x32..], selector);

        Span<byte> regs = stackalloc byte[50];
        regs.Clear();
        WriteUInt16LittleEndian(regs, unchecked((ushort)(driverAddress+0x3a+length)));
        WriteUInt16LittleEndian(regs[4..], unchecked((ushort)(start+length)));
        WriteUInt16LittleEndian(regs[16..], selector);
        WriteUInt16LittleEndian(regs[20..], driverAddress);
        WriteUInt16LittleEndian(regs[28..], 0x303);
        // PUSHF follows SHR ECX,2 on 50. Result 12 has even parity and carry is set.
        WriteUInt16LittleEndian(regs[32..], (ushort)(interruptsEnabled ? 0x207 : 7));
        return call(regs) == 0xffff;
    }
}
