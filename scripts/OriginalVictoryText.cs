using System;
using System.Buffers.Binary;
using System.Globalization;
using System.Text;
namespace Northwind;

/// <summary>The statistics texts of the victory screen (LE:1 1CCCD..1CE99), verified in Unicorn with its callees 1D0F4, 1D108, 1D11E and 13B49/13BD8 (tools/verify_victory_text.py,
/// tests/fixtures/victory-text.json). ESI = [B1C0] + 22h, the totals of the summary record (<see cref="OriginalCampaignTotals"/>, C39). Each buffer is cleared at its first byte, then gets a
/// label (DS:EC8F.., ends with 0), the number as a signed decimal without leading zeros (13B49, BH = 3, BL = 10; digits DS:6A76), the string at EC8D (FFh 0) and FFh over the final 0.
/// Nothing is written when [B1C0] is 0.</summary>
public static class OriginalVictoryText
{
    /// <summary>DS:EC8D..ECFC.</summary>
    private static readonly byte[] Labels = Convert.FromHexString("ff0087aeabaee2a02020008ba5e1a020202020008ca5e2a0ababa020008beea4a820008faee1e2e0aea9aaa8200093ada8e7e2aea6a5adae20afaee1a5aba5ada8a920a2a0e0a2a0e0aea2200093ada8e7e2aea6a5adae20ada0e6a8a920008faeaaaee0a5adae20ada0e6a8a92000");
    private const int LabelsAt = 0xec8d;

    /// <summary>(buffer, label, field of the totals, byte field) in the order of 1CCCD.</summary>
    public static readonly (int Buffer, int Label, int Field, bool Byte)[] Lines =
    [
        (0xe25e, 0xec8f, 0x00, false),   // Золота
        (0xe36a, 0xec98, 0x08, false),   // Леса
        (0xe46a, 0xeca1, 0x04, false),   // Металла
        (0xe576, 0xecaa, 0x0c, false),   // Люди (own losses)
        (0xe676, 0xecb0, 0x10, false),   // Постройки
        (0xe783, 0xecaa, 0x16, false),   // Люди (losses of the enemy)
        (0xe88d, 0xecb0, 0x1a, false),   // Постройки
        (0xeb8d, 0xecec, 0x1e, false),   // Покорено наций
        (0xea8d, 0xecbb, 0x15, true),    // Уничтожено поселений варваров
        (0xe98d, 0xecda, 0x14, true),    // Уничтожено наций
    ];

    /// <summary>1CCCD over the data memory: the totals at <paramref name="mark"/> + 22h ([B1C0] = <paramref name="mark"/>).</summary>
    public static void Fill(byte[] ds, int mark)
    {
        if (mark == 0) return;
        foreach (var (buffer, label, field, isByte) in Lines)
        {
            int at = mark + 0x22 + field;
            int number = isByte ? ds[at] : BinaryPrimitives.ReadInt32LittleEndian(ds.AsSpan(at));
            ds[buffer] = 0;
            int end = Append(ds, buffer, Labels.AsSpan(label - LabelsAt));
            foreach (char c in number.ToString(CultureInfo.InvariantCulture)) ds[end++] = (byte)c;   // 13B49 writes no 0; 1D11E puts it after the digits
            ds[end] = 0;
            end = Append(ds, buffer, Labels.AsSpan(0));   // EC8D: FFh, 0
            ds[end] = 0xff;
        }
    }

    /// <summary>1D108: the string (to its 0, which is copied) at the end (the first 0, 1D0F4) of the buffer; returns the position of the copied 0.</summary>
    private static int Append(byte[] ds, int buffer, ReadOnlySpan<byte> text)
    {
        int end = Array.IndexOf(ds, (byte)0, buffer);
        int n = text.IndexOf((byte)0);
        text[..n].CopyTo(ds.AsSpan(end)); ds[end + n] = 0;
        return end + n;
    }

    /// <summary>The ten texts for the summary totals (0x22 bytes from +22h), up to their first FFh, as the screen shows them.</summary>
    public static string[] Texts(ReadOnlySpan<byte> totals)
    {
        var ds = new byte[0x10000]; const int mark = 0xf800;
        totals.CopyTo(ds.AsSpan(mark + 0x22));
        Fill(ds, mark);
        Encoding.RegisterProvider(CodePagesEncodingProvider.Instance); var cp866 = Encoding.GetEncoding(866);
        var texts = new string[Lines.Length];
        for (int i = 0; i < Lines.Length; i++)
        {
            var span = ds.AsSpan(Lines[i].Buffer); texts[i] = cp866.GetString(span[..span.IndexOf((byte)0xff)]);
        }
        return texts;
    }
}
