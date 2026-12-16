namespace Northwind;

/// <summary>One pass through the timing gates, independent of rendering and wall time.</summary>
public sealed class OriginalFrameClock(byte speed, byte divider = 1)
{
    public const double InterruptHz = 1193182.0 / 16384;
    private readonly byte[] ds = Initialize(speed, divider);
    private readonly ActionRegs regs = new();
    public ReadOnlySpan<byte> Data => ds;
    public byte Animation { get; private set; }
    public byte ObjectTick { get; private set; }
    public uint WorldTick { get; private set; }

    private static byte[] Initialize(byte speed, byte divider)
    {
        var data = new byte[0x9100];
        data[0x908e] = speed;
        data[0x1c4f] = divider;
        return data;
    }

    // A10B samples the low byte once. A delayed pass never loops to catch up.
    public bool Pass(uint interrupts, byte demoMode, ushort key)
    {
        unchecked
        {
            ds[0x19e4] += (byte)interrupts;
            ds[0x4169] = demoMode;
            ds[0x1c35] = (byte)key;
            ds[0x1c36] = (byte)(key >> 8);
            Animation = OriginalUnitActions.SpeedGate(ds, regs) ?? Animation;
            bool step = ds[0x1c4e] != 0;
            bool objects = step && --ds[0x1c4f] == 0;
            if (objects)
            {
                ds[0x1c4f] = 2;
                ds[0x19ea]++;
                ObjectTick++;
            }
            ds[0x19e8]++;
            if (step)
            {
                ds[0x19e9]++;
                WorldTick++;
            }
            return objects;
        }
    }
}
