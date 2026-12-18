namespace Northwind;

/// <summary>LE:1 42BB..43AF. A callback can append to the current chain or change its stride.</summary>
public sealed class OriginalObjectCycle
{
    public byte Countdown = 2, Tick, FsTick;
    public readonly record struct Template(uint Address, uint Script, byte Width, byte Height);
    public readonly record struct Update(int Owner, uint Offset, Template Template, byte Ah);

    public bool Step(bool active, byte[][] participants, byte[] pool,
        Func<byte, byte, Template> resolve, Action<Update> dispatch)
    {
        if (!active || --Countdown != 0) return false;
        Countdown = 2;
        Tick++;
        FsTick++;
        Traverse(participants, pool, resolve, dispatch);
        return true;
    }

    public void Traverse(byte[][] participants, byte[] pool, Func<byte, byte, Template> resolve,
        Action<Update> dispatch)
    {
        for (int owner = 0; owner < participants.Length; owner++)
        {
            var p = participants[owner];
            uint current = BitConverter.ToUInt32(p, 14), end = BitConverter.ToUInt32(p, 9);
            if (current > end || end > pool.Length) throw new InvalidDataException("Invalid owner bounds");
            while (current < end)
            {
                var r = pool.AsSpan(checked((int)current), 0x20);
                var template = resolve(r[0], r[14]);
                dispatch(new Update(owner, current, template, 1));
                uint target = BitConverter.ToUInt32(r[0x1c..]);
                OriginalCombatRules.AfterUpdate(r, target == 0 ? default : pool.AsSpan(checked((int)target), 0x1a), Tick);

                // 4384 reloads +09 after AH=1. A removed last record can have a zero stride.
                end = BitConverter.ToUInt32(p, 9);
                if (current >= end) break;
                uint stride = BitConverter.ToUInt32(r[16..]);
                if (stride == 0 || end > pool.Length || stride > uint.MaxValue-current)
                    throw new InvalidDataException("Invalid owner chain");
                current += stride;
            }
        }
    }
}
