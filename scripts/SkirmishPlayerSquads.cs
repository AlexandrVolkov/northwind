using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The squads of the player (docs/player-squads.md). As in the original a squad is a record of 52h bytes in the AI block of the player (+9DF) and the number +1B of its members: the box 4B12 makes it,
/// 1ED26 and 1F078 lead it on every world step (the rest of the turn 1E7EA is closed for the player by the character 0), the orders 4D50/4E40 write its state 1 or 2.</summary>
public sealed partial class Skirmish
{
    /// <summary>What a box or a click has selected: one object ([1969]) or a squad ([1C87], [1C89] = 1); nothing: the old selection stays.</summary>
    public readonly record struct Picked(uint Individual, byte Squad);

    private byte[]? PlayerBlock => Rules.PlayerSlot < _aiBlocks.Length && _aiBlocks[Rules.PlayerSlot] is { Length: >= OriginalAiRules.BlockSize } block ? block : null;
    private IEnumerable<SkirmishActor> PlayerChain => Actors.Where(a => a.Record[3] == Rules.PlayerSlot && !a.Detached && a.PoolRecord != PoolDetached && a.Record.Length > 0x1b);
    /// <summary>The living members of the squad in the order of the chain; the first one is the flag bearer of a new squad (BA2E).</summary>
    public List<SkirmishActor> SquadMembers(byte id) => id == 0 ? [] : PlayerChain.Where(a => a.Record[0x1b] == id && a.Alive).ToList();
    /// <summary>The numbers of the squads of the player (+9DF), the oldest record first.</summary>
    public List<byte> PlayerSquads()
    {
        var ids = new List<byte>(); if (PlayerBlock is not { } block) return ids;
        for (int k = 0; k < block[OriginalAiSquads.List]; k++) ids.Add(block[OriginalAiSquads.Record(k) + 1]);
        return ids;
    }
    /// <summary>The record of a squad of the player; empty when there is none.</summary>
    public ReadOnlySpan<byte> PlayerSquad(byte id) => PlayerBlock is { } block && OriginalAiSquads.Find(block, id) is >= 0 and var at ? block.AsSpan(at, OriginalAiSquads.Size) : [];

    /// <summary>4B2F..4C45: the box between two cells (both inside it). No object: nothing changes; one: it is selected alone; more: a new squad. The buildings and the objects without buttons are passed over (B616).</summary>
    public Picked SelectBox(Vector2I from, Vector2I to)
    {
        LogOrder("Box", null, from.X, from.Y, to.X, to.Y);
        if (Paused || Outcome != "" || PlayerBlock is not { } block) return default;
        int x0 = Math.Clamp(Math.Min(from.X, to.X), 0, Map.Width - 1), x1 = Math.Clamp(Math.Max(from.X, to.X), 0, Map.Width - 1);
        int y0 = Math.Clamp(Math.Min(from.Y, to.Y), 0, Map.Height - 1), y1 = Math.Clamp(Math.Max(from.Y, to.Y), 0, Map.Height - 1);
        var pointer = new OriginalPointerCommands(); var none = new byte[0x40]; none[3] = 0xff;
        SkirmishActor? found = null;
        int? hits = pointer.SelectRectangle(x0, y0, x1, y1, block, PlayerChain.Select(a => a.Record),
            (layer, x, y) => Occupancy.Cells[(layer * Occupancy.Height + y) * Occupancy.Width + x],
            reference => (found = Find(reference)) is { Alive: true } unit && unit.Record.Length > 0x1b ? unit.Record : none,
            (_, _) => BinaryPrimitives.ReadUInt32LittleEndian(found!.Parameters.AsSpan(0x40)));
        return hits is { } count ? FinishSquad(block, count, pointer.PendingGroup) : default;
    }
    /// <summary>ADAPTER: a squad of the given units (Ctrl+A and Shift of the port, the original has only the box and the key Enter): the same marks as B616 leaves.</summary>
    public Picked FormSquad(IEnumerable<uint> ids)
    {
        var units = ids.Distinct().Select(Find).OfType<SkirmishActor>().Where(a => a.Team == 0 && a.Alive && !a.Structure && a.Record.Length > 0x1b).ToList();
        LogOrder("Squad", units.Select(u => u.Id));
        if (Paused || Outcome != "" || PlayerBlock is not { } block || units.Count == 0) return default;
        int at = OriginalAiSquads.Create(block, PlayerChain.Select(a => a.Record)); if (at < 0) return default;
        byte id = block[at + 1]; foreach (var unit in units) unit.Record[0x1b] = id;
        return FinishSquad(block, units.Count, id);
    }
    private Picked FinishSquad(byte[] block, int hits, byte id)
    {
        var done = OriginalPointerCommands.Finish(hits, id, block, PlayerChain.Select(a => (a.Id, a.Record)).ToList(), default, record => ActorOfRecord(record)!.Parameters);
        return new(done.Individual, hits >= 2 ? done.Group : (byte)0);
    }
    /// <summary>608E: the right button on a row of the group panel lets its units go (+1B = 0).</summary>
    public void LeaveSquad(IEnumerable<uint> ids)
    {
        var list = ids.ToArray(); LogOrder("SquadLeave", list);
        foreach (var unit in list.Select(Find).OfType<SkirmishActor>().Where(a => a.Team == 0 && a.Record.Length > 0x1b)) unit.Record[0x1b] = 0;
    }

    /// <summary>4DE0..4E06: 1F464, the squad goes to the cell (state 1, priority 80h); 1F078 leads it there in formation.</summary>
    public bool SquadMove(byte id, Vector2I cell)
    {
        LogOrder("SquadMove", null, id, cell.X, cell.Y);
        if (Paused || Outcome != "" || !Inside(cell)) return false;
        return Commit(id, new(9, 0x48, 0x4d50), cell, default);
    }
    /// <summary>4E40..4F98 for a group: 1F306, the squad holds the area of 10 × 10 cells around the target (state 2, priority 80h) and strikes the enemies there. The question about the war comes first, as for one unit.</summary>
    public bool SquadAttack(byte id, uint targetId)
    {
        LogOrder("SquadAttack", null, id, (int)targetId);
        if (Paused || Outcome != "" || Find(targetId) is not { } foe || IsHidden(foe) || HiddenDragon(foe) || !Attackable(foe)) return false;
        if (PlayerSquad(id).IsEmpty || !DeclareWarByOrder(foe)) return false;
        return Commit(id, new(9, 0x50, 0x4e40), foe.Cell, new(foe.Id, new((byte)foe.Cell.X, (byte)foe.Cell.Y)));
    }
    /// <summary>50F4 for a group: 1F62B, the state 9: the squad gathers in the 10 × 10 cells around the point (1ED87), then 1F476 sends one idle worker to a tree every 32 steps.</summary>
    public bool SquadTimber(byte id, Vector2I cell)
    {
        LogOrder("SquadTimber", null, id, cell.X, cell.Y);
        if (Paused || Outcome != "" || !(Rules.OldSurrender ? Harvestable(cell) : Inside(cell))) return false;   // the place itself is not tested
        return Commit(id, new(9, 0x58, 0x50f4), cell, default);
    }
    /// <summary>53D3 for a group: 1F71A, the state 10: 1F653 sends one idle worker into the mine every 32 steps while it has ore.</summary>
    public bool SquadMine(byte id, uint mineId)
    {
        LogOrder("SquadMine", null, id, (int)mineId);
        if (Paused || Outcome != "" || !MineForOrder(mineId, out var mine) || !mine.Alive) return false;
        return Commit(id, new(9, 0x60, 0x53d3), mine.Cell, new(mine.Id, new((byte)mine.Cell.X, (byte)mine.Cell.Y)));
    }
    /// <summary>52A6 for a group: 1FB9C with 96h, the state 5: the squad goes to the object and fights whom it meets there; no unit gets the order of the capture itself.</summary>
    public bool SquadCapture(byte id, uint targetId)
    {
        LogOrder("SquadCapture", null, id, (int)targetId);
        if (Paused || Outcome != "" || Find(targetId) is not { Alive: true } target || IsHidden(target)) return false;
        byte cl = PlayerObjectClass(target); if ((cl & 0x10) == 0 || (cl & 3) == 2) return false;
        return Commit(id, new(9, 0x70, 0x52a6), target.Cell, new(target.Id, new((byte)target.Cell.X, (byte)target.Cell.Y)));
    }
    private bool Commit(byte id, OriginalPointerCommands.Tool tool, Vector2I cell, OriginalPointerCommands.Destination target)
    {
        if (PlayerBlock is not { } block) return false;
        return OriginalPointerCommands.TryCommitSquadOrder(tool, block, id, new((byte)cell.X, (byte)cell.Y), target, new((byte)Map.Width, (byte)Map.Height));
    }
    /// <summary>ADAPTER: 1F3E9 before an order the port still gives to every member by itself (items, the workers of a mixed squad), so that the old order of the squad does not call them back.</summary>
    public void SquadIdle(byte id)
    {
        LogOrder("SquadIdle", null, id);
        if (PlayerBlock is not { } block || OriginalAiSquads.Find(block, id) is not (>= 0 and var at)) return;
        block[at + 2] = block[at + 4] = block[at + 5] = 0; block[at + 0x4b] = 0;
    }

    /// <summary>1E837, 1E83C for the block of the player. The commands the squads write into +14 are read by the units themselves (8227).
    /// ADAPTER: a worker forgets the job he would take up again (<see cref="SkirmishActor.LastJob"/>); the units no table of the original leads take the orders through those of the port.</summary>
    private void TickPlayerSquads(byte player)
    {
        if (PlayerBlock is not { } block || block[OriginalAiSquads.List] == 0) return;
        var before = PlayerChain.Where(a => a.Record[0x1b] != 0 && a.Alive).Select(a => (Unit: a, Order: OrderOf(a))).ToList();
        int turn = _aiSlot; _aiSlot = player;
        try { OriginalAiSquadSteps.Tick(block, _aiSquadWorld!); _aiStates!.Run(block); } finally { _aiSlot = turn; }
        TakeWritten(before);
    }
    /// <summary>The turn 1E7EA of the player's settlement while he is away (<see cref="PlayerLed"/>): <see cref="TurnOf"/>, whose orders reach his units as those of his squads do.</summary>
    private void LedTurn(byte player)
    {
        var before = PlayerChain.Where(a => !a.Structure && a.Alive).Select(a => (Unit: a, Order: OrderOf(a))).ToList();
        if (LedRandomForTest is { Count: > 0 } random) (_terrainCatalog.RandomIndex, _terrainCatalog.SecondaryIndex, _aiRandom3) = random.Dequeue();
        TurnOf(player); TakeWritten(before);
    }
    private void TakeWritten(List<(SkirmishActor Unit, (byte State, uint Target, ushort Point) Order)> before)
    {
        foreach (var (unit, order) in before)
        {
            var now = OrderOf(unit); if (now == order) continue;
            if (unit.Worker) { unit.LastJob = null; unit.Goal = unit.ResumeGoal = null; if (RecordLed(unit)) { unit.Target = now.Target; continue; } }
            else if (TakesOrders(unit)) { unit.Target = now.Target; unit.ResumeGoal = null; continue; }   // Target is the mirror of +1C
            unit.Record[0x14] = order.State; BinaryPrimitives.WriteUInt32LittleEndian(unit.Record.AsSpan(0x1c), order.Target);
            unit.Record[0x22] = (byte)order.Point; unit.Record[0x23] = (byte)(order.Point >> 8);
            switch (now.State & 0xf8)
            {
                case 0x40: Stop([unit.Id]); break;
                case 0x48: Move([unit.Id], new Vector2I((byte)now.Point, now.Point >> 8)); break;
                case 0x50 or 0x58 when !unit.Worker: Attack([unit.Id], now.Target); break;
            }
        }
    }
    private static (byte State, uint Target, ushort Point) OrderOf(SkirmishActor unit) =>
        (unit.Record[0x14], BinaryPrimitives.ReadUInt32LittleEndian(unit.Record.AsSpan(0x1c)), BinaryPrimitives.ReadUInt16LittleEndian(unit.Record.AsSpan(0x22)));
}
