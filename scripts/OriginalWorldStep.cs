namespace Northwind;

/// <summary>One 319F..3221 mission frame. Service calls use the same adapter as the timer helpers.</summary>
public sealed class OriginalWorldStep(IUnitActionWorld world, byte[][] participants, byte[] pool)
{
    private readonly OriginalObjectCycle cycle = new();
    private readonly ActionRegs regs = new();

    /// <summary>ARMY__02.WRK AH=1. FS:DD updates this record before FS:E1 reads its state.</summary>
    private sealed class UnitServices(IUnitActionWorld services, byte[] record, uint table, uint[] handlers)
        : IUnitScriptWorld
    {
        private readonly ActionRegs g = new() { Eax = 0x100 };
        public void Redraw() => services.Call(0x81d9, g);
        public void Vitals() => services.Call(0x90e9, g);
        public void Actions() => OriginalUnitActions.F8227(services, g, record, table, handlers);
        public byte Random() => throw new NotSupportedException();
        public void Appearance(byte army) => throw new NotSupportedException();
        public void Voice() => throw new NotSupportedException();
        public void Effect(byte al, byte bl, byte bh, uint ecx, uint edx) => throw new NotSupportedException();
        public void Service1BB() => throw new NotSupportedException();
    }

    public static void Militia(IUnitActionWorld services, byte[] record, uint script)
    {
        var unit = new UnitServices(services, record, script+0x4c,
            [script+0x6d, script+0x67, script+0x73, script+0x79, script+0x64, script+0x64]);
        OriginalUnitScript.Run(unit, record, 1, 0, false);
    }

    /// <summary>ARMY__02.WRK 07F5, unladen worker. The handler offsets are relative to 088F.</summary>
    public static void Worker(IUnitActionWorld services, byte[] record, uint wrk)
    {
        var unit = new UnitServices(services, record, wrk+0x88f,
            [wrk+0x8b0, wrk+0x8aa, wrk+0x8b6, wrk+0x8bc, wrk+0x8c2, wrk+0x8c8]);
        OriginalUnitScript.Worker2(unit, record, 1, 0, 0);
    }

    /// <summary>FS:41 after the WRK handler returns to C8C7.</summary>
    public static bool FinishBuilding(byte[] r, byte[] template, byte tick, bool handlerZf,
        Action<byte, ushort, uint, uint> effect, Action remove)
    {
        if (handlerZf)
        {
            var next = OriginalBuildingLifecycle.CompleteCurrentAction(new(r[20], r[21], r[15]));
            r[20] = next.EncodedState;
            r[21] = next.Auxiliary;
            r[15] = next.WorkFlags;
        }
        return OriginalBuildingFrames.Update(r, template, tick, effect, remove);
    }

    /// <summary>1E7EA with no squads or active plans. Includes census, exploration and tribute.</summary>
    public static void Settlement(IAiTurnWorld world, byte owner,
        IEnumerable<(byte[] Record, byte[] Template)> chain, byte[] fog)
    {
        var block = world.Block(owner);
        if (block[0] != owner || block[0x9df] != 0 || (block[0x19e4] & 1) != 0 ||
            (block[0x1a15] & 1) != 0 || (block[0x19ff] & 1) != 0 || (block[0x1a27] & 1) != 0 ||
            (block[0x1a34] & 1) != 0 || block[0x1a14] != 0)
            throw new NotSupportedException("Expected a settlement without squads or active plans");
        uint turn = unchecked(BitConverter.ToUInt32(block[1..]) + 1);
        BitConverter.TryWriteBytes(block[1..], turn);
        if ((turn & 31) == 0)
            OriginalAiRules.Census(block, world.Participant(owner), chain,
                world.MapWidth, world.MapHeight, cell => fog[cell]);
        if (OriginalAiTurn.Decide(world, owner, 0, world.MapWidth, new uint[16]))
            throw new NotSupportedException("Construction plans require a separate settlement adapter");
    }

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
