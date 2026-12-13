using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

public static class OriginalVictoryServices
{
    public const int ScreenBytes = 640 * 480;

    // 1CECD..1CF00. A short second read leaves the untouched tail of the header in DS.
    public static bool ReadGrid(byte[] ds, ISaveDos dos)
    {
        var slot = new OriginalSaveContainer(ds, dos);
        slot.Find(OriginalCampaignSlot.Key);
        if (slot.Cf) return false;
        slot.Read(0x19, 0x1cc5);
        slot.Read(0x200, 0x1cc5);
        slot.Finish();
        return true;
    }

    // 1CCA6: REP MOVSD, forward, including the original behaviour on overlapping buffers.
    public static void SaveBackground(Span<byte> memory)
    {
        int source = checked((int)ReadUInt32LittleEndian(memory[0x68e..]));
        int dest = checked((int)ReadUInt32LittleEndian(memory[0xa06f..]));
        var pixels = memory.Slice(source, ScreenBytes);
        var background = memory.Slice(dest, ScreenBytes);
        if (dest <= source || dest - source >= ScreenBytes)
        {
            pixels.CopyTo(background);
            return;
        }
        for (int i = 0; i < ScreenBytes; i += 4)
            WriteUInt32LittleEndian(background[i..], ReadUInt32LittleEndian(pixels[i..]));
    }

    // 18E05. The two overlapping dword stores at 1965 and 1967 clear six bytes.
    public static void ResetCursor(Span<byte> ds)
    {
        WriteUInt32LittleEndian(ds[0x1932..], 320);
        WriteUInt32LittleEndian(ds[0x1936..], 240);
        WriteUInt32LittleEndian(ds[0x194d..], 320);
        WriteUInt32LittleEndian(ds[0x1951..], 240);
        ds.Slice(0x1965, 6).Clear();
        ds.Slice(0x193a, 4).Clear();
        ds[0x194b] = 0;
        WriteUInt16LittleEndian(ds[0x1946..], 45);
        WriteUInt16LittleEndian(ds[0x1948..], 59);
    }
}
