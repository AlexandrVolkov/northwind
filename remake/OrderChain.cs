using Godot;
namespace Northwind.Remake;

/// <summary>Orders one after another (Shift) and the patrol. A chain belongs to its units: they start the next step together, when the last of them has finished. Every step is an ordinary order of the port or «Идти с боем»,
/// so the journal of the save has it; the steps still ahead are not in a save.</summary>
public sealed class OrderChain(SkirmishMain game, AttackMove marches)
{
    public enum Kind { Walk, March, Strike, Timber, Mine }
    public sealed record Step(Kind Kind, Vector2I Cell, uint Target = 0);
    private const int Patience = 200, Longest = 32;   // updates without a step or a blow: about 11 s
    private sealed class Chain
    {
        public List<uint> Units = []; public List<Step> Steps = []; public bool Loop; public Step? Now;
        public long Since; public int Seen;
    }
    private readonly List<Chain> _chains = [];
    private readonly Dictionary<uint, string> _last = [];   // what the player ordered last: a unit that fights or runs after a beast by itself is not waited for
    private Skirmish? _battle; private int _read;

    public bool Has(uint id) => _battle == game.Battle && _chains.Any(c => c.Units.Contains(id));
    public bool Patrols(uint id) => _battle == game.Battle && _chains.Any(c => c.Loop && c.Units.Contains(id));
    /// <summary>The steps of the unit, the present one first.</summary>
    public List<Step> Ahead(uint id) => _battle == game.Battle && _chains.Find(c => c.Units.Contains(id)) is { } chain ? [.. chain.Steps] : [];

    private void Forget() { if (_battle == game.Battle) return; _battle = game.Battle; _chains.Clear(); _last.Clear(); _read = 0; ReadOrders(); }
    public List<RemakeState.Chain> Keep()
    { Forget(); return [.. _chains.Select(c => new RemakeState.Chain([.. c.Units], [.. c.Steps.Select(s => new RemakeState.Step((int)s.Kind, s.Cell.X, s.Cell.Y, s.Target))], c.Now == null ? -1 : c.Steps.IndexOf(c.Now), c.Loop))]; }
    public void Restore(List<RemakeState.Chain> kept)
    {
        Forget(); foreach (var c in kept) { var steps = c.Steps.Select(s => new Step((Kind)s.Kind, new(s.X, s.Y), s.Target)).ToList(); _chains.Add(new() { Units = [.. c.Units], Steps = steps, Now = c.Now >= 0 && c.Now < steps.Count ? steps[c.Now] : null, Loop = c.Loop, Since = game.Battle.UpdatesRun }); }
    }
    private List<SkirmishActor> Own(IEnumerable<uint> ids) => ids.Select(game.Battle.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false }).ToList();
    /// <summary>What a click of the right button there means for these units (the same choice as the port makes).</summary>
    public Step Meaning(IEnumerable<uint> ids, Vector2 world, Vector2I cell)
    {
        var b = game.Battle; var units = Own(ids); var target = game.Pick(world);
        if (target != null && Skirmish.IsMine(target) && target.Team == 0 && units.Any(a => a.Worker)) return new(Kind.Mine, cell, target.Id);
        if (target != null && b.Attackable(target)) return new(Kind.Strike, cell, target.Id);
        if (target == null && b.Fellable(cell) && units.Any(b.CanFell)) return new(Kind.Timber, cell);
        return new(Kind.Walk, cell);
    }
    /// <summary>Shift: the step comes after everything the units already do.</summary>
    public bool Add(IEnumerable<uint> ids, Step step)
    {
        Forget(); ReadOrders(); var units = Own(ids).Select(a => a.Id).ToList(); if (units.Count == 0 || game.Battle.Paused || !game.Battle.Inside(step.Cell)) return false;
        var chain = _chains.Find(c => c.Units.Count(Living) == units.Count && units.All(c.Units.Contains));
        if (chain == null)
        {
            // Another choice of units: they keep the steps all of them had.
            var old = _chains.Find(c => units.All(c.Units.Contains)); Leave(units);
            _chains.Add(chain = new Chain { Units = units, Steps = old != null ? [.. old.Steps] : [], Now = old?.Now, Loop = old?.Loop ?? false, Since = game.Battle.UpdatesRun });
        }
        if (chain.Steps.Count >= Longest || chain.Steps is [.., { Kind: Kind.Timber or Kind.Mine }]) return false;   // work has no end, nothing comes after it
        chain.Steps.Add(step); return true;
    }
    /// <summary>The units walk between their places and this one, fighting, until another order.</summary>
    public bool Patrol(IEnumerable<uint> ids, Vector2I cell)
    {
        Forget(); ReadOrders(); var units = Own(ids); if (units.Count == 0 || game.Battle.Paused || !game.Battle.Inside(cell)) return false;
        var home = units[units.Count / 2].Cell; if (!marches.Order(units.Select(a => a.Id), cell)) return false;
        Leave(units.Select(a => a.Id)); var there = new Step(Kind.March, cell);
        _chains.Add(new() { Units = [.. units.Select(a => a.Id)], Steps = [there, new(Kind.March, home)], Now = there, Loop = true, Since = game.Battle.UpdatesRun }); _read = game.Battle.Journal.Count; return true;
    }
    private bool Living(uint id) => game.Battle.Find(id) is { Alive: true, Team: 0 };
    private void Leave(IEnumerable<uint> ids) { foreach (uint id in ids) foreach (var c in _chains) c.Units.Remove(id); _chains.RemoveAll(c => c.Units.Count == 0); }

    /// <summary>Any order of the player ends the chain of its units. To be called before the other helpers give theirs.</summary>
    public void ReadOrders()
    {
        Forget(); var b = game.Battle;
        for (; _read < b.Journal.Count; _read++) { var e = b.Journal[_read]; var ids = AttackMove.Ordered(b, e).ToList(); foreach (uint id in ids) _last[id] = e.Op; if (_chains.Count > 0) Leave(ids); }
    }
    /// <summary>To be called after the others: their orders are not the player's.</summary>
    public void Tick()
    {
        Forget(); var b = game.Battle; if (_chains.Count == 0 || b.Paused || b.Outcome != "") { _read = b.Journal.Count; return; }
        foreach (var chain in _chains.ToList())
        {
            chain.Units.RemoveAll(id => !Living(id)); if (chain.Units.Count == 0) { _chains.Remove(chain); continue; }
            var units = Own(chain.Units); int seen = 0; foreach (var a in units) seen = HashCode.Combine(seen, a.Cell, a.Health, b.Find(a.Target)?.Health ?? 0);
            if (seen != chain.Seen) { chain.Seen = seen; chain.Since = b.UpdatesRun; }
            if (units.Any(a => Busy(b, a, chain.Now)) && b.UpdatesRun - chain.Since <= Patience) continue;
            // The step is done. A patrol comes to it again.
            if (chain.Now is { } done && chain.Steps.Remove(done) && chain.Loop) chain.Steps.Add(done with { });
            chain.Now = null;
            // A step that has become impossible is left out, and the next one is tried at the next update.
            if (chain.Steps.Count == 0) { _chains.Remove(chain); continue; }
            var next = chain.Steps[0]; chain.Since = b.UpdatesRun; chain.Now = next;
            if (!Give(b, units, next)) { if (!chain.Loop) { chain.Steps.Remove(next); chain.Now = null; } continue; }
            if (next.Kind is Kind.Timber or Kind.Mine) _chains.Remove(chain);
        }
        _read = b.Journal.Count;
    }
    private bool Busy(Skirmish b, SkirmishActor a, Step? now) => now?.Kind switch
    {
        Kind.March => marches.Marches(a.Id),
        Kind.Walk => a.Target == 0 ? a.Goal != null || a.Stepping : (a.Cell - now.Cell).Length() > 3,   // whoever has come may already fight
        Kind.Strike => b.Find(now.Target) is { Standing: true } foe && !Skirmish.IsHidden(foe),
        // What the player ordered before the chain: a walk and a fight are finished, the endless work of a worker is not waited for.
        _ => marches.Marches(a.Id) || _last.GetValueOrDefault(a.Id) switch { "Move" or "SquadMove" => a.Target == 0 && (a.Goal != null || a.Stepping), "Attack" or "SquadAttack" => a.Target != 0, _ => false },
    };
    /// <summary>The peace may have come after the order: the chain does not break it.</summary>
    private static bool AtWarOrBeast(Skirmish b, SkirmishActor foe) => (b.PlayerObjectClass(foe) & 3) != 2;
    private bool Give(Skirmish b, List<SkirmishActor> units, Step step)
    {
        var ids = units.Select(a => a.Id).ToList(); if (step.Kind == Kind.March) return marches.Order(ids, step.Cell);
        AttackMove.LeaveSquads(b, units);
        if (step.Kind == Kind.Strike) return b.Find(step.Target) is { Standing: true } foe && !b.HiddenFrom(foe, b.Rules.PlayerSlot) && AtWarOrBeast(b, foe) && b.Attack(ids, step.Target);
        if (step.Kind == Kind.Walk) return b.Move(ids, step.Cell) > 0;
        // The workers work, the others come along.
        var hands = units.Where(a => step.Kind == Kind.Mine ? a.Worker : b.CanFell(a)).Select(a => a.Id).ToList(); var rest = ids.Except(hands).ToList();
        bool taken = hands.Count > 0 && (step.Kind == Kind.Mine ? b.Find(step.Target) is { Alive: true } && b.WorkMine(hands, step.Target) : b.GatherTimber(hands, step.Cell) > 0);
        if (rest.Count > 0) taken |= b.Move(rest, step.Cell) > 0; return taken;
    }
}
