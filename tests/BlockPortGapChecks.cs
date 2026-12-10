using Northwind;

public partial class TestRunner
{
    /// <summary>The gaps of LE:1 translated one by one by tools/xlate_gaps.py (each with its own stubs).</summary>
    private void BlockPortGapChecks()
    {
        X86RuntimeEdgeChecks();
        BlockPortCheck("GB39", "res://tests/fixtures/block-gb39.json", OriginalBlockGB39.Run, OriginalBlockGB39.Addresses);
        BlockPortCheck("G135C", "res://tests/fixtures/block-g135c.json", OriginalBlockG135C.Run, OriginalBlockG135C.Addresses);
        BlockPortCheck("G17DE", "res://tests/fixtures/block-g17de.json", OriginalBlockG17DE.Run, OriginalBlockG17DE.Addresses);
        BlockPortCheck("G18E8", "res://tests/fixtures/block-g18e8.json", OriginalBlockG18E8.Run, OriginalBlockG18E8.Addresses);
        BlockPortCheck("G20B8", "res://tests/fixtures/block-g20b8.json", OriginalBlockG20B8.Run, OriginalBlockG20B8.Addresses);
        BlockPortCheck("G40C4", "res://tests/fixtures/block-g40c4.json", OriginalBlockG40C4.Run, OriginalBlockG40C4.Addresses);
        BlockPortCheck("G59C8", "res://tests/fixtures/block-g59c8.json", OriginalBlockG59C8.Run, OriginalBlockG59C8.Addresses);
        BlockPortCheck("G6B14", "res://tests/fixtures/block-g6b14.json", OriginalBlockG6B14.Run, OriginalBlockG6B14.Addresses);
        BlockPortCheck("G73F5", "res://tests/fixtures/block-g73f5.json", OriginalBlockG73F5.Run, OriginalBlockG73F5.Addresses);
        BlockPortCheck("G7A36", "res://tests/fixtures/block-g7a36.json", OriginalBlockG7A36.Run, OriginalBlockG7A36.Addresses);
        BlockPortCheck("GC7AB", "res://tests/fixtures/block-gc7ab.json", OriginalBlockGC7AB.Run, OriginalBlockGC7AB.Addresses);
        BlockPortCheck("GEE38", "res://tests/fixtures/block-gee38.json", OriginalBlockGEE38.Run, OriginalBlockGEE38.Addresses);
        BlockPortCheck("G10005", "res://tests/fixtures/block-g10005.json", OriginalBlockG10005.Run, OriginalBlockG10005.Addresses);
        BlockPortCheck("G112C3", "res://tests/fixtures/block-g112c3.json", OriginalBlockG112C3.Run, OriginalBlockG112C3.Addresses);
        BlockPortCheck("G123D3", "res://tests/fixtures/block-g123d3.json", OriginalBlockG123D3.Run, OriginalBlockG123D3.Addresses);
        BlockPortCheck("G132E4", "res://tests/fixtures/block-g132e4.json", OriginalBlockG132E4.Run, OriginalBlockG132E4.Addresses);
        BlockPortCheck("G1350B", "res://tests/fixtures/block-g1350b.json", OriginalBlockG1350B.Run, OriginalBlockG1350B.Addresses);
        BlockPortCheck("G139B9", "res://tests/fixtures/block-g139b9.json", OriginalBlockG139B9.Run, OriginalBlockG139B9.Addresses);
        BlockPortCheck("G13B38", "res://tests/fixtures/block-g13b38.json", OriginalBlockG13B38.Run, OriginalBlockG13B38.Addresses);
        BlockPortCheck("G13BD8", "res://tests/fixtures/block-g13bd8.json", OriginalBlockG13BD8.Run, OriginalBlockG13BD8.Addresses);
        BlockPortCheck("G13E7D", "res://tests/fixtures/block-g13e7d.json", OriginalBlockG13E7D.Run, OriginalBlockG13E7D.Addresses);
        BlockPortCheck("G140FB", "res://tests/fixtures/block-g140fb.json", OriginalBlockG140FB.Run, OriginalBlockG140FB.Addresses);
        BlockPortCheck("G141B5", "res://tests/fixtures/block-g141b5.json", OriginalBlockG141B5.Run, OriginalBlockG141B5.Addresses);
        BlockPortCheck("G14449", "res://tests/fixtures/block-g14449.json", OriginalBlockG14449.Run, OriginalBlockG14449.Addresses);
        BlockPortCheck("G144B9", "res://tests/fixtures/block-g144b9.json", OriginalBlockG144B9.Run, OriginalBlockG144B9.Addresses);
        BlockPortCheck("G1457A", "res://tests/fixtures/block-g1457a.json", OriginalBlockG1457A.Run, OriginalBlockG1457A.Addresses);
        BlockPortCheck("G14806", "res://tests/fixtures/block-g14806.json", OriginalBlockG14806.Run, OriginalBlockG14806.Addresses);
        BlockPortCheck("G14CB5", "res://tests/fixtures/block-g14cb5.json", OriginalBlockG14CB5.Run, OriginalBlockG14CB5.Addresses);
        BlockPortCheck("G14D74", "res://tests/fixtures/block-g14d74.json", OriginalBlockG14D74.Run, OriginalBlockG14D74.Addresses);
        BlockPortCheck("G14E49", "res://tests/fixtures/block-g14e49.json", OriginalBlockG14E49.Run, OriginalBlockG14E49.Addresses);
        BlockPortCheck("G15194", "res://tests/fixtures/block-g15194.json", OriginalBlockG15194.Run, OriginalBlockG15194.Addresses);
        BlockPortCheck("G151D3", "res://tests/fixtures/block-g151d3.json", OriginalBlockG151D3.Run, OriginalBlockG151D3.Addresses);
        BlockPortCheck("G15269", "res://tests/fixtures/block-g15269.json", OriginalBlockG15269.Run, OriginalBlockG15269.Addresses);
        BlockPortCheck("G15450", "res://tests/fixtures/block-g15450.json", OriginalBlockG15450.Run, OriginalBlockG15450.Addresses);
        BlockPortCheck("G1583F", "res://tests/fixtures/block-g1583f.json", OriginalBlockG1583F.Run, OriginalBlockG1583F.Addresses);
        BlockPortCheck("G16071", "res://tests/fixtures/block-g16071.json", OriginalBlockG16071.Run, OriginalBlockG16071.Addresses);
        BlockPortCheck("G16570", "res://tests/fixtures/block-g16570.json", OriginalBlockG16570.Run, OriginalBlockG16570.Addresses);
        BlockPortCheck("G176BE", "res://tests/fixtures/block-g176be.json", OriginalBlockG176BE.Run, OriginalBlockG176BE.Addresses);
        BlockPortCheck("G18B2C", "res://tests/fixtures/block-g18b2c.json", OriginalBlockG18B2C.Run, OriginalBlockG18B2C.Addresses);
        BlockPortCheck("G18CE5", "res://tests/fixtures/block-g18ce5.json", OriginalBlockG18CE5.Run, OriginalBlockG18CE5.Addresses);
        BlockPortCheck("G18EF5", "res://tests/fixtures/block-g18ef5.json", OriginalBlockG18EF5.Run, OriginalBlockG18EF5.Addresses);
        BlockPortCheck("G19279", "res://tests/fixtures/block-g19279.json", OriginalBlockG19279.Run, OriginalBlockG19279.Addresses);
        BlockPortCheck("G19425", "res://tests/fixtures/block-g19425.json", OriginalBlockG19425.Run, OriginalBlockG19425.Addresses);
        BlockPortCheck("G19465", "res://tests/fixtures/block-g19465.json", OriginalBlockG19465.Run, OriginalBlockG19465.Addresses);
        BlockPortCheck("G19983", "res://tests/fixtures/block-g19983.json", OriginalBlockG19983.Run, OriginalBlockG19983.Addresses);
        BlockPortCheck("G19AC4", "res://tests/fixtures/block-g19ac4.json", OriginalBlockG19AC4.Run, OriginalBlockG19AC4.Addresses);
        BlockPortCheck("G1A0C2", "res://tests/fixtures/block-g1a0c2.json", OriginalBlockG1A0C2.Run, OriginalBlockG1A0C2.Addresses);
        BlockPortCheck("G1A0F2", "res://tests/fixtures/block-g1a0f2.json", OriginalBlockG1A0F2.Run, OriginalBlockG1A0F2.Addresses);
        BlockPortCheck("G1A553", "res://tests/fixtures/block-g1a553.json", OriginalBlockG1A553.Run, OriginalBlockG1A553.Addresses);
        BlockPortCheck("G1AB2A", "res://tests/fixtures/block-g1ab2a.json", OriginalBlockG1AB2A.Run, OriginalBlockG1AB2A.Addresses);
        BlockPortCheck("G1B092", "res://tests/fixtures/block-g1b092.json", OriginalBlockG1B092.Run, OriginalBlockG1B092.Addresses);
        BlockPortCheck("G1B273", "res://tests/fixtures/block-g1b273.json", OriginalBlockG1B273.Run, OriginalBlockG1B273.Addresses);
        BlockPortCheck("G1B3E6", "res://tests/fixtures/block-g1b3e6.json", OriginalBlockG1B3E6.Run, OriginalBlockG1B3E6.Addresses);
        BlockPortCheck("G1B475", "res://tests/fixtures/block-g1b475.json", OriginalBlockG1B475.Run, OriginalBlockG1B475.Addresses);
        BlockPortCheck("G1BB53", "res://tests/fixtures/block-g1bb53.json", OriginalBlockG1BB53.Run, OriginalBlockG1BB53.Addresses);
        BlockPortCheck("G1BDD1", "res://tests/fixtures/block-g1bdd1.json", OriginalBlockG1BDD1.Run, OriginalBlockG1BDD1.Addresses);
        BlockPortCheck("G1BFD6", "res://tests/fixtures/block-g1bfd6.json", OriginalBlockG1BFD6.Run, OriginalBlockG1BFD6.Addresses);
        BlockPortCheck("G1C399", "res://tests/fixtures/block-g1c399.json", OriginalBlockG1C399.Run, OriginalBlockG1C399.Addresses);
        BlockPortCheck("G1C5AC", "res://tests/fixtures/block-g1c5ac.json", OriginalBlockG1C5AC.Run, OriginalBlockG1C5AC.Addresses);
        BlockPortCheck("G1CFEF", "res://tests/fixtures/block-g1cfef.json", OriginalBlockG1CFEF.Run, OriginalBlockG1CFEF.Addresses);
        BlockPortCheck("G1D8D3", "res://tests/fixtures/block-g1d8d3.json", OriginalBlockG1D8D3.Run, OriginalBlockG1D8D3.Addresses);
        BlockPortCheck("G1E4E9", "res://tests/fixtures/block-g1e4e9.json", OriginalBlockG1E4E9.Run, OriginalBlockG1E4E9.Addresses);
        BlockPortCheck("G1E6C2", "res://tests/fixtures/block-g1e6c2.json", OriginalBlockG1E6C2.Run, OriginalBlockG1E6C2.Addresses);
        BlockPortCheck("G1F62B", "res://tests/fixtures/block-g1f62b.json", OriginalBlockG1F62B.Run, OriginalBlockG1F62B.Addresses);
        BlockPortCheck("G202D0", "res://tests/fixtures/block-g202d0.json", OriginalBlockG202D0.Run, OriginalBlockG202D0.Addresses);
        BlockPortCheck("G20771", "res://tests/fixtures/block-g20771.json", OriginalBlockG20771.Run, OriginalBlockG20771.Addresses);
        BlockPortCheck("G2087C", "res://tests/fixtures/block-g2087c.json", OriginalBlockG2087C.Run, OriginalBlockG2087C.Addresses);
        BlockPortCheck("G21490", "res://tests/fixtures/block-g21490.json", OriginalBlockG21490.Run, OriginalBlockG21490.Addresses);
        BlockPortCheck("G21780", "res://tests/fixtures/block-g21780.json", OriginalBlockG21780.Run, OriginalBlockG21780.Addresses);
        BlockPortCheck("G21D84", "res://tests/fixtures/block-g21d84.json", OriginalBlockG21D84.Run, OriginalBlockG21D84.Addresses);
        BlockPortCheck("H203F", "res://tests/fixtures/block-h203f.json", OriginalBlockH203F.Run, OriginalBlockH203F.Addresses);
        BlockPortCheck("H285E", "res://tests/fixtures/block-h285e.json", OriginalBlockH285E.Run, OriginalBlockH285E.Addresses);
        BlockPortCheck("I18E8", "res://tests/fixtures/block-i18e8.json", OriginalBlockI18E8.Run, OriginalBlockI18E8.Addresses);
        BlockPortCheck("I2454", "res://tests/fixtures/block-i2454.json", OriginalBlockI2454.Run, OriginalBlockI2454.Addresses);
        BlockPortCheck("I16570", "res://tests/fixtures/block-i16570.json", OriginalBlockI16570.Run, OriginalBlockI16570.Addresses);
        BlockPortCheck("J1DCE4", "res://tests/fixtures/block-j1dce4.json", OriginalBlockJ1DCE4.Run, OriginalBlockJ1DCE4.Addresses);
        BlockPortCheck("K37CC", "res://tests/fixtures/block-k37cc.json", OriginalBlockK37CC.Run, OriginalBlockK37CC.Addresses);
        BlockPortCheck("K13820", "res://tests/fixtures/block-k13820.json", OriginalBlockK13820.Run, OriginalBlockK13820.Addresses);
        BlockPortCheck("K140FB", "res://tests/fixtures/block-k140fb.json", OriginalBlockK140FB.Run, OriginalBlockK140FB.Addresses);
        BlockPortCheck("G0D17", "res://tests/fixtures/block-g0d17.json", OriginalBlockG0D17.Run, OriginalBlockG0D17.Addresses);
        BlockPortCheck("G13C8", "res://tests/fixtures/block-g13c8.json", OriginalBlockG13C8.Run, OriginalBlockG13C8.Addresses);
        BlockPortCheck("G19AE", "res://tests/fixtures/block-g19ae.json", OriginalBlockG19AE.Run, OriginalBlockG19AE.Addresses);
        BlockPortCheck("G2DF8", "res://tests/fixtures/block-g2df8.json", OriginalBlockG2DF8.Run, OriginalBlockG2DF8.Addresses);
        BlockPortCheck("G05A9", "res://tests/fixtures/block-g05a9.json", OriginalBlockG05A9.Run, OriginalBlockG05A9.Addresses);
        BlockPortCheck("G14133", "res://tests/fixtures/block-g14133.json", OriginalBlockG14133.Run, OriginalBlockG14133.Addresses);
        BlockPortCheck("G1569D", "res://tests/fixtures/block-g1569d.json", OriginalBlockG1569D.Run, OriginalBlockG1569D.Addresses);
        BlockPortCheck("G37CC", "res://tests/fixtures/block-g37cc.json", OriginalBlockG37CC.Run, OriginalBlockG37CC.Addresses);
        BlockPortCheck("G21CC", "res://tests/fixtures/block-g21cc.json", OriginalBlockG21CC.Run, OriginalBlockG21CC.Addresses);
        BlockPortCheck("G2138", "res://tests/fixtures/block-g2138.json", OriginalBlockG2138.Run, OriginalBlockG2138.Addresses);
        BlockPortCheck("G1CB4", "res://tests/fixtures/block-g1cb4.json", OriginalBlockG1CB4.Run, OriginalBlockG1CB4.Addresses);
        BlockPortCheck("G2042", "res://tests/fixtures/block-g2042.json", OriginalBlockG2042.Run, OriginalBlockG2042.Addresses);
        BlockPortCheck("G3AAB", "res://tests/fixtures/block-g3aab.json", OriginalBlockG3AAB.Run, OriginalBlockG3AAB.Addresses);
        BlockPortCheck("G1509A", "res://tests/fixtures/block-g1509a.json", OriginalBlockG1509A.Run, OriginalBlockG1509A.Addresses);
        BlockPortCheck("GB94", "res://tests/fixtures/block-gb94.json", OriginalBlockGB94.Run, OriginalBlockGB94.Addresses);
        BlockPortCheck("G14D74", "res://tests/fixtures/block-g14d74.json", OriginalBlockG14D74.Run, OriginalBlockG14D74.Addresses);
        BlockPortCheck("G14ADE", "res://tests/fixtures/block-g14ade.json", OriginalBlockG14ADE.Run, OriginalBlockG14ADE.Addresses);
        BlockPortCheck("G26F8", "res://tests/fixtures/block-g26f8.json", OriginalBlockG26F8.Run, OriginalBlockG26F8.Addresses);
        BlockPortCheck("G1852D", "res://tests/fixtures/block-g1852d.json", OriginalBlockG1852D.Run, OriginalBlockG1852D.Addresses);
        BlockPortCheck("G14E51", "res://tests/fixtures/block-g14e51.json", OriginalBlockG14E51.Run, OriginalBlockG14E51.Addresses);
        BlockPortCheck("G1AF8", "res://tests/fixtures/block-g1af8.json", OriginalBlockG1AF8.Run, OriginalBlockG1AF8.Addresses);
        BlockPortCheck("G1D02", "res://tests/fixtures/block-g1d02.json", OriginalBlockG1D02.Run, OriginalBlockG1D02.Addresses);
        BlockPortCheck("G2213", "res://tests/fixtures/block-g2213.json", OriginalBlockG2213.Run, OriginalBlockG2213.Addresses);
        BlockPortCheck("G0785", "res://tests/fixtures/block-g0785.json", OriginalBlockG0785.Run, OriginalBlockG0785.Addresses);
        BlockPortCheck("G40C4", "res://tests/fixtures/block-g40c4.json", OriginalBlockG40C4.Run, OriginalBlockG40C4.Addresses);
        BlockPortCheck("G13C56", "res://tests/fixtures/block-g13c56.json", OriginalBlockG13C56.Run, OriginalBlockG13C56.Addresses);
        BlockPortCheck("G1906", "res://tests/fixtures/block-g1906.json", OriginalBlockG1906.Run, OriginalBlockG1906.Addresses);
    }
    /// <summary>The rarely used helpers of the x86 runtime against the documented semantics of the instructions (RCR, BSR, CDQ, CWDE).</summary>
    private void X86RuntimeEdgeChecks()
    {
        var s = new X86State { Cf = true };
        Check(X86.Rcr(s, 0x01, 1, 8) == 0x80 && s.Cf, "RCR r8,1 of 01h with CF=1 gives 80h and CF=1 (the old CF enters at the top, the low bit leaves)");
        s.Cf = false; Check(X86.Rcr(s, 0x01, 9, 8) == 0x01 && !s.Cf, "RCR r8,9 is a full turn through CF");
        Check(X86.Bsr(s, 0x0100, 7, 16) == 8 && X86.Bsr(s, 0x80000001u, 7, 32) == 31, "BSR gives the index of the highest set bit");
        Check(X86.Bsr(s, 0, 7, 32) == 7 && s.Zf, "BSR of 0 keeps the destination and sets ZF");
        s.R[0] = 0x80000000u; X86.Cdq(s); Check(s.R[2] == 0xffffffffu, "CDQ copies the sign of EAX into EDX (negative)");
        s.R[0] = 0x7fffffffu; X86.Cdq(s); Check(s.R[2] == 0, "CDQ copies the sign of EAX into EDX (positive)");
        s.R[0] = 0x1234ff80u; X86.Cwde(s); Check(s.R[0] == 0xffffff80u, "CWDE extends AX with its sign into EAX");
    }
}
