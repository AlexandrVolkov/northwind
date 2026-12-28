using Godot;
namespace Northwind.Remake;

/// <summary>Buildings the player has marked before they can be begun: the workers cut the bushes on the place, the treasury saves for it, then the building is ordered like any other. The first marked is the first served.</summary>
public sealed class Plans(SkirmishMain game, Rebuild rebuild)
{
    public const int Most = 12; private const int Hands = 2, Turn = 9;   // workers for one place, updates
    private sealed record Hand(Rebuild.Lost Plan, uint Mine, Vector2I Tree);
    private readonly Dictionary<uint, Hand> _crew = []; private Skirmish? _battle; private int _read; private long _next;
    public Action<string> Tell { get; set; } = _ => { };
    public List<Rebuild.Lost> Places { get; private set; } = [];
    /// <summary>The alarm keeps the workers at the castle.</summary>
    public bool Rest { get; set; }

    private void Forget() { if (_battle == game.Battle) return; _battle = game.Battle; Places = []; _crew.Clear(); _read = _battle.Journal.Count; _next = 0; }
    public List<Rebuild.Lost> Keep() { Forget(); return [.. Places]; }
    public void Restore(List<Rebuild.Lost> kept) { Forget(); Places = [.. kept]; }
    public List<RemakeState.Hand> KeepCrew() { Forget(); return [.. _crew.Where(c => Places.Contains(c.Value.Plan)).Select(c => new RemakeState.Hand(c.Key, Places.IndexOf(c.Value.Plan), c.Value.Mine, c.Value.Tree.X, c.Value.Tree.Y))]; }
    public void RestoreCrew(List<RemakeState.Hand> kept) { Forget(); foreach (var h in kept.Where(h => h.Plan >= 0 && h.Plan < Places.Count)) _crew[h.Id] = new(Places[h.Plan], h.Mine, new(h.X, h.Y)); }
    public Rebuild.Lost? At(Vector2 world) => _battle == game.Battle ? Places.Find(p => rebuild.Bounds(p).HasPoint(world)) : null;
    private TemplateEntry Kind(Rebuild.Lost p) => p.Smithy ? game.Battle.TemplateOf(12) : game.Battle.TemplateOf(p.Template);
    /// <summary>The cells of the place that still wait for the workers.</summary>
    public List<Vector2I> Bushes(Rebuild.Lost p) => game.Battle.WantsClearing(Kind(p), p.Cell, out var bushes) ? bushes : [];
    /// <summary>What the marked place waits for, for the map.</summary>
    public string Waits(Rebuild.Lost p) => Bushes(p).Count > 0 ? _crew.Values.Any(h => h.Plan == p) ? "рабочие расчищают место" : "нужен рабочий, расчистить место" : game.Battle.MissingResources(rebuild.Price(p)) is { Length: > 0 } missing ? missing : "место занято";

    /// <summary>The click with a building in the hand where it cannot be begun at once; false: the place will not do for it later either.</summary>
    public bool Take(Vector2I cell)
    {
        Forget(); var b = game.Battle; if (game.PlacingLeader || game.MovingBuilding != null || game.PlacingTemplate is not { } template || !Rebuild.Kinds.Contains(template.TemplateIndex) || !game.Explored(cell) || Places.Count >= Most) return false;
        bool smithy = game.PlacingSmithy; int tower = template.TemplateIndex == 13 ? (int)game.PlacingTower : 0; string title = smithy ? "Кузница" : tower != 0 ? Skirmish.TowerName((TowerKind)tower) : template.Name;
        var plan = new Rebuild.Lost(template.TemplateIndex, tower, smithy, cell.X, cell.Y, title); bool clearing = b.WantsClearing(template, cell, out _);
        if (!clearing && (b.ProbeIndex(template.TemplateIndex, cell).Status != ConstructionPlacementStatus.Clear || b.MissingResources(rebuild.Price(plan)).Length == 0)) return false;
        if (template.TemplateIndex == 6 && b.MineDepositAt(cell).Count == 0) return false;
        var room = rebuild.Bounds(plan); Places.RemoveAll(p => rebuild.Bounds(p).Intersects(room)); Places.Add(plan); _next = 0; Tell($"{title}: {(clearing ? "рабочие расчистят место" : "построится, когда хватит запасов")}"); return true;
    }
    public void Drop(Rebuild.Lost p) { Places.Remove(p); Release(p); }

    private void Release(Rebuild.Lost p)
    {
        var b = game.Battle;
        foreach (var (id, hand) in _crew.Where(c => c.Value.Plan == p).ToList())
        {
            _crew.Remove(id); if (b.Find(id) is not { Alive: true, Team: 0 } a || !b.CanFell(a)) continue;
            if (hand.Mine != 0 ? !b.WorkMine([id], hand.Mine) : hand.Tree == default || b.GatherTimber([id], hand.Tree) == 0) b.Stop([id]);
        }
        _read = b.Journal.Count;
    }
    public void Tick()
    {
        Forget(); var b = game.Battle;
        for (; _read < b.Journal.Count; _read++) foreach (uint id in AttackMove.Ordered(b, b.Journal[_read])) _crew.Remove(id);   // the player has other work for him
        if (Places.Count == 0 || b.Paused || b.Outcome != "" || b.UpdatesRun < _next) return; _next = b.UpdatesRun + Turn;
        foreach (uint id in _crew.Keys.Where(id => b.Find(id) is not { Alive: true, Team: 0 }).ToList()) _crew.Remove(id);
        bool saving = false;
        foreach (var plan in Places.ToList())
        {
            var bushes = Bushes(plan); if (bushes.Count > 0) { if (!Rest) Clear(b, plan, bushes); continue; }
            Release(plan); if (saving) continue;
            if (b.MissingResources(rebuild.Price(plan)) is { Length: > 0 }) { saving = true; continue; }   // the later ones do not take what the first one waits for
            if (rebuild.Order(plan) == null) { Places.Remove(plan); Tell($"Строится: {plan.Title}"); game.InterfaceSound(SkirmishMain.SiteSound); }
        }
        _read = b.Journal.Count;
    }
    private void Clear(Skirmish b, Rebuild.Lost plan, List<Vector2I> bushes)
    {
        var mine = _crew.Where(c => c.Value.Plan == plan).Select(c => c.Key).ToList(); int need = Math.Min(Hands, bushes.Count); var place = plan.Cell;
        if (mine.Count < need)
            foreach (var a in b.Actors.Where(a => a is { Team: 0, Worker: true, Alive: true } && b.CanFell(a) && !_crew.ContainsKey(a.Id)).OrderBy(a => Foreman.Idle(a) ? 0 : 1).ThenBy(a => a.Position.DistanceSquaredTo((Vector2)place * 32)).ThenBy(a => a.Id).Take(need - mine.Count).ToList())
            { _crew[a.Id] = a.LastJob switch { _ when Foreman.Idle(a) => new(plan, 0, default), { Kind: WorkerJobKind.Mine } job => new(plan, job.Id, default), { Kind: WorkerJobKind.Timber } job => new(plan, 0, job.Cell), _ => new(plan, 0, default) }; mine.Add(a.Id); }
        var busy = mine.Select(b.Find).OfType<SkirmishActor>().Where(a => b.HasTimberOrder(a) && bushes.Contains(Skirmish.TreeOf(a))).ToList(); var taken = busy.Select(Skirmish.TreeOf).ToHashSet();
        foreach (uint id in mine.Where(id => busy.TrueForAll(a => a.Id != id)))
            if (b.Find(id) is { } a) { var bush = bushes.OrderBy(c => taken.Contains(c) ? 1 : 0).ThenBy(c => c.DistanceSquaredTo(a.Cell)).First(); taken.Add(bush); b.GatherTimber([id], bush); }
        _read = b.Journal.Count;
    }
}
