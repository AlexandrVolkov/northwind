namespace Northwind;

/// <summary>LE:1 194B2 and 19518. Each frame is the 256-entry VGA DAC in RGB6.</summary>
public static class OriginalPaletteCycles
{
    public delegate void Present(ReadOnlySpan<byte> rgb6);

    public static void FadeOut(Span<byte> dac, Present present, Action<uint> service)
    {
        dac = dac[..768];
        for (int frame = 0; frame < 64; frame++)
        {
            for (int j = 0; j < dac.Length; j++)
                if (dac[j] != 0) dac[j]--;
            present(dac);
        }
        service(0x14cfa);
        service(0x3c39);
    }

    public static void FadeIn(ReadOnlySpan<byte> rgb8, Span<byte> dac, ref byte level,
        Present present, Action<uint> service)
    {
        level = 63;
        dac = dac[..768];
        dac.Clear();
        present(dac);
        service(0x3df2);
        for (int frame = 0; frame < 64; frame++)
        {
            for (int j = 0; j < dac.Length; j++)
                dac[j] = (byte)Math.Max(0, (rgb8[j] >> 2) - level);
            present(dac);
            level = unchecked((byte)(level - 1));
        }
        service(0x3c39);
    }
}
