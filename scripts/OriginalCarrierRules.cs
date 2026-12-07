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
}
