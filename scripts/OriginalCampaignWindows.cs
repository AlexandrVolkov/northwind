using System.Buffers.Binary;

namespace Northwind;

/// <summary>LE:1 1A8D1, 1A901 and 1AA12. The host supplies fonts and drawing.</summary>
public static class OriginalCampaignWindows
{
    public readonly record struct Input(uint X, uint Y, bool Press, bool Right);
    public readonly record struct Call(int Service, int X, int Y, int Width, int Height, uint Value);
    public interface IDisplay
    {
        void Emit(Call call);
        int Measure(uint text);
        int Text(uint text, int x, int y);
    }

    public static void Handle(Span<byte> record, uint address, byte mode, Input mouse,
        ref uint selected, ref byte color, IDisplay display)
    {
        int handler = (int)Read(record, 0x14);
        bool flag = handler == OriginalCampaignMarks.Settlement;
        bool link = handler == OriginalCampaignMarks.Link;
        if (!flag && !link && handler != OriginalCampaignMarks.Leader)
            throw new ArgumentException("Unknown map handler");
        ref byte state = ref record[0x21];
        if (mode == 0 && !link) state &= 0x80;
        if (mode is not (1 or 2) || (link && mode != 2)) return;

        int x = (int)Read(record, 0), y = (int)Read(record, 4);
        int w = (int)Read(record, 8), h = flag ? w : (int)Read(record, 12);
        int left = x - (w >>> 1), top = y - (h >>> 1);
        bool open = (state & 1) != 0, large = !flag || (state & 128) != 0;
        int height = large ? 200 : 150;
        if (mode == 2)
        {
            display.Emit(new(0x186c6, left, top, w, h, Read(record, 16)));
            if (link) return;
            color = 0xf9;
            display.Emit(new(0x1b2e5, x - 5, y + 12, 0, 0, Read(record, flag ? 24 : 28)));
            if (!open) return;
            if (!flag) display.Emit(new(0x1ae0c, 0, 0, 0, 0, address));
            else DrawSettlement(record, x - 8, y - 8, large, display);
            return;
        }
        if (!open)
        {
            if (mouse.Press && Inside(mouse, left, top, w, h))
            {
                state |= 1;
                selected = address;
            }
            return;
        }
        var (px, py) = Place(flag ? left : x - 8, flag ? top : y - 8, height);
        if (Inside(mouse, px, py, 250, height) && !mouse.Right) return;
        state &= 0x80;
        selected = 0;
        display.Emit(new(0x186f7, px, py, 250, height, 0));
    }

    static uint Read(ReadOnlySpan<byte> r, int offset) => BinaryPrimitives.ReadUInt32LittleEndian(r[offset..]);

    static bool Inside(Input m, int x, int y, int w, int h) =>
        m.X > (uint)x && m.Y > (uint)y && m.X < (uint)(x + w) && m.Y < (uint)(y + h);

    static (int, int) Place(int x, int y, int h) =>
        (Math.Clamp(x - 125, 0, 390), Math.Clamp(y - h / 2, 0, 480 - h));

    static void DrawSettlement(ReadOnlySpan<byte> record, int anchorX, int anchorY, bool large, IDisplay d)
    {
        int height = large ? 200 : 150;
        var (x, y) = Place(anchorX, anchorY, height);
        void Sprite(uint id, int dx, int dy, int w, int h) =>
            d.Emit(new(0x1e098, x + dx, y + dy, w, h, id));
        void Number(uint value, int dx, int dy) => d.Emit(new(0x1b301, x + dx, y + dy, 0, 0, value));
        Sprite(large ? 51u : 50u, 0, 0, 250, height);
        uint name = Read(record, 24), note = Read(record, 28);
        d.Text(name, x + ((250 - d.Measure(name)) >>> 1), y + 5);
        Sprite(195u + record[32], 162, large ? 64 : 40, 64, 70);
        d.Text(note, x + 194 - (d.Measure(note) >>> 1), y + (large ? 139 : 115));
        int row = large ? 40 : 37;
        Number(Read(record, 34), 16 + d.Text(0xc953, x + 16, y + row), row);
        Number(record[38], 16 + d.Text(0xc960, x + 16, y + row + 16), row + 16);
        if (!large) return;
        Sprite(0x137, 16, 112, 32, 16);
        Number(Read(record, 47), 50, 116);
        Sprite(0x139, 16, 132, 32, 16);
        Number(Read(record, 43), 50, 136);
        Sprite(0x138, 16, 152, 32, 16);
        Number(Read(record, 39), 50, 156);
    }
}
