using System.Buffers.Binary;

namespace Northwind;

/// <summary>Campaign state 1EC6, participant 1972, leader 1974 and turn timer 1CAD.</summary>
public readonly record struct OriginalMissionRules(byte Player, bool HasLeader, int Timer, byte State, ushort Lost)
{
    // AH=1 of ARMY__02 #20 after redraw, for an already dead leader.
    // The caller supplies FS:13E (abilities) and the death-world services.
    public static uint? DeadLeaderStep(byte[] ds, int obj, ReadOnlySpan<byte> template, IDeathWorld world,
        Action updateAbilities, Action<byte, byte, byte> dropInventory)
    {
        var unit = ds.AsSpan(obj, 64);
        if (unchecked((sbyte)unit[25]) > 0) throw new ArgumentException("Expected a dead leader", nameof(obj));
        var dispatch = OriginalDeathRules.Dispatch(unit, template);
        if (dispatch.Special) throw new ArgumentException("Expected the normal leader death path", nameof(template));
        OriginalDeathRules.Step(unit, template, world);
        updateAbilities();
        unit[0x2e] = unchecked((byte)(unit[0x2e]+1)); // 8227 skips the six handlers on death
        LeaderContinuation(ds, obj, dropInventory);
        return dispatch.Voice;
    }

    public static void LeaderContinuation(byte[] ds, int obj, OriginalItemRules items, IItemWorld world) =>
        LeaderContinuation(ds, obj, (owner, x, y) => items.DropAll(world, owner, x, y));

    // ARMY__02.WRK 116E -> FS:1AF (8A54). 12588 runs before the EPI write.
    public static void LeaderContinuation(byte[] ds, int obj, Action<byte, byte, byte> dropInventory)
    {
        if (unchecked((sbyte)ds[obj+25]) > 0 || (ds[obj+23] & 0x80) != 0) return;
        byte owner = ds[obj+3];
        byte Cell(int at) => (byte)(BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at)) >> 5);
        dropInventory(owner, Cell(obj+4), Cell(obj+8));
        ds[0x1ccb+22*owner] = 0xff;
        StopTurnIfAlone(ds);
    }

    // 4473 checks only other participants listed before the FF terminator.
    internal static void StopTurnIfAlone(byte[] ds)
    {
        if (BinaryPrimitives.ReadInt32LittleEndian(ds.AsSpan(0x1cad)) == -1) return;
        if (ds[0x1cb6] != 0xff)
        {
            for (int at = 0x1cb5; ds[at] != 0xff; at++)
            {
                byte player = ds[at];
                if (player < ds[0x6c6] && player != ds[0x1972] && ds[0x1ccb+22*player] != 0xff)
                    return;
            }
        }
        BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1cad), -1);
    }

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
