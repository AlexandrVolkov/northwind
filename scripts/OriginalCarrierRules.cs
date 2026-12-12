namespace Northwind;

/// <summary>ARMY__02.WRK 986..9A5, the state 0 of the carrier (timber 8FE, ore 9ED via A75): a hit (+17 bit 0) hands over to the return to the worker (9B2); otherwise with the cargo (+31) and +2E = 0 the order +14 = (+14 and 7) or 60h; ZF = (BL = 40h). Verified: tools/verify_carrier_986.py, tests/fixtures/carrier-986.json.</summary>
public static class OriginalCarrierRules
{
    /// <summary>True when the hit branch (9B2) is taken; otherwise the record is changed and <paramref name="zf"/> is the result of CMP BL, 40h.</summary>
    public static bool Step(byte[] record, byte bl, out bool zf)
    {
        zf = false;
        if ((BitConverter.ToUInt16(record, 0x17) & 1) != 0) return true;
        if (record[0x31] != 0 && record[0x2e] == 0) record[0x14] = (byte)((record[0x14] & 7) | 0x60);
        zf = bl == 0x40;
        return false;
    }

    /// <summary>ARMY__02.WRK 9B2..9EC, the return of the timber carrier to the worker: +0E = 0Ah; the worker init 7F5 (AH = 0, BL = +25, EDI = the record) through <paramref name="init"/>; +14 = 58h, +15 = 0; a cargo still carried (+31) is dropped with the effect FS:19 (AL = +0, BL = 1Ah (26h for the ore carrier A9B..ACD, which keeps +14/+15), BH = 1, the point +4/+8). The result is AL = 0, ZF = 1.</summary>
    public static void Return(byte[] record, Action<byte> init, Action<byte, byte, uint, uint>? effect, bool ore = false)
    {
        record[0x0e] = 0x0a;
        init(record[0x25]);
        if (!ore) { record[0x14] = 0x58; record[0x15] = 0; }   // A9B (the ore carrier) keeps +14 and +15
        if (record[0x31] == 0) return;
        record[0x31] = 0;
        effect?.Invoke(record[0], ore ? (byte)0x26 : (byte)0x1a, BitConverter.ToUInt32(record, 4), BitConverter.ToUInt32(record, 8));
    }
}
