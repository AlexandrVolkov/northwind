namespace Northwind;

/// <summary>One 319F..3221 mission frame. Service calls use the same adapter as the timer helpers.</summary>
public sealed class OriginalWorldStep(IUnitActionWorld world, byte[][] participants, byte[] pool)
{
    private readonly OriginalObjectCycle cycle = new();
    private readonly ActionRegs regs = new();

    public void Step(Func<byte, byte, OriginalObjectCycle.Template> resolve,
        Action<OriginalObjectCycle.Update> dispatch, Func<byte, byte, byte[]> template,
        Action effects, Action ai, Action fog)
    {
        var d = world.Ds;
        void Call(uint pc) => world.Call(pc, regs);
        OriginalUnitActions.FA10B(world, regs);
        Call(0x114e8);
        Call(0x3f79);
        Call(0x390e);
        bool active = d[0x1c4e] != 0;
        cycle.Countdown = d[0x1c4f];
        cycle.Tick = d[0x19ea];
        cycle.FsTick = world.Fs10;
        cycle.Step(active, participants, pool, resolve, update =>
        {
            PublishCounters();
            dispatch(update);
        });
        PublishCounters();
        if (active)
        {
            effects();
            if ((d[0x19e9] & 31) == 0)
                OriginalPopulationPool.Recount(participants, pool, template, d[0x18de], d[0x18e2]);
            OriginalParticipantStats.Grow(participants, BitConverter.ToUInt32(d, 0x1ca9));
            Call(0xeebb);
            Call(0x1188f);
        }
        Call(0x11b4e);
        Call(0x12383);
        Call(0x44c0);
        Call(0xf5ce);
        if (d[0x1c4e] != 0 && d[0x6c8] != 0) ai();
        Call(0x1d616);
        Call(0x1ddcd);
        Call(0xa1d1);
        Call(0x3f79);
        fog();
        Call(0x3fa1);
        Call(0x1495c);
        Call(0xe08b);
        Call(0x3db5);
        Call(0x3d67);
        Call(0x3df2);
        Call(0x3d40);
        OriginalUnitActions.F9BF9(world, regs);
        OriginalUnitActions.F9C57(world, regs);

        void PublishCounters()
        {
            d[0x1c4f] = cycle.Countdown;
            d[0x19ea] = cycle.Tick;
            world.Fs10 = cycle.FsTick;
        }
    }
}
