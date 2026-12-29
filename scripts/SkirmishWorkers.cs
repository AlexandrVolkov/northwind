using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>Work categories shown in the remake «Рабочие» distribution window (docs/remake.md, G191).</summary>
public enum WorkerRole { Timber, Gold, Metal, Build, Repair, Idle, Other }

/// <summary>Snapshot of the player's alive workers grouped by their current job.</summary>
public readonly record struct WorkerCounts(int Timber, int Gold, int Metal, int Build, int Repair, int Idle, int Total)
{
    public int Of(WorkerRole role) => role switch
    {
        WorkerRole.Timber => Timber,
        WorkerRole.Gold => Gold,
        WorkerRole.Metal => Metal,
        WorkerRole.Build => Build,
        WorkerRole.Repair => Repair,
        WorkerRole.Idle => Idle,
        _ => Math.Max(0, Total - Timber - Gold - Metal - Build - Repair - Idle),
    };
}

/// <summary>NOT the original (docs/remake.md, G191; off in the port): worker distribution counts and assignment helpers for the player's settlement.
/// Orders issued by the window use the existing journaled commands (GatherTimber, WorkMine, UseSkill, Stop), so saves and replays reproduce them exactly.</summary>
public sealed partial class Skirmish
{
    /// <summary>Maximum radius in cells searched around sawmills or the player's castle when assigning a worker to timber via «+» (выбрано Gemini, ждёт решения пользователя).</summary>
    public const int WorkerTreeReach = 64;

    [field: ImageDefault] public bool WorkerPanel { get; private set; }
    public void TakeWorkerPanel() { if (WorkerPanel) return; LogOrder("WorkerPanel", null); WorkerPanel = true; }

    /// <summary>Current role of a player worker, accounting for both live script state and orders issued on the current update before ObjectPass runs.</summary>
    public WorkerRole ClassifyWorker(SkirmishActor a)
    {
        if (a is not { Team: 0, Alive: true, Worker: true }) return WorkerRole.Other;
        if (a.Mending != 0) return WorkerRole.Repair;
        byte state = (byte)(a.Record[0x14] & 7), req = (byte)(a.Record[0x14] & 0xf8);
        if (state == 5) return WorkerRole.Build;
        if (a.Clearing && (a.LastJob is { Kind: WorkerJobKind.Timber } || state == 3 || req == 0x58)) return WorkerRole.Build;
        if (a.LastJob == null && (req == 0x40 || state == 0 && req == 0 && !a.Stepping && a.Goal == null && a.JobText == "Без задания")) return WorkerRole.Idle;
        if (a.Record[0x31] is 1 or 2 or 3)
            return a.Record[0x31] switch { 1 => WorkerRole.Gold, 2 => WorkerRole.Metal, _ => WorkerRole.Timber };
        if (a.LastJob is { } job)
        {
            if (job.Kind == WorkerJobKind.Timber) return WorkerRole.Timber;
            if (Find(job.Id) is { Alive: true } m && IsMine(m)) return m.Record[0x23] == 1 ? WorkerRole.Gold : WorkerRole.Metal;
        }
        if (state == 3 || req == 0x58) return WorkerRole.Timber;
        if (state == 4 || req == 0x60)
        {
            uint mineId = BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(0x32));
            if (mineId == 0) mineId = BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(0x1c));
            if (Find(mineId) is { Alive: true } m && IsMine(m)) return m.Record[0x23] == 1 ? WorkerRole.Gold : WorkerRole.Metal;
        }
        return state == 0 && !a.Stepping && a.Goal == null && a.JobText == "Без задания" ? WorkerRole.Idle : WorkerRole.Other;
    }

    /// <summary>Counts of all alive player workers by role.</summary>
    public WorkerCounts PlayerWorkerCounts()
    {
        int timber = 0, gold = 0, metal = 0, build = 0, repair = 0, idle = 0, total = 0;
        foreach (var a in Actors)
        {
            if (a is not { Team: 0, Alive: true, Worker: true }) continue;
            total++;
            switch (ClassifyWorker(a))
            {
                case WorkerRole.Timber: timber++; break;
                case WorkerRole.Gold: gold++; break;
                case WorkerRole.Metal: metal++; break;
                case WorkerRole.Build: build++; break;
                case WorkerRole.Repair: repair++; break;
                case WorkerRole.Idle: idle++; break;
            }
        }
        return new(timber, gold, metal, build, repair, idle, total);
    }

    /// <summary>Alive player workers currently in <paramref name="role"/>.</summary>
    public List<SkirmishActor> PlayerWorkersIn(WorkerRole role) =>
        [.. Actors.Where(a => a is { Team: 0, Alive: true, Worker: true } && ClassifyWorker(a) == role).OrderBy(a => a.Id)];

    /// <summary>Nearest finished player mine of ore kind <paramref name="ore"/> (1 gold, 2 metal) with ore remaining; prefers mines under <paramref name="crowdCap"/> assigned workers.</summary>
    public SkirmishActor? NearestPlayerMine(byte ore, int crowdCap = 8)
    {
        var home = PlayerHomePosition();
        var mines = Actors.Where(m => m is { Team: 0, Standing: true, ConstructionRemaining: <= 0 } && IsMine(m) && m.Record[0x23] == ore && BinaryPrimitives.ReadUInt32LittleEndian(m.Record.AsSpan(0x24)) > 0).ToList();
        if (mines.Count == 0) return null;
        int Assigned(SkirmishActor mine) => Actors.Count(a => a is { Team: 0, Alive: true, Worker: true } && ClassifyWorker(a) != WorkerRole.Idle && (a.LastJob is { Kind: WorkerJobKind.Mine } job ? job.Id == mine.Id : BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(0x32)) == mine.Id));
        var open = mines.Where(m => Assigned(m) < crowdCap).ToList();
        var pool = open.Count > 0 ? open : mines;
        return pool.OrderBy(m => m.Position.DistanceSquaredTo(home)).ThenBy(m => m.Id).First();
    }

    /// <summary>Nearest explored harvestable tree around the player's sawmills (or castle/hero when no sawmill stands yet).</summary>
    public Vector2I? NearestExploredTree(Func<Vector2I, bool> explored)
    {
        var anchors = Actors.Where(a => a is { Team: 0, Standing: true, ConstructionRemaining: <= 0 } && a.Index02 == SawmillIndex).Select(a => a.Cell).ToList();
        if (anchors.Count == 0)
        {
            var home = PlayerHomePosition();
            anchors.Add(new Vector2I(Math.Clamp((int)MathF.Floor(home.X / 32), 0, Map.Width - 1), Math.Clamp((int)MathF.Floor(home.Y / 32), 0, Map.Height - 1)));
        }
        Vector2I? best = null;
        int bestDist = int.MaxValue;
        foreach (var from in anchors)
        {
            for (int r = 1; r <= WorkerTreeReach && r < bestDist; r++)
            {
                for (int dy = -r; dy <= r; dy++)
                {
                    int step = Math.Abs(dy) == r ? 1 : 2 * r;
                    for (int dx = -r; dx <= r; dx += step)
                    {
                        var c = from + new Vector2I(dx, dy);
                        if (!Inside(c) || !Harvestable(c) || !explored(c)) continue;
                        best = c; bestDist = r;
                        goto NextAnchor;
                    }
                }
            }
        NextAnchor:;
        }
        return best;
    }

    /// <summary>Nearest damaged player catapult or ballista that can be repaired via FieldRepair.</summary>
    public SkirmishActor? NearestDamagedMachine()
    {
        if (!Rules.Skills || !HasLearned(Rules.PlayerSlot, SkillKind.FieldRepair)) return null;
        var home = PlayerHomePosition();
        return Actors.Where(a => a is { Team: 0, Alive: true, Structure: false } && a.Health < a.MaxHealth && a.Source.TemplateFile == "ARMY__02.DAT" && a.Source.TemplateIndex is 16 or 26)
            .OrderBy(a => a.Position.DistanceSquaredTo(home)).ThenBy(a => a.Id).FirstOrDefault();
    }

    /// <summary>Picks a player worker to assign to <paramref name="target"/>: nearest idle empty worker first, otherwise an empty worker from whichever other work role has the most workers.</summary>
    public SkirmishActor? PickWorkerFor(WorkerRole target, Vector2 near)
    {
        var idle = Actors.Where(a => a is { Team: 0, Alive: true, Worker: true } && CanFell(a) && ClassifyWorker(a) == WorkerRole.Idle)
            .OrderBy(a => a.Position.DistanceSquaredTo(near)).ThenBy(a => a.Id).FirstOrDefault();
        if (idle != null) return idle;

        WorkerRole[] donors = [WorkerRole.Timber, WorkerRole.Gold, WorkerRole.Metal, WorkerRole.Build, WorkerRole.Repair];
        WorkerRole? donor = null;
        int most = 0;
        foreach (var role in donors)
        {
            if (role == target) continue;
            int total = Actors.Count(a => a is { Team: 0, Alive: true, Worker: true } && ClassifyWorker(a) == role);
            if (total <= most) continue;
            if (!Actors.Any(a => a is { Team: 0, Alive: true, Worker: true } && CanFell(a) && ClassifyWorker(a) == role)) continue;
            most = total;
            donor = role;
        }
        if (donor is not { } from) return null;
        return Actors.Where(a => a is { Team: 0, Alive: true, Worker: true } && CanFell(a) && ClassifyWorker(a) == from)
            .OrderBy(a => a.Position.DistanceSquaredTo(near)).ThenBy(a => a.Id).FirstOrDefault();
    }

    /// <summary>Removes one worker from <paramref name="role"/> via the standard Stop command so they remain waiting for an order (respecting Foreman).</summary>
    public bool UnassignWorkerRole(WorkerRole role)
    {
        if (role is WorkerRole.Idle or WorkerRole.Other) return false;
        var chosen = Actors.Where(a => a is { Team: 0, Alive: true, Worker: true } && ClassifyWorker(a) == role)
            .OrderBy(a => CanFell(a) ? 0 : 1).ThenByDescending(a => a.Id).FirstOrDefault();
        if (chosen == null) return false;
        if (chosen.Record[0x1b] != 0) LeaveSquad([chosen.Id]);
        Stop([chosen.Id]);
        return true;
    }
}
