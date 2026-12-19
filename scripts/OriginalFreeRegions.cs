namespace Northwind;

/// <summary>FS:18B = 11CC9 over the region table of the port's campaign (<see cref="CampaignState.Regions"/>): the table is laid into a DS image at [3E87] with
/// [6C9] = the number of regions and [6C6] = the number of armies, and the ported <see cref="OriginalUnitActions.FS18B"/> (verified in tests/fixtures/unit-actions.json) counts the free areas.</summary>
public static class OriginalFreeRegions
{
    private const int Base = 0x4000;

    /// <summary>The number of areas whose army entries are all settled for the participant (AL of 11CC9).</summary>
    public static byte Count(byte[] regions, int regionCount, int armies, byte participant)
    {
        if (regionCount <= 0 || armies <= 0) return 0;   // the loops of 11CC9 are do-while: the port's skirmish outside the campaign has no table
        var ds = new byte[Base + regions.Length + 0x100];
        regions.CopyTo(ds, Base);
        BitConverter.GetBytes((uint)Base).CopyTo(ds, 0x3e87);
        ds[0x6c9] = (byte)regionCount; ds[0x6c6] = (byte)armies;
        var g = new ActionRegs { Eax = participant };
        OriginalUnitActions.FS18B(new DsWorld(ds), g);
        return g.Al;
    }

    private sealed class DsWorld(byte[] ds) : StubActionWorld("11CC9")
    {
        public override byte[] Ds => ds;
    }
}
