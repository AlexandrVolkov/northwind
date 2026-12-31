using System.Buffers.Binary;
using Godot;

namespace Northwind;

/// <summary>NOT the original (docs/remake.md, G193; an order of the journal, off in the port): lifts the original 64 KiB per-owner object pool limit and 128-block per-owner route pool limit
/// so one owner can hold 5000+ live objects and 5000+ simultaneous routes (with dynamic growth beyond the initial original segments). Pure port keeps BigPools = false.</summary>
public sealed partial class Skirmish
{
    /// <summary>True when the remake's expandable object and route pools are enabled via the journal order <c>BigPools</c> (off in the pure port and in pre-G193 saves).</summary>
    [field: ImageDefault] public bool BigPools { get; private set; }

    /// <summary>Enables dynamic extension blocks in <see cref="ObjectPool"/> and <see cref="RoutePool"/> (logged in the journal).</summary>
    public void TakeBigPools()
    {
        if (BigPools) return;
        LogOrder("BigPools", null);
        BigPools = true;
        ObjectPool.Grow = true;
        _routes.Grow = true;
        Stones.Grow = true;   // the effects: arrows, sparks, marks (963 slots in the original)
    }

    /// <summary>For G193 checks: spawns an ARMY__01 warrior of <paramref name="owner"/> at <paramref name="cell"/> using the same pool/route path as Survival waves; returns null when the owner's object pool is full.</summary>
    internal SkirmishActor? SpawnHordeForTest(int template, Vector2I cell, byte owner)
    {
        var man = NewEconomyActor(template, cell, false, true, TeamOfSlot(owner), HordeFile, owner);
        if (man.PoolRecord < 0) return null;
        uint x = (uint)(cell.X * 32 + 16), y = (uint)(cell.Y * 32 + 16);
        BinaryPrimitives.WriteUInt32LittleEndian(man.Record.AsSpan(4), x);
        BinaryPrimitives.WriteUInt32LittleEndian(man.Record.AsSpan(8), y);
        man.Source.RawX = x; man.Source.RawY = y;
        man.Route.Attach(_routes, man.Record);
        Actors.Add(man); _chainChanged = true;
        Occupancy.WriteFootprint(man.Parameters[3], man.Parameters[4], man.Record[0x0d], x, y, man.Id);
        return man;
    }

    /// <summary>For G193 checks: issues the native walk order 48h toward <paramref name="goal"/> (same as <see cref="LeadRaiders"/>).</summary>
    internal void OrderWalkForTest(SkirmishActor man, Vector2I goal)
    {
        man.Target = 0; man.Goal = goal; man.ResumeGoal = null; man.ReplanTimer = 0;
        man.Record[0x22] = (byte)goal.X; man.Record[0x23] = (byte)goal.Y;
        WriteOrder(man, 0x48);
    }

    /// <summary>For G193 checks: exposes <see cref="ChainTemplates"/> to verify chain walks across extension block boundaries.</summary>
    internal List<byte> ChainTemplatesForTest(int owner) => ChainTemplates(owner);
    internal bool CellEmptyForTest(Vector2I cell) => Empty(cell);
}
