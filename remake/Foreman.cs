using Godot;
namespace Northwind.Remake;

/// <summary>The workers find their work themselves: whoever has stood idle for ten seconds goes back to what he did before, and when that is gone, to the nearest mine or forest. Ordinary orders of the port, so the journal of the save has them.
/// A worker told to stand («Стоять») stands, and so does one who has had no work yet: a new man waits for his first order.</summary>
public sealed class Foreman(SkirmishMain game, OrderChain chain, AttackMove marches)
{
    public const double Patience = 10;
    /// <summary>So many workers are enough for one mine: more of them only wait at its entry.</summary>
    public const int Crowd = 8;
    private const int Reach = 48;   // cells
    private readonly Dictionary<uint, (uint Mine, Vector2I Tree)> _jobs = [];
    private readonly Dictionary<uint, double> _idle = [];
    private readonly HashSet<uint> _told = [];
    /// <summary>The alarm keeps the workers at the castle.</summary>
    public bool Rest { get; set; }
    private Skirmish? _battle; private int _read; private long _next;

    /// <summary>The worker who has nothing to do (the counter over the small map shows the same ones).</summary>
    public static bool Idle(SkirmishActor a) => a is { Team: 0, Alive: true, Worker: true, Stepping: false, Goal: null, JobText: "Без задания" };
    /// <summary>The workers who serve the mine.</summary>
    public static int Hands(Skirmish b, SkirmishActor mine) => b.Actors.Count(a => a is { Team: 0, Alive: true, Worker: true } && !Idle(a) && (a.LastJob is { Kind: WorkerJobKind.Mine } job ? job.Id == mine.Id : BitConverter.ToUInt32(a.Record, 0x32) == mine.Id));
    public static uint Stock(SkirmishActor mine) => BitConverter.ToUInt32(mine.Record, 0x24);

    private void Forget() { if (_battle == game.Battle) return; _battle = game.Battle; _jobs.Clear(); _idle.Clear(); _told.Clear(); _read = 0; _next = 0; }
    public RemakeState.Work Keep() { Forget(); ReadOrders(game.Battle); return new([.. _jobs.Select(j => new RemakeState.Worker(j.Key, j.Value.Mine, j.Value.Tree.X, j.Value.Tree.Y))], [.. _told]); }
    /// <summary>The journal names squads, and who was in them then is known no longer: the save tells it.</summary>
    public void Restore(RemakeState.Work? kept)
    {
        Forget(); if (kept == null) return; _jobs.Clear(); _told.Clear(); _told.UnionWith(kept.Told); _read = game.Battle.Journal.Count; foreach (var w in kept.Jobs) _jobs[w.Id] = (w.Mine, new(w.X, w.Y));
    }
    public void Tick()
    {
        Forget(); var b = game.Battle; ReadOrders(b);
        if (Rest) { _idle.Clear(); return; } if (!RemakeSettings.On("work") || b.Paused || b.Outcome != "" || b.UpdatesRun < _next) return; _next = b.UpdatesRun + 9;
        foreach (var a in b.Actors.Where(a => a is { Team: 0, Worker: true }).ToList())
        {
            if (!Idle(a) && !Stranded(b, a) || _told.Contains(a.Id) || chain.Has(a.Id) || marches.Marches(a.Id)) { _idle.Remove(a.Id); continue; }
            if (!_jobs.ContainsKey(a.Id) && b.CanFell(a)) { _idle.Remove(a.Id); continue; }   // a man who has never had work waits for an order (the user, 28.12)
            if (!_idle.TryGetValue(a.Id, out double since)) { _idle[a.Id] = b.Elapsed; continue; }
            if (b.Elapsed - since < Patience) continue;
            _idle[a.Id] = b.Elapsed; Employ(b, a);
        }
        _read = b.Journal.Count;
    }
    private void ReadOrders(Skirmish b)
    {
        for (; _read < b.Journal.Count; _read++)
        {
            var e = b.Journal[_read]; var ids = AttackMove.Ordered(b, e);
            foreach (uint id in ids)
            {
                _idle.Remove(id); if (e.Op == "Stop") _told.Add(id); else _told.Remove(id);
                if (e.Op is "WorkMine" or "SquadMine") _jobs[id] = ((uint)e.Ints[^1], default); else if (e.Op is "GatherTimber" or "SquadTimber") _jobs[id] = (0, new(e.Ints[^2], e.Ints[^1]));
            }
        }
    }
    /// <summary>He waits with empty hands for the ore of a mine that has none left.</summary>
    private static bool Stranded(Skirmish b, SkirmishActor a) => (a.Record[0x14] & 7) == 4 && a.Record[0x31] == 0 && a.LastJob is { Kind: WorkerJobKind.Mine } job && b.Find(job.Id) is var mine && (mine == null || Stock(mine) == 0);
    private bool Employ(Skirmish b, SkirmishActor a)
    {
        if (!b.CanFell(a)) return b.CarryLoad([a.Id]);   // he still has a load
        var before = _jobs.GetValueOrDefault(a.Id); var mines = b.Actors.Where(m => m is { Team: 0, Standing: true, ConstructionRemaining: <= 0 } && Skirmish.IsMine(m) && Stock(m) > 0).ToList();
        if (before.Mine != 0 && mines.Exists(m => m.Id == before.Mine)) return b.WorkMine([a.Id], before.Mine);
        bool mill = b.Actors.Any(m => m is { Team: 0, Standing: true, ConstructionRemaining: <= 0 } && m.Source.TemplateName == "Лесопилка");
        Vector2I? tree = mill ? Tree(b, before.Tree != default ? before.Tree : a.Cell) : null; var mine = mines.Where(m => Hands(b, m) < Crowd).OrderBy(m => Far(a.Cell, m.Cell)).FirstOrDefault();
        bool forest = tree is { } t && (before.Tree != default || mine == null || Far(a.Cell, t) <= Far(a.Cell, mine.Cell));
        int job = forest ? b.GatherTimber([a.Id], tree!.Value) : mine != null && b.WorkMine([a.Id], mine.Id) ? 1 : 0; return job > 0;
    }
    private static int Far(Vector2I a, Vector2I b) => Math.Max(Math.Abs(a.X - b.X), Math.Abs(a.Y - b.Y));
    /// <summary>The nearest tree the player has seen.</summary>
    private Vector2I? Tree(Skirmish b, Vector2I from)
    {
        for (int r = 0; r <= Reach; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x += Math.Abs(y) == r ? 1 : Math.Max(1, 2 * r))
            if (from + new Vector2I(x, y) is var cell && b.Harvestable(cell) && game.Explored(cell)) return cell;
        return null;
    }
}
