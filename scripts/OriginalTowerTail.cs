namespace Northwind;

/// <summary>ARMY__01:77F and ARMY__02:D64. Not selected by the six entries of either tower table.</summary>
public static class OriginalTowerTail
{
    public static void Run(Span<byte> r, ActionRegs g)
    {
        if ((g.Bl & 0x40) != 0)
        {
            r[0x18] &= 0xfe;
            if ((r[0x0f] & 2) != 0) r[0x14] = (byte)((r[0x14] & 0xc7) | 0x48);
        }
        g.Al = 0;
        g.Logic(0, 8);
    }
}
