namespace Northwind;

/// <summary>ARMY__03.WRK. Every FS:E1 is followed by six offsets relative to its return address.
/// Feed Targets to OriginalUnitActions.F8227. Route its WRK calls through Handler.</summary>
public static class OriginalMageDispatch
{
    public static uint[] Targets(uint table, uint wrkBase = 0)
    {
        uint[] offsets = table switch
        {
            0x61 => [0x6b, 0x65, 0x71, 0x77, 0x62, 0x62],
            0x6ed => [0x1b, 0x21, 0x27, 0x18, 0x18, 0x18],
            0xd25 or 0x11fd or 0x162e or 0x1cd8 or 0x2077 or 0x2676 => [0x88, 0x82, 0x8e, 0x94, 0x7f, 0x7f],
            0x1a08 or 0x1ed3 or 0x2433 => [0x54, 0x4e, 0x5a, 0x60, 0x4b, 0x4b],
            0x2bfc => [0x21, 0x1b, 0x65, 0x6b, 0x18, 0x18],
            _ => throw new ArgumentOutOfRangeException(nameof(table))
        };
        for (int j = 0; j < offsets.Length; j++) offsets[j] += wrkBase+table;
        return offsets;
    }

    // DD precedes the unit step, including the uncovered pair D19/D1F.
    public static void Step(IUnitActionWorld world, ActionRegs g, byte[] record, uint table, uint wrkBase,
        Action<int, ActionRegs> service)
    {
        var handlers = Targets(table, wrkBase);
        service(0xdd, g);
        OriginalUnitActions.F8227(world, g, record, wrkBase+table, handlers);
    }

    /// <summary>phantomIdle is 2C1D (OriginalObjectScripts.Phantom32Idle, including its ED tail).</summary>
    public static void Handler(uint address, ActionRegs g, byte[] r, Action<int, ActionRegs> service,
        Action<ActionRegs> phantomIdle)
    {
        switch (address)
        {
            case 0x705 or 0xc3 or 0xda4 or 0x127c or 0x16ad or 0x1a53 or 0x1d57 or 0x1f1e
                or 0x20f6 or 0x247e or 0x26f5 or 0x2c14:
                g.Al = 0; g.Logic(0, 8); return;
            case 0xd8:
                g.Al = r[0x15];
                uint saved = g.Eax;
                service(0x105, g);
                g.Eax = saved;
                return;
            case 0x2c1d: phantomIdle(g); return;
        }
        int slot = address switch
        {
            0x708 => 0x177, 0x70e => 0x15f, 0x714 => 0x173,
            0xc6 or 0xda7 or 0x127f or 0x16b0 or 0x1a56 or 0x1d5a or 0x1f21 or 0x20f9 or 0x2481 or 0x26f8 or 0x2c17 => 0xe9,
            0xcc or 0xdad or 0x1285 or 0x16b6 or 0x1a5c or 0x1d60 or 0x1f27 or 0x20ff or 0x2487 or 0x26fe => 0xed,
            0xd2 or 0xdb3 or 0x128b or 0x16bc or 0x1a62 or 0x1d66 or 0x1f2d or 0x2105 or 0x248d or 0x2704 or 0x2c61 => 0xf1,
            0xdb9 or 0x1291 or 0x16c2 or 0x1d6c or 0x210b or 0x270a or 0x2c67 => 0x105,
            0x1a68 or 0x1f33 or 0x2493 => 0x183,
            _ => throw new ArgumentOutOfRangeException(nameof(address))
        };
        service(slot, g);
    }
}
