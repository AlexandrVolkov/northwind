namespace Northwind;

/// <summary>Campaign state 1EC6, participant 1972, leader 1974 and turn timer 1CAD.</summary>
public readonly record struct OriginalMissionRules(byte Player, bool HasLeader, int Timer, byte State, ushort Lost)
{
    // 44C0..4543. The missing-leader branch runs on a subsequent check.
    public OriginalMissionRules CheckLeader(byte health, byte block)
    {
        if (State != 0) return this;
        if (!HasLeader) return Timer == -1 && block == 0 ? this with { State = 2 } : this;
        if (unchecked((sbyte)health) > 0) return this;
        return this with
        {
            HasLeader = false,
            Lost = (ushort)(Lost | (1 << Player)),
            Timer = Timer == -1 ? -1 : 300
        };
    }

    // 9C6C..9CE6. Order excludes the FF terminator. The caller loads the next leader.
    public OriginalMissionRules TickTurn(bool active, ReadOnlySpan<byte> order, int reload)
    {
        if (!active || Timer == -1) return this;
        if (Timer != 1) return this with { Timer = unchecked(Timer - 1) };
        int index = order.IndexOf(Player);
        if (index < 0) throw new ArgumentException("Missing current participant", nameof(order));
        for (int i = 1; i <= order.Length; i++)
        {
            byte next = order[(index + i) % order.Length];
            if ((Lost & (1 << next)) == 0) return this with { Player = next, Timer = reload, State = 4 };
        }
        throw new InvalidOperationException("No surviving participant");
    }
}
