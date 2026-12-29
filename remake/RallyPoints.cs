using Godot;
namespace Northwind.Remake;

/// <summary>The rally points of the producers: a new unit goes to the point by an order of the port, a new worker straight to the forest or into the mine. The save keeps the points.</summary>
public sealed class RallyPoints(SkirmishMain game)
{
    private readonly Dictionary<uint, Vector2I> _points = [];
    private readonly HashSet<uint> _known = [];
    private readonly Dictionary<uint, (Vector2I Point, int Tries)> _waiting = [];
    private Skirmish? _battle; private long _seen = -1;

    public static bool Produces(SkirmishActor? a) => a is { Team: 0, Alive: true, Structure: true, ConstructionRemaining: <= 0 } && a.Source.TemplateName is "Замок" or "Казарма" or "Конюшня" or "Завод";
    public Vector2I? Of(uint producer) => _battle == game.Battle && _points.TryGetValue(producer, out var point) ? point : null;
    /// <summary>Sets the point; a click on the building itself takes it away.</summary>
    public bool Set(SkirmishActor producer, Vector2I cell)
    {
        Forget(); if (!Produces(producer) || !game.Battle.Inside(cell)) return false;
        if (game.Battle.Bounds(producer).HasPoint((Vector2)cell * 32 + Vector2.One * 16)) _points.Remove(producer.Id); else _points[producer.Id] = cell;
        return true;
    }
    public List<RemakeState.Point> Keep() { Forget(); return [.. _points.Select(p => new RemakeState.Point(p.Key, p.Value.X, p.Value.Y))]; }
    public void Restore(List<RemakeState.Point> kept) { Forget(); foreach (var a in game.Battle.Actors) _known.Add(a.Id); foreach (var p in kept) _points[p.Id] = new(p.X, p.Y); }   // G191 Q07
    public void Clear(uint producer) => _points.Remove(producer);
    private void Forget()
    {
        if (_battle == game.Battle) return;
        _battle = game.Battle; _points.Clear(); _waiting.Clear(); _known.Clear(); _seen = -1; foreach (var a in _battle.Actors) _known.Add(a.Id);
    }
    public void Tick()
    {
        Forget(); var b = game.Battle; if (b.Paused || b.Outcome != "" || b.UpdatesRun == _seen) return; _seen = b.UpdatesRun;
        foreach (var a in b.Actors.Where(a => _known.Add(a.Id)).ToList())
        {
            if (a is not { Team: 0, Alive: true, Structure: false, Arrived: false }) continue;   // G191 Q07
            var home = b.Actors.Where(p => _points.ContainsKey(p.Id) && Produces(p) && b.Bounds(p).Grow(96).HasPoint(a.Position)).OrderBy(p => p.Position.DistanceSquaredTo(a.Position)).FirstOrDefault();
            if (home != null) _waiting[a.Id] = (_points[home.Id], 0);
        }
        foreach (var (id, (point, tries)) in _waiting.ToList())
        {
            if (b.Find(id) is not { Alive: true } unit || tries > 40 || game.Selection.Contains(id) && unit.Goal != null) { _waiting.Remove(id); continue; }
            if (Send(b, unit, point)) _waiting.Remove(id); else _waiting[id] = (point, tries + 1);
        }
    }
    private bool Send(Skirmish b, SkirmishActor unit, Vector2I point)
    {
        if (unit.Worker && b.CanFell(unit))
        {
            var centre = (Vector2)point * 32 + Vector2.One * 16;
            if (b.Actors.FirstOrDefault(m => m is { Team: 0, Alive: true, ConstructionRemaining: <= 0 } && Skirmish.IsMine(m) && b.Bounds(m).HasPoint(centre)) is { } mine && b.WorkMine([unit.Id], mine.Id)) return true;   // G191 Q06
            if (b.Fellable(point) && b.GatherTimber([unit.Id], point) > 0) return true;
        }
        return b.Move([unit.Id], point) > 0;
    }
}
