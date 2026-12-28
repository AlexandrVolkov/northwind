using Godot;
namespace Northwind.Remake;

/// <summary>«Идти с боем»: the units walk to a place and strike every enemy they see on the way. The remake only gives the orders «Идти» and «Атаковать» of the port, so the journal of the save has them all;
/// what is still ahead is not in a save: after a load the units finish the order they were on.</summary>
public sealed class AttackMove(SkirmishMain game)
{
    /// <summary>How far a unit looks for enemies, cells; how far it goes after one from the place where it saw him.</summary>
    public const int Sight = 8, Leash = 12;
    private const int Period = 6, Patience = 180;   // updates: about 0.3 s between two looks, 10 s for a blow or a step
    private sealed class March
    {
        public Vector2I Goal, Cell, From; public uint Foe; public int FoeHealth; public long Since;
        public readonly Dictionary<uint, long> GivenUp = [];
    }
    private readonly Dictionary<uint, March> _marches = [];
    private Skirmish? _battle; private int _read; private long _next;
    public bool Marches(uint id) => _marches.ContainsKey(id);

    public List<RemakeState.March> Keep() { Forget(); return [.. _marches.Select(m => new RemakeState.March(m.Key, m.Value.Goal.X, m.Value.Goal.Y, m.Value.From.X, m.Value.From.Y))]; }
    public void Restore(List<RemakeState.March> kept)
    { Forget(); foreach (var m in kept) if (game.Battle.Find(m.Id) is { } a) _marches[m.Id] = new() { Goal = new(m.X, m.Y), From = new(m.FromX, m.FromY), Cell = a.Cell, Since = game.Battle.UpdatesRun }; }
    /// <summary>The order for the units; false when none of them can walk there.</summary>
    public bool Order(IEnumerable<uint> ids, Vector2I cell)
    {
        Forget(); var b = game.Battle; if (b.Paused || b.Outcome != "") return false;
        var units = ids.Select(b.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false }).ToList(); if (units.Count == 0) return false;
        LeaveSquads(b, units);
        if (b.Move(units.Select(a => a.Id), cell) == 0) { _read = b.Journal.Count; return false; }
        foreach (var a in units) if (a.Goal is { } goal) _marches[a.Id] = new() { Goal = goal, Cell = a.Cell, From = a.Cell, Since = b.UpdatesRun }; else _marches.Remove(a.Id);
        _read = b.Journal.Count; _next = b.UpdatesRun; return true;
    }
    /// <summary>The old order of a squad would call its members back.</summary>
    public static void LeaveSquads(Skirmish b, IEnumerable<SkirmishActor> units)
    { foreach (byte squad in units.Where(a => a.Record.Length > 0x1b).Select(a => a.Record[0x1b]).Where(s => s != 0).Distinct().ToList()) b.SquadIdle(squad); }
    private void Forget() { if (_battle == game.Battle) return; _battle = game.Battle; _marches.Clear(); _read = _battle.Journal.Count; _next = 0; }

    /// <summary>Any other order of the player ends the march: the journal has every one of them.</summary>
    private void ReadOrders(Skirmish b)
    {
        for (; _read < b.Journal.Count; _read++) foreach (uint id in Ordered(b, b.Journal[_read])) _marches.Remove(id);
    }
    /// <summary>The units an entry of the journal gives something new to do.</summary>
    public static IEnumerable<uint> Ordered(Skirmish b, ReplayEvent e) => e.Op switch
    {
        "Move" or "Attack" or "Stop" or "GatherTimber" or "WorkMine" or "CarryLoad" or "OrderCapture" or "OrderLeaderBuild" or "OrderDig" or "Hold" => e.Ids,
        "SquadMove" or "SquadAttack" or "SquadTimber" or "SquadMine" or "SquadCapture" => b.SquadMembers((byte)e.Ints[0]).Select(a => a.Id),
        _ => [],
    };
    public void Tick()
    {
        Forget(); var b = game.Battle; if (_marches.Count == 0) { _read = b.Journal.Count; return; }
        ReadOrders(b); if (b.Paused || b.Outcome != "" || b.UpdatesRun < _next) return; _next = b.UpdatesRun + Period;
        var foes = b.Actors.Where(f => IsFoe(b, f)).ToList(); var strikes = new Dictionary<uint, List<uint>>();
        // What one volley of the shooters already takes from each enemy: the others look for somebody else.
        var volley = new Dictionary<uint, int>(); void Aim(SkirmishActor by, SkirmishActor at) { if (Shoots(by)) volley[at.Id] = volley.GetValueOrDefault(at.Id) + Fighter.Wound(by, at); }
        foreach (var (id, march) in _marches) if (march.Foe != 0 && b.Find(id) is { Alive: true } by && foes.Find(f => f.Id == march.Foe) is { } at) Aim(by, at);
        foreach (var (id, march) in _marches.ToList())
        {
            if (b.Find(id) is not { Alive: true } unit) { _marches.Remove(id); continue; }
            long now = b.UpdatesRun; var old = march.Foe == 0 ? null : foes.Find(f => f.Id == march.Foe);
            if (unit.Cell != march.Cell || old != null && old.Health != march.FoeHealth) { march.Cell = unit.Cell; march.FoeHealth = old?.Health ?? 0; march.Since = now; }
            bool stuck = now - march.Since > Patience;
            if (old != null && (stuck || Far(unit.Cell, march.From) > Leash)) { march.GivenUp[old.Id] = now + 2 * Patience; old = null; march.Since = now; stuck = false; }
            var foe = Nearest(unit, foes, march, now, volley);
            // A building waits while somebody dangerous is near.
            if (old != null && (foe == null || Weight(foe) >= Weight(old))) foe = old;
            if (foe != null)
            {
                if (foe.Id == march.Foe && unit.Target == foe.Id) continue;
                if (march.Foe == 0) march.From = unit.Cell;
                if (Shoots(unit) && old != null && old.Id != foe.Id) volley[old.Id] -= Fighter.Wound(unit, old); if (foe.Id != march.Foe) Aim(unit, foe);
                march.Foe = foe.Id; march.FoeHealth = foe.Health; march.Since = now;
                if (!strikes.TryGetValue(foe.Id, out var list)) strikes[foe.Id] = list = []; list.Add(id); continue;
            }
            bool fought = march.Foe != 0; march.Foe = 0;
            if (Far(unit.Cell, march.Goal) <= 1 || stuck) { _marches.Remove(id); continue; }
            if (fought || unit.Goal == null && unit.Target == 0 && !unit.Stepping) { march.From = unit.Cell; b.Move([id], march.Goal); }
        }
        foreach (var (foe, ids) in strikes) b.Attack(ids, foe);
        _read = b.Journal.Count;
    }
    /// <summary>An enemy the player sees and may strike without a word: at war with him, or a beast that hunts his people. A people at peace is none (class 2), whatever its man has in mind: the second order to strike it would declare a war.</summary>
    public bool IsFoe(Skirmish b, SkirmishActor f) => Threatens(b, f) && !Skirmish.HiddenDragon(f) && (b.Diplomacy.AtWar(b.Rules.PlayerSlot, f.Record[3]) || (b.PlayerObjectClass(f) & 3) != 2);
    /// <summary>Somebody the player sees who is at war with him or goes for one of his men, at peace too: the wounded leader keeps away from him.</summary>
    public bool Threatens(Skirmish b, SkirmishActor f) => f.Team != 0 && f.Standing && !Skirmish.IsHidden(f) && b.Attackable(f) && game.Explored(f.Cell) && !b.HiddenFrom(f, b.Rules.PlayerSlot)
        && (b.Diplomacy.AtWar(b.Rules.PlayerSlot, f.Record[3]) || f.Target != 0 && b.Find(f.Target) is { Team: 0 });
    /// <summary>Who strikes back comes first, then the workers, then the buildings.</summary>
    private static int Weight(SkirmishActor f) => f.Rules.Damage > 0 ? 0 : f.Structure ? 2 : 1;
    private static bool Shoots(SkirmishActor a) => Fighter.Range(a) > 1;
    private static int Far(Vector2I a, Vector2I b) => Math.Max(Math.Abs(a.X - b.X), Math.Abs(a.Y - b.Y));
    private static SkirmishActor? Nearest(SkirmishActor unit, List<SkirmishActor> foes, March march, long now, Dictionary<uint, int> volley) => foes
        .Where(f => Far(unit.Cell, f.Cell) <= Sight && !(march.GivenUp.TryGetValue(f.Id, out long until) && until > now))
        .OrderBy(Weight).ThenBy(f => Shoots(unit) && volley.TryGetValue(f.Id, out int wound) && wound >= Fighter.Life(f)).ThenBy(f => unit.Position.DistanceSquaredTo(f.Position)).ThenBy(f => f.Id).FirstOrDefault();
}
