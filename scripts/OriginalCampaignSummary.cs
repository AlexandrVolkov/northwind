using System.Buffers.Binary;
using static Northwind.OriginalCampaignWindows;

namespace Northwind;

/// <summary>LE:1 1AE0C. Pass the 58h-byte mark identified by the 1AE0C display command.</summary>
public static class OriginalCampaignSummary
{
    private static uint Read(ReadOnlySpan<byte> mark, int offset) =>
        BinaryPrimitives.ReadUInt32LittleEndian(mark[offset..]);

    public static void Draw(ReadOnlySpan<byte> mark, IDisplay display)
    {
        int x = Math.Clamp((int)Read(mark, 0) - 8 - 125, 0, 390);
        int y = Math.Clamp((int)Read(mark, 4) - 8 - 100, 0, 280);
        uint name = Read(mark, 0x1c);
        void Number(uint value, int dx, int dy) =>
            display.Emit(new(0x1b301, x+dx, y+dy, 0, 0, value));
        void Row(uint label, uint value, int dy)
        {
            int width = display.Text(label, x+96, y+dy);
            Number(value, 96+width+10, dy);
        }
        void Resource(uint icon, uint value, int dy)
        {
            display.Emit(new(0x19465, x+16, y+dy, 32, 16, icon));
            Number(value, 50, dy+4);
        }

        display.Emit(new(0x1e098, x, y, 250, 200, 51));
        display.Text(name, x+((250-display.Measure(name)) >>> 1), y+5);
        display.Emit(new(0x1e098, x+16, y+16, 64, 70, 195u+mark[0x20]));
        display.Text(name, x+48-(display.Measure(name) >>> 1), y+91);

        display.Text(0xc96d, x+96, y+30);
        Row(0xc953, Read(mark, 0x2e), 40);
        Row(0xc960, Read(mark, 0x32), 50);
        display.Text(0xc979, x+96, y+65);
        Row(0xc953, Read(mark, 0x38), 75);
        Row(0xc960, Read(mark, 0x3c), 85);
        display.Text(0xc98d, x+96, y+100);
        Row(0xc998, mark[0x36], 110);
        Row(0xc99e, mark[0x37], 120);
        Row(0xc9b3, Read(mark, 0x40), 135);

        display.Text(0xc986, x+32, y+100);
        Resource(0x137, Read(mark, 0x22), 112);
        Resource(0x139, Read(mark, 0x2a), 132);
        Resource(0x138, Read(mark, 0x26), 152);
    }
}
