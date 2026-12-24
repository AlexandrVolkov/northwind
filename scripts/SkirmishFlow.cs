using Godot;
namespace Northwind;

public enum WorkerJobKind { Timber, Mine }
/// <summary>The last work order a worker was given (user, 22.11): the tree cell of a felling job or the mine of a mining job.</summary>
public sealed record WorkerJob(WorkerJobKind Kind, Vector2I Cell, uint Id);

/// <summary>Traffic around the buildings that work with units (docs/flow.md): units never stand in the way of a mine, a sawmill, the castle or a producer; a
/// produced unit steps away from the exit; a full exit is cleared by moving the unit that blocks it, one at a time; a worker that could not carry out its last
/// order tries it again after a pause. All of it is port adapters, not recovered original logic.</summary>
public sealed partial class Skirmish
{
    private static readonly string[] ServiceNames = ["Замок", "Казарма", "Лесопилка", "Шахта", "Завод", "Конюшня", "Шатер"];
    private readonly Dictionary<Vector2I, int> _serviceCells = [];
    private double _serviceBuiltAt = -10; private int _serviceActors = -1;
    public const double WorkerRetrySeconds = 6;
    /// <summary>The port adapters of docs/flow.md (user, 22.11): recruits step off the exit, a full exit is cleared, service rings, retry of worker jobs, the choice of trees. Off: the behaviour of the original, which the checks of the
    /// modes economy, production, population and skirmish keep (TestRunner switches <see cref="FlowDefault"/> off for them).</summary>
    public static bool FlowDefault { get; set; } = true;
    public bool FlowAdapters { get; set; } = FlowDefault;

    /// <summary>The ring of one cell around the footprint of each building that serves units: workers go to its sides, recruits come out of it.</summary>
    private void EnsureServiceZones()
    {
        if (Elapsed - _serviceBuiltAt < 1 && _serviceActors == Actors.Count) return;
        _serviceBuiltAt = Elapsed; _serviceActors = Actors.Count; _serviceCells.Clear();
        foreach (var b in Actors)
        {
            if (!b.Alive || !b.Structure || Array.IndexOf(ServiceNames, b.Source.TemplateName) < 0) continue;
            int fw = b.Parameters[3], fh = b.Parameters[4], left = b.Cell.X - fw / 2, top = b.Cell.Y - fh / 2;
            for (int y = top - 1; y <= top + fh; y++)
                for (int x = left - 1; x <= left + fw; x++)
                    if (x < left || x >= left + fw || y < top || y >= top + fh) _serviceCells[new(x, y)] = b.Team;
        }
    }
    /// <summary>The cell lies in the ring of a service building of the team.</summary>
    public bool IsServiceCell(Vector2I cell, int team) { if (!FlowAdapters) return false; EnsureServiceZones(); return _serviceCells.TryGetValue(cell, out var owner) && owner == team; }

    /// <summary>A unit that is doing nothing: it may be moved out of the way. Workers busy with a job (felling, mining, carrying) are not idle.</summary>
    private static bool IdleForFlow(SkirmishActor a) =>
        a.Alive && !a.Structure && !a.Stepping && a.Goal == null && (a.Target == 0 || a.Worker && a.Team == 0) && a.Route.Count == 0
        && (!a.Worker || (a.GatherTree == null && !a.MineJob && a.Record[0x31] == 0 && a.PreferredMill == 0 && (a.Team != 0 || (a.Record[0x14] & 0x47) == 0)));   // +14: a worker of the player led by its record

    /// <summary>The nearest cell to <paramref name="from"/> (at least <paramref name="minDistance"/> away from <paramref name="avoid"/>) where the unit can stand outside every service ring.</summary>
    private Vector2I? ParkingCell(SkirmishActor actor, Vector2I from, int radius, Vector2I? avoid = null, int minDistance = 0)
    {
        EnsureServiceZones();
        for (int r = 1; r <= radius; r++)
            for (int dy = -r; dy <= r; dy++)
                for (int dx = -r; dx <= r; dx++)
                {
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != r) continue;
                    var c = from + new Vector2I(dx, dy);
                    if (!Inside(c) || _serviceCells.ContainsKey(c) || !CanStand(actor, c)) continue;
                    if (avoid is { } a && Math.Max(Math.Abs(c.X - a.X), Math.Abs(c.Y - a.Y)) < minDistance) continue;
                    return c;
                }
        return null;
    }

    /// <summary>Another worker is already felling this tree.</summary>
    private bool TreeTakenByOther(SkirmishActor worker, Vector2I cell) =>
        FlowAdapters && Actors.Any(w => w != worker && w.Alive && w.Worker && (w.HarvestPrepared && w.GatherTree == cell || Felling(w) && TreeOf(w) == cell));
    /// <summary>The tree of the order 50F4 / 1F476 in +32/+33.</summary>
    public static Vector2I TreeOf(SkirmishActor worker) => new(worker.Record[0x32], worker.Record[0x33]);
    /// <summary>An empty worker with the order to fell or in the state 3 (84AA).</summary>
    public bool HasTimberOrder(SkirmishActor actor) => actor.Worker && actor.Alive && EmptyWorkerScript(actor) && ((actor.Record[0x14] & 0x78) == 0x58 || (actor.Record[0x14] & 0x47) == 3);
    /// <summary>A worker, empty or with ore, with the order of the mine or in the state 4 (86B6).</summary>
    public bool HasMineOrder(SkirmishActor actor) => actor.Worker && actor.Alive && OreScript(actor) && ((actor.Record[0x14] & 0x78) == 0x60 || (actor.Record[0x14] & 0x47) == 4);
    /// <summary>The phase 2 of 84AA (8560): the worker stands at its tree and fells it.</summary>
    private bool Felling(SkirmishActor actor) => EmptyWorkerScript(actor) && (actor.Record[0x14] & 0x47) == 3 && (actor.Record[0x15] & 15) == 2;
    /// <summary>The template of the unit has the order «Рубить лес» (the empty worker 7F5).</summary>
    public bool CanFell(SkirmishActor actor) => actor.Worker && EmptyWorkerScript(actor);
    /// <summary>The two flow adapters of the player's workers (user, 22.11; docs/flow.md) in front of the unit's own step. Both only give the order of the original again: <see cref="WorkerRetryTick"/> after a pause without a job, and
    /// 58h with a neighbouring tree while the worker has not begun to fell its own and that one is gone, taken by another or without a free side.</summary>
    private void HelpWorker(SkirmishActor worker)
    {
        if (!FlowAdapters || worker.Team != 0) return;
        WorkerRetryTick(worker);
        if (!HasTimberOrder(worker) || Felling(worker)) return;
        var tree = TreeOf(worker);
        if (Harvestable(tree) && !TreeTakenByOther(worker, tree) && HasFreeApproach(worker, tree)) return;
        if (NearestFreeTree(worker, tree, 12) is { } next && next != tree) OrderWorker(worker, new(9, 0x58, 0x50f4), next);
    }

    /// <summary>A side of the tree where the worker can stand: one of the four neighbours, free of other units.</summary>
    private bool HasFreeApproach(SkirmishActor worker, Vector2I tree)
    {
        if (!FlowAdapters) return true;
        foreach (var d in new[] { Vector2I.Up, Vector2I.Down, Vector2I.Left, Vector2I.Right })
        {
            var n = tree + d;
            if (Inside(n) && (n == worker.Cell || CanStand(worker, n))) return true;
        }
        return false;
    }

    /// <summary>The nearest tree (by rings around <paramref name="around"/>, ties by the distance from the worker) that nobody fells and that has a free side to stand on
    /// (user, 22.11: a worker does not wait for one particular tree to become free, it fells the next one beside it).</summary>
    private Vector2I? NearestFreeTree(SkirmishActor worker, Vector2I around, int radius)
    {
        for (int r = 0; r <= radius; r++)
        {
            Vector2I? best = null; float bestDistance = float.MaxValue;
            for (int dy = -r; dy <= r; dy++)
                for (int dx = -r; dx <= r; dx++)
                {
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != r) continue;
                    var c = around + new Vector2I(dx, dy);
                    if (!Harvestable(c) || TreeTakenByOther(worker, c) || !HasFreeApproach(worker, c)) continue;
                    float d = ((Vector2)(c - worker.Cell)).LengthSquared();
                    if (d < bestDistance) { bestDistance = d; best = c; }
                }
            if (best != null) return best;
        }
        return null;
    }

    /// <summary>Points the worker at another tree near its current one; false when there is none in <paramref name="radius"/>.</summary>
    private bool SwitchTree(SkirmishActor worker, Vector2I around, int radius = 12)
    {
        if (!FlowAdapters) return false;
        if (NearestFreeTree(worker, around, radius) is not { } next) return false;
        worker.GatherTree = next; worker.HarvestPrepared = false; worker.Route.Clear(); worker.ReplanTimer = 0; worker.JobText = "Берёт соседнее дерево";
        return true;
    }

    /// <summary>Chance, in percent, that a felled tree kills another worker standing in its cell (user, 22.11: not at once, but with a probability of 1 %).</summary>
    public int TreeKillPercent { get; set; } = 1;
    /// <summary>A load is felled in the cell: another worker standing there is struck by the falling tree with the chance <see cref="TreeKillPercent"/>.</summary>
    private void FellOnWorkers(SkirmishActor chopper, Vector2I tree)
    {
        if (TreeKillPercent <= 0) return;
        foreach (var other in Actors.Where(a => a != chopper && a.Alive && a.Worker && a.Cell == tree).ToArray())
        {
            int roll = (_terrainCatalog.NextRandomByte() * 256 + _terrainCatalog.NextSecondaryByte()) % 100;
            if (roll >= TreeKillPercent) continue;
            other.Record[0x19] = 0; Kill(other);
            Log("Упавшее дерево убило рабочего.");
        }
    }

    /// <summary>The flow adapters the user asked for on 22.11 (docs/flow.md: the ring of the buildings is left, a neighbouring free tree instead of waiting) work for the units of the player with either AI; the units of the AI
    /// follow them only with the improved one, so the original AI is not changed.</summary>
    internal bool FlowHelps(SkirmishActor unit) => ImprovedAi || unit.Team == 0;
    private int _flowSweep;
    /// <summary>Once a second idle units that stand in the ring of their own service building walk to the nearest free cell outside every ring (three per sweep).</summary>
    private void TickFlow()
    {
        if (!FlowAdapters || (++_flowSweep % 18) != 0) return;
        EnsureServiceZones();
        int moved = 0;
        foreach (var unit in Actors.ToArray())
        {
            if (moved >= 3) break;
            if (!FlowHelps(unit) || !IdleForFlow(unit) || !_serviceCells.TryGetValue(unit.Cell, out var owner) || owner != unit.Team || IsAnimal(unit)) continue;
            if (ParkingCell(unit, unit.Cell, 8) is { } spot && OrderMove(unit, spot, 1)) moved++;
        }
    }

    /// <summary>A produced unit walks off the exit to a free cell a few steps away (and not into a ring) instead of standing in the doorway.</summary>
    private void RecruitStepsAway(SkirmishActor recruit, SkirmishActor producer)
    {
        if (!FlowAdapters) return;
        if (ParkingCell(recruit, recruit.Cell, 7, recruit.Cell, 3) is { } spot) OrderMove(recruit, spot, 1);
    }

    /// <summary>The exit is full: the idle unit that stands nearest to it walks away to a free cell at least three cells from the exit — one unit at a time,
    /// each retry of the producer moves the next.</summary>
    private void ClearExit(SkirmishActor producer, TemplateEntry template)
    {
        if (!FlowAdapters) return;
        var exit = RecruitExit(producer, template); var cell = new Vector2I((int)(exit.X >> 5), (int)(exit.Y >> 5));
        var blocker = Actors.Where(a => a.Team == producer.Team && IdleForFlow(a) && Math.Max(Math.Abs(a.Cell.X - cell.X), Math.Abs(a.Cell.Y - cell.Y)) <= 2)
            .OrderBy(a => (a.Cell - cell).LengthSquared()).FirstOrDefault();
        if (blocker == null) return;
        if (ParkingCell(blocker, cell, 12, cell, 3) is { } spot) OrderMove(blocker, spot, 1);
    }

    /// <summary>A worker that has no job any more keeps its last order: after a pause it takes it up again (a felled grove → the nearest trees, a mine that was
    /// full or busy → the same mine). A move order or Stop forgets the job.</summary>
    private void WorkerRetryTick(SkirmishActor worker)
    {
        if (!FlowAdapters) return;
        if (worker.Team != 0 || worker.LastJob is not { } job) return;
        bool idle = !worker.Stepping && worker.Goal == null && worker.Route.Count == 0 && worker.GatherTree == null && !worker.MineJob && worker.Record[0x31] == 0 && worker.PreferredMill == 0 && (worker.Record[0x14] & 0x47) == 0;
        if (!idle) { worker.IdleSince = -1; return; }
        if (worker.IdleSince < 0) { worker.IdleSince = Elapsed; return; }
        if (Elapsed - worker.IdleSince < WorkerRetrySeconds) return;
        worker.IdleSince = Elapsed;
        if (job.Kind == WorkerJobKind.Mine) { WorkMine([worker.Id], job.Id); return; }
        var tree = job.Cell;
        if (!Harvestable(tree))
        {
            Vector2I? near = null;
            for (int r = 1; r <= 14 && near == null; r++)
                for (int dy = -r; dy <= r && near == null; dy++)
                    for (int dx = -r; dx <= r && near == null; dx++)
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) == r && Harvestable(job.Cell + new Vector2I(dx, dy))) near = job.Cell + new Vector2I(dx, dy);
            if (near == null) return;
            tree = near.Value;
        }
        GatherTimber([worker.Id], tree);
    }
}
