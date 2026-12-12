using System.Buffers.Binary;
namespace Northwind;

/// <summary>LE:1 32BB and 32DB. Bind FEC6 to OriginalCampaignSlot.Write and 3C61 to Fade.</summary>
public static class OriginalScreenExit
{
    public static int Exit(bool returnToMenu, byte[] ds, ISaveDos dos,
        Action<int, byte> call, Action<uint> free)
    {
        call(0x3c61, 0);
        call(returnToMenu ? 0xfec6 : 0x14201, 0);
        call(returnToMenu ? 0x14201 : 0xfec6, 0);
        call(0x371b, 0);

        // 37A8 clears the DPMI handle before invoking INT 31h 0502.
        var handle = ds.AsSpan(0x6a6, 4);
        uint block = BinaryPrimitives.ReadUInt32LittleEndian(handle);
        handle.Clear();
        if (block != 0) free(block);

        // 15450 does not branch on carry, even when open fails.
        var r = new DosRegs { Eax = 0x3d02, Edx = 0x288 };
        dos.Int21(r, ds);
        r.Ebx = r.Eax;
        r.Eax = 0x4000;
        r.Ecx = 63;
        r.Edx = 0x908d;
        dos.Int21(r, ds);
        r.Eax = 0x3e00;
        dos.Int21(r, ds);
        if (returnToMenu) call(0x11460, 0);
        return 0;
    }

    /// <summary>3C61 and 3C39. Present consumes one six-bit DAC frame synchronously.
    /// Resolve the replacement palette after the 14CFA callback, as the original does.</summary>
    public static void Fade(Span<byte> dac, ReadOnlySpan<byte> ds,
        Action<ReadOnlySpan<byte>> present, Action reset)
    {
        dac = dac[..768];
        for (int frame = 0; frame < 64; frame++)
        {
            for (int i = 0; i < dac.Length; i++)
                if (dac[i] != 0) dac[i]--;
            present(dac);
        }
        reset();
        int source = BinaryPrimitives.ReadInt32LittleEndian(ds[0x686..]);
        for (int i = 0; i < dac.Length; i++) dac[i] = (byte)(ds[source+i] >> 2);
        present(dac);
    }
}
