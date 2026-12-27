using Godot;
namespace Northwind.Remake;

/// <summary>«Тревога»: every worker runs to the castle; the second press sends each of them back to his work. Who gets another order meanwhile is no longer counted.</summary>
public sealed class Alarm(SkirmishMain game)
{
    private sealed record Work(uint Mine, Vector2I Tree) { public bool Home; }
    private readonly Dictionary<uint, Work> _from = []; private Skirmish? _battle; private int _read; private long _next;
    public bool On { get; private set; }
    private void Forget() { if (_battle == game.Battle) return; _battle = game.Battle; _from.Clear(); On = false; _read = _battle.Journal.Count; _next = 0; }
    private static Vector2I Yard(SkirmishActor castle) => castle.Cell + new Vector2I(0, castle.Parameters[4] / 2 + 3);

    public List<RemakeState.Worker> Keep() { Forget(); return On ? [new(0, 0, 0, 0), .. _from.Select(w => new RemakeState.Worker(w.Key, w.Value.Mine, w.Value.Tree.X, w.Value.Tree.Y))] : []; }
    public void Restore(List<RemakeState.Worker> kept) { Forget(); On = kept.Count > 0; _next = 1; foreach (var w in kept.Where(w => w.Id != 0)) _from[w.Id] = new(w.Mine, new(w.X, w.Y)); }
    /// <summary>The answer tells what has been done; null: there is no castle.</summary>
    public string? Toggle()
    {
        Forget(); var b = game.Battle; if (b.Paused || b.Outcome != "") return null; if (On) return Back(b);
        if (b.PlayerCastle is not { Alive: true }) return null;
        var workers = b.Actors.Where(a => a is { Team: 0, Worker: true, Alive: true }).ToList(); if (workers.Count == 0) return "Рабочих нет"; On = true; _next = 0;
        AttackMove.LeaveSquads(b, workers); foreach (var a in workers) _from[a.Id] = JobOf(b, a); Tick(); return $"Тревога: рабочих у замка соберётся {workers.Count}";
    }
    private static Work JobOf(Skirmish b, SkirmishActor a) => a.LastJob switch
    {
        { Kind: WorkerJobKind.Mine } job => new(job.Id, default), { Kind: WorkerJobKind.Timber } job => new(0, job.Cell),
        _ => BitConverter.ToUInt32(a.Record, 0x32) is var mine && !Foreman.Idle(a) && b.Find(mine) is { Team: 0 } m && Skirmish.IsMine(m) ? new(mine, default) : new(0, default),
    };
    private string Back(Skirmish b)
    {
        Read(b); On = false; int sent = 0;
        foreach (var (id, work) in _from)
        {
            if (b.Find(id) is not { Alive: true, Team: 0 } a) continue; if (!b.CanFell(a)) { b.CarryLoad([id]); continue; }
            if (work.Mine != 0 ? b.WorkMine([id], work.Mine) : work.Tree != default && b.GatherTimber([id], work.Tree) > 0) sent++;
        }
        _from.Clear(); _read = b.Journal.Count; return $"Отбой: за работу {sent}";
    }
    private void Read(Skirmish b) { for (; _read < b.Journal.Count; _read++) foreach (uint id in AttackMove.Ordered(b, b.Journal[_read])) _from.Remove(id); }
    public void Tick()
    {
        Forget(); var b = game.Battle; if (!On) { _read = b.Journal.Count; return; }
        if (_next > 0) Read(b); if (b.Paused || b.Outcome != "" || b.UpdatesRun < _next || b.PlayerCastle is not { Alive: true } castle) return; bool first = _next == 0; _next = b.UpdatesRun + 18;
        var empty = new List<uint>();
        foreach (var (id, work) in _from)
        {
            if (b.Find(id) is not { Alive: true } a) continue;
            if (!b.CanFell(a)) { if (first) b.CarryLoad([id]); work.Home = false; }   // the load goes to the castle anyway
            else if (!work.Home) { work.Home = true; empty.Add(id); }
        }
        if (empty.Count > 0) b.Move(empty, Yard(castle)); _read = b.Journal.Count;
    }
}
