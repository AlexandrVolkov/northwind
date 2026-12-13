using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 1C3F6. One iteration per frame so the host can keep pumping events.</summary>
public sealed class OriginalMessageLoop
{
    private readonly byte[] memory;
    private readonly uint text, x;

    public OriginalMessageLoop(byte[] memory, uint text, Func<uint, uint> measure)
    {
        this.memory = memory;
        this.text = text;
        x = unchecked(640u - measure(text)) >> 1;
        ClearInput();
    }

    private void ClearInput()
    {
        memory.AsSpan(0x193a, 4).Clear();
        memory[0x194b] = 0;
        memory.AsSpan(0x1c35, 4).Clear();
    }

    /// <returns>True when the caller should close the message.</returns>
    public bool Frame(Action<uint> service, Action<uint, byte> menu, Action<uint, uint, uint> draw)
    {
        menu(0xadbc, 1);
        service(0x3db5);
        service(0x114e8);
        menu(0xadbc, 2);
        draw(text, x, 20);
        service(0x3d67);
        service(0x3df2);
        service(0x3d40);
        menu(0xadbc, 3);
        if (ReadUInt16LittleEndian(memory.AsSpan(0x1c35)) == 0 &&
            ReadUInt32LittleEndian(memory.AsSpan(0x193a)) == 0) return false;
        ClearInput();
        return true;
    }
}
