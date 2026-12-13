using System;
using System.IO;
using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 114B7 and 11658. Start with an empty destination. Each changed
/// sample writes the previous duration followed by the NEW buttons, X and Y.
/// Closing does not flush a final duration. The caller owns the stream.</summary>
public sealed class OriginalDemoRecorder(Stream destination)
{
    private byte _duration;
    private ushort _buttons = ushort.MaxValue, _x, _y;

    // 11506 compares two byte counters, including wraparound.
    public static bool Ready(byte now, byte last) => unchecked((byte)(now - last)) >= 3;

    public void Tick(ushort buttons, ushort x, ushort y)
    {
        if (buttons == _buttons && x == _x && y == _y && _duration < 255)
        {
            _duration++;
            return;
        }

        Span<byte> record = stackalloc byte[7];
        record[0] = _duration;
        WriteUInt16LittleEndian(record[1..], buttons);
        WriteUInt16LittleEndian(record[3..], x);
        WriteUInt16LittleEndian(record[5..], y);
        destination.Write(record);
        (_duration, _buttons, _x, _y) = (1, buttons, x, y);
    }
}
