namespace Northwind;

/// <summary>ARMY__02.WRK. Entry points shared by the building and unit dispatchers.</summary>
public static class OriginalWrkWorker
{
    // 5B3. The first call may destroy both coordinates. Only ask about iron if gold is absent.
    public static bool NoDeposit(BuildingRegs g, Action<int, BuildingRegs> service)
    {
        var (x, y) = (g.Ecx, g.Edx);
        g.Eax = (g.Eax & 0xffff0000) | 0x101;
        service(0x59, g);
        (g.Ecx, g.Edx) = (x, y);
        if (g.Eax != 0) return false;
        g.Eax = 0x102;
        service(0x59, g);
        return g.Eax == 0;
    }

    // 5D6. Compare after both shifts (including dword overflow). The first deposit wins ties.
    public static void RegisterMine(byte[] r, BuildingRegs g, Action<int, BuildingRegs> service)
    {
        if ((r[0x14] & 0x80) == 0) return;
        r[0x14] &= 0x7f;
        service(0x1d, g);
        r[0x23] = 1;
        for (uint kind = 1; kind <= 2; kind++)
        {
            g.Ecx = BitConverter.ToUInt32(r, 4);
            g.Edx = BitConverter.ToUInt32(r, 8);
            g.Eax = (g.Eax & 0xffff0000) | 0x100 | kind;
            service(0x59, g);
            g.Eax <<= 11;
            if (kind == 2 && BitConverter.ToUInt32(r, 0x24) >= g.Eax) return;
            r[0x23] = (byte)kind;
            BitConverter.TryWriteBytes(r.AsSpan(0x24), g.Eax);
        }
    }

    // 777 and 79D. A signed comparison gates an unsigned saturating subtraction.
    public static void FarmCounter(byte[] r, byte[] participant, byte[] template, bool remove)
    {
        if (remove && (sbyte)r[0x1a] <= (sbyte)template[0x46]) return;
        uint have = BitConverter.ToUInt32(participant, 0x2c);
        uint cost = BitConverter.ToUInt32(template, 0x78);
        uint result = remove ? have - Math.Min(have, cost) : unchecked(have + cost);
        BitConverter.TryWriteBytes(participant.AsSpan(0x2c), result);
    }

    // 986 / A75. Includes the call back into 7F5 and FS:19 on the hit path.
    public static bool CarrierStep(IUnitScriptWorld world, byte[] r, byte bl, bool ore)
    {
        if (!OriginalCarrierRules.Step(r, bl, out bool zf)) return zf;
        Return(world, r, ore);
        return true;
    }

    public static void Return(IUnitScriptWorld world, byte[] r, bool ore) =>
        OriginalCarrierRules.Return(r, bl => OriginalUnitScript.Worker2(world, r, 0, bl, 0),
            (army, kind, x, y) => world.Effect(army, kind, 1, x, y), ore);
}
