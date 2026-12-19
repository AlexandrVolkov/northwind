using System.Buffers.Binary;

namespace Northwind;

/// <summary>Campaign state 1EC6, participant 1972, leader 1974 and turn timer 1CAD.</summary>
public readonly record struct OriginalMissionRules(byte Player, bool HasLeader, int Timer, byte State, ushort Lost)
{
    // 44C0 through 4543, including A320 and the notification before clearing 1974.
    public static void CheckLeader(byte[] ds, OriginalDiplomacyRules rules, DiplomacyState state, uint parameter)
    {
        uint Read(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
        byte player = ds[0x1972];
        int leader = (int)Read(0x1974);
        if (ds[0x1ec6] != 0) return;
        var current = new OriginalMissionRules(player, leader != 0, unchecked((int)Read(0x1cad)), 0, 0);
        var next = current.CheckLeader(leader == 0 ? (byte)0 : ds[leader+25], ds[0x19ea]);
        if (current.HasLeader && !next.HasLeader)
        {
            OriginalPointerCommands.CenterView(ds, Read(leader+4) >> 5, Read(leader+8) >> 5);
            rules.Send(state, 14, player, player, 0, parameter);
            ds.AsSpan(0x1974, 4).Clear();
            ds[0x1ccb+22*player] = 0xff;
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1cad), next.Timer);
        }
        ds[0x1ec6] = next.State;
    }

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
