using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>11EFF AH=3 and callbacks 12814, 127E9 and 12880. The caller owns the widget queue
/// and provides 677F (clear the viewport). Other mission callbacks remain with the caller.</summary>
public sealed class OriginalManuscriptWindow
{
    private const int Queue = 0x7f2, End = 0xdce, Size = 30;
    private readonly byte[] ds, controller, page;
    private readonly Action clear;
    private readonly (byte Key, byte Mask)[] items;

    public OriginalManuscriptWindow(byte[] dataSegment, Action clearViewport)
    {
        ds = dataSegment;
        clear = clearViewport;
        using var data = GameData.Read<JsonDocument>("res://data/manuscript_widgets.json");
        var root = data.RootElement;
        controller = Convert.FromHexString(root.GetProperty("controller").GetString()!);
        page = Convert.FromHexString(root.GetProperty("page").GetString()!);
        items = root.GetProperty("items").EnumerateArray().Select(a => (a[0].GetByte(), a[1].GetByte())).ToArray();
    }

    private int Tail
    {
        get => ReadInt32LittleEndian(ds.AsSpan(End));
        set => WriteInt32LittleEndian(ds.AsSpan(End), value);
    }

    private int Find()
    {
        for (int p = Queue; p < Tail; p += Size)
            if (ds[p+1] == 0x31 && ReadInt32LittleEndian(ds.AsSpan(p+12)) == 0x12880) return p;
        return -1;
    }

    public bool Active => Find() >= 0;

    private void Remove(byte key)
    {
        if (ds[0] == key) ds[0] = ds[1] = 0;
        int dest = Queue;
        for (int p = Queue; p < Tail; p += Size)
            if (ds[p+1] != key)
            {
                if (dest != p) Array.Copy(ds, p, ds, dest, Size);
                dest += Size;
            }
        Tail = dest;
        ds[0xdd3] = 0;
    }

    private void Hide(bool hidden)
    {
        for (int p = Queue; p < Tail; p += Size)
            if (ds[p+1] is 0x2d or >= 0x14 and <= 0x17)
                ds[p] = hidden ? (byte)(ds[p] | 64) : (byte)(ds[p] & ~64);
    }

    public bool Open(byte item)
    {
        if (item is not (4 or >= 24 and <= 30) || Active) return false;
        var (key, mask) = items[item == 4 ? 0 : item-23];
        if (Tail < Queue || Tail > End || (Tail-Queue)%Size != 0) throw new InvalidDataException("Invalid widget queue");
        // Avoid a partial group. 12880 always walks exactly four widgets per selected bit.
        int needed = Size*(1+4*System.Numerics.BitOperations.PopCount((uint)mask));
        for (int p = Queue; p < Tail; p += Size) if (ds[p+1] == key) needed -= Size;
        if (Tail+needed > End) return false;
        Remove(key);
        int start = Tail;
        controller.AsSpan(9).CopyTo(ds.AsSpan(start));
        Tail += Size;
        ds[0xdd3] = controller[8];
        int y = 0;
        for (int bit = 0; bit < 3; bit++)
        {
            if ((mask & (1 << bit)) == 0) continue;
            ds[start+0x1a]++;
            page.AsSpan(9).CopyTo(ds.AsSpan(Tail));
            for (int j = 0; j < 4; j++)
            {
                int p = Tail;
                WriteInt32LittleEndian(ds.AsSpan(p+8), y+240*(j/2));
                var sprite = ds.AsSpan(p+0x15);
                WriteUInt16LittleEndian(sprite, (ushort)(ReadUInt16LittleEndian(sprite)+388+4*bit));
                Tail += Size;
            }
            y += bit == 1 ? 421 : 383;
        }
        Hide(true);
        clear();
        ds[0] = 0x31; ds[1] = 0; ds[0x19c2] = 0; ds[2] = 9; ds[0x12] = 7;
        return true;
    }

    /// <summary>Run once at E559, after input polling. The lower bound is inclusive in 128B7.</summary>
    public void Pass(ushort key, byte release, byte flags, uint mouseY)
    {
        int start = Find();
        if (start < 0) return;
        if (key == 1 || (release & 2) != 0)
        {
            Remove(0x31);
            Hide(false);
            ds.AsSpan(0x33c, 0x310).Fill(0xff);
            ds[0x19c2] = 1; ds[2] = ds[3] = ds[0x12] = 0;
            if (ds[0x1c89] != 0) ds[0x1a1b] = 0;
            return;
        }
        if ((flags & 2) == 0) return;
        int count = ds[start+0x1a];
        if (count == 0) return;
        int y = ReadInt32LittleEndian(ds.AsSpan(start+0x26));
        int dy = y >= -480*(count-1) && mouseY >= 410 ? -10 : y <= -10 && mouseY <= 70 ? 10 : 0;
        if (dy == 0) return;
        for (int j = 1; j <= count*4; j++)
        {
            int p = start+j*Size;
            var position = ds.AsSpan(p+8);
            WriteInt32LittleEndian(position, ReadInt32LittleEndian(position)+dy);
            ds[p] |= 128;
        }
        clear();
    }
}
