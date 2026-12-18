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

    public bool WaitingForKey { get; private set; }
    public ushort HeldKey => System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(ds.AsSpan(0x1c35));

    // 112E5 and 111C5: the pause button only activates on the release event.
    public void PauseButton(byte flags)
    {
        if (flags != 9 || WaitingForKey) return;
        WaitingForKey = HeldKey == 0;
        ds[0x1c35] = ds[0x1c36] = 0;
    }

    // The blocking DOS loop has no new frame. IRQ 8 still increments 19E4 and
    // 112FB consumes 1C35, leaving the keyboard event at 1C37 for the caller.
    private void Wait(uint interrupts, ushort key)
    {
        ds[0x19e4] = unchecked((byte)(ds[0x19e4] + interrupts));
        if (key == 0) return;
        System.Buffers.Binary.BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan(0x1c37), key);
        WaitingForKey = false;
    }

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
        if (WaitingForKey)
        {
            Wait(interrupts, key);
            return false;
        }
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
