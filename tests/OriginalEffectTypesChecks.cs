using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    /// <summary>The effect tables of the armies (tests/fixtures/effect-types.json): the types the effect scripts of OriginalArmy00..02Effects set their own kind from have the entries of their scripts.</summary>
    private void OriginalEffectTypesChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/effect-types.json");
        var types = OriginalEffectTypes.Load(reference.RootElement);
        // ARMY__01: the entries 10ED, 114C, 117B, 11A2, 11AC, 11B6, 11C0, 11CA, 120E, 1258, 12E5 are the scripts 0..10 of OriginalArmy01Effects (the kinds 9, 0Ah, 16h..1Ah, 1Bh, 1Ch, 1Dh, 1Eh)
        int[] army1Types = [9, 0xa, 0x16, 0x17, 0x18, 0x19, 0x1a, 0x1b, 0x1c, 0x1d, 0x1e];
        uint[] army1Scripts = [0x10ed, 0x114c, 0x117b, 0x11a2, 0x11ac, 0x11b6, 0x11c0, 0x11ca, 0x120e, 0x1258, 0x12e5];
        Check(army1Types.Select((t, i) => types.Script(1, t) == army1Scripts[i]).All(x => x), "The effect table of ARMY__01 starts the scripts 0..10 of the dust and the fragments at their types");
        // ARMY__02: 16DD, 170C, 1775, 1795 ... (0..16) at the types 7, 9, 16h, 17h ...
        Check(types.Script(2, 7) == 0x16dd && types.Script(2, 9) == 0x170c && types.Script(2, 0x16) == 0x1775 && types.Script(2, 0x17) == 0x1795 && types.Script(2, 0x18) == 0x1828, "The effect table of ARMY__02 holds the scripts 0..4 at their types");
        // ARMY__00: 1267, 129D, 12EC, 13A3, 13F9, 143D, 1481, 14CE are the scripts 0..7 (types 27, 28, 29, 30, 31, 32, 33, 34)
        uint[] army0Scripts = [0x1267, 0x129d, 0x12ec, 0x13a3, 0x13f9, 0x143d, 0x1481, 0x14ce];
        Check(army0Scripts.Select((s, i) => types.Script(0, 27 + i) == s).All(x => x), "The effect table of ARMY__00 holds the scripts 0..7 at the types 27..34");
        Check(types.Script(1, 0) == 0 && types.Script(1, 200) == 0 && types.Count(1) >= 31 && types.Count(2) >= 40, "A type without a script or beyond the table has none");
    }
}
