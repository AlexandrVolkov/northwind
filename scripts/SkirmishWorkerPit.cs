using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>«Вырыть яму» of the worker (docs/worker-orders.md): the order 51AC → 520B, the state 5 = 877F → C0F6 (<see cref="OriginalUnitActions.FC0F6"/>) that pays for the pit and makes it, and the pit itself
/// (ARMY__02.DAT template 19, WRK 1078: the dispatcher of <see cref="OriginalBuildingScripts"/> k 22 over DC91, <see cref="OriginalUnitActions.FDC91"/>).</summary>
public sealed partial class Skirmish
{
    /// <summary>The template the worker digs: the byte 84Ch of ARMY__02.WRK (the script 7F5 answers AH = 6 with EDX = 841h, 51AC reads [EDX + 4 · (slot − 4) + 7]) and the AL of 877F; tests/test_worker_pit.py checks both.</summary>
    public const byte PitTemplate = 19;
    private const int PitScript = 22;
    /// <summary>The pit a worker has dug (not the traps of the scenario, ARMY__03 12 and 31, <see cref="Pits"/>).</summary>
    public static bool IsWorkerPit(SkirmishActor actor) => actor.Index02 == PitTemplate;

    /// <summary>LE:1 51AC: the template the button of the mode 5 previews for the unit, or null when it has no such button: the castle of the leader, the pit of the empty worker of ARMY__02.</summary>
    public TemplateEntry? PlaceableOf(SkirmishActor unit) => unit.Hero ? LeaderBuildEntry(unit) : CanDig(unit) ? _templates.Armies["ARMY__02.DAT"].Templates[PitTemplate] : null;
    /// <summary>The empty worker of ARMY__02 (7F5): the state 5 of the others, and of the worker of the horde (A77), has no handler.</summary>
    public bool CanDig(SkirmishActor unit) => unit.Worker && EmptyWorkerScript(unit) && !WorkerScript(unit).Horde;

    /// <summary>[27F4] of the preview (AEA8 → AF07, <see cref="OriginalBuildCheck.Allowed"/>): the terrain and the plane, the check of the pit's own script (AH = 4: DE0C, 4 × 4 flat and empty cells) and the fog.</summary>
    public ConstructionPlacement ProbePlaceable(SkirmishActor unit, Vector2I cell)
    {
        if (unit.Hero) return ProbeLeaderBuild(unit, cell);
        if (!Inside(cell) || PlaceableOf(unit) is not { } entry) return new(ConstructionPlacementStatus.Rejected);
        var template = Convert.FromHexString(entry.RawRecordHex);
        uint x = (uint)(cell.X << 5) + (uint)((template[3] << 4) & 0x10), y = (uint)(cell.Y << 5) + (uint)((template[4] << 4) & 0x10);
        bool allowed = OriginalBuildCheck.Allowed(new SkirmishBuildCheckWorld(this, unit.Record[3]), template, PitTemplate, unit.Record[0], unit.Record[3], x, y);
        return new(allowed ? ConstructionPlacementStatus.Clear : ConstructionPlacementStatus.Rejected);
    }
    /// <summary>LE:1 520B for the worker: +32/+33 = the cell, +14 = (+14 &amp; 7) | 68h (61C7 of the slot 5: 40h | 5 &lt;&lt; 3); the next update runs the state 5.</summary>
    public bool OrderDig(SkirmishActor worker, Vector2I cell)
    {
        LogOrder("OrderDig", [worker.Id], cell.X, cell.Y);
        if (Paused || Outcome != "" || worker.Team != 0 || !worker.Alive || !CanDig(worker) || ProbePlaceable(worker, cell).Status != ConstructionPlacementStatus.Clear) return false;
        worker.LastJob = null;   // the flow adapter (docs/flow.md): a new order of the player, the worker does not go back to his old tree or mine
        worker.Record[0x32] = (byte)cell.X; worker.Record[0x33] = (byte)cell.Y;
        worker.Record[0x14] = (byte)((worker.Record[0x14] & 7) | OriginalBuildingLifecycle.QueueDirectCommand(0, 5));
        return true;
    }

    /// <summary>The check of the script 1078 at AH = 4: the ported DE0C with 4 × 4 cells round the point. A mistake of the original is kept: DEBB steps the pointer of the planes by two rows (lea esi, [esi + ebp*2]), so only the
    /// first row of the sixteen cells is looked at for objects, the other three reads fall beside; the flatness is checked for all sixteen.</summary>
    internal bool PitGround(uint x, uint y)
    {
        var world = new PitActionWorld(this); world.SetMap();
        var g = new ActionRegs { Ebx = 0x404, Ecx = x, Edx = y };
        OriginalUnitActions.FDE0C(world, g);
        return !g.Zf;
    }

    /// <summary>A758 of C0F6: the pit on the plane DAT[77] &amp; 3 at (ECX, EDX). It has no footprint yet: its first own turn writes it (81D9, the bit 80h of +14).</summary>
    private SkirmishActor? CreatePit(byte army, byte owner, byte template, byte layer, uint x, uint y)
    {
        if (x >= Map.Width * 32 || y >= Map.Height * 32 || owner >= SkirmishObjectPool.Owners) return null;
        var pit = NewEconomyActor(template, new Vector2I((int)(x >> 5), (int)(y >> 5)), false, false, TeamOfSlot(owner), ArmyFileName(army), owner);
        if (pit.PoolRecord < 0) return null;   // A7FC: the chain of the owner is full
        BinaryPrimitives.WriteUInt32LittleEndian(pit.Record.AsSpan(4), x); BinaryPrimitives.WriteUInt32LittleEndian(pit.Record.AsSpan(8), y); pit.Record[0x0d] = layer;
        pit.Source.RawX = x; pit.Source.RawY = y; pit.Source.RawLayer = layer;
        OriginalBuildingScripts.Run(new ScriptWorld(this, pit), pit.Record, 0, 0, PitScript, null, out _);
        ObjectPool.Store(pit.PoolRecord, pit.Record, army, template);
        Actors.Add(pit); _chainChanged = true;
        return pit;
    }

    /// <summary>One turn of the pit: the script 1078 with AH = 1. Its health may fall to 0 and below while it lies there: only the end of its decay (98CC) takes it away.</summary>
    private void StepWorkerPit(SkirmishActor pit) => OriginalBuildingScripts.Run(new ScriptWorld(this, pit), pit.Record, 1, 0, PitScript, null, out _);
    /// <summary>FS:C5 = DC91 with the template of this pit (its DAT[48] raised by the script for the ground it lies in).</summary>
    private void PitAutomaton(SkirmishActor pit)
    {
        var world = new SkirmishActionWorld(this, pit, pit.Record) { ObjectVoice = id => ObjectSound(pit, id), WarMasks = true };
        world.SetOwnTemplate();
        OriginalUnitActions.FDC91(world, new ActionRegs { Esi = pit.Id, Eax = pit.Record[0x23] }, pit.Record);
    }
    /// <summary>98CC: the footprint off the plane and the record out of the chain. Those it lay under keep the reference until their next tail.</summary>
    private void BuryPit(SkirmishActor pit)
    {
        Occupancy.ClearReference(pit.Id); DetachFromPool(pit); pit.Removed = true; RemoveActor(pit); _chainChanged = true;
    }
}
