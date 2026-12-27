namespace Northwind.Remake;

/// <summary>The groups Ctrl+1…9. A group is only a list of units; a recall makes a squad of them with the port's own order, so the save journal holds it like any other squad.</summary>
public sealed class ControlGroups
{
    public const int Count = 9;
    private readonly HashSet<uint>[] _units = Enumerable.Range(0, Count).Select(_ => new HashSet<uint>()).ToArray();
    private readonly byte[] _squads = new byte[Count];
    private Skirmish? _world;

    /// <summary>The living units of the group 1…9. Another world (a new map, a load) starts without groups.</summary>
    public List<SkirmishActor> Members(Skirmish battle, int number)
    {
        if (_world != battle) { foreach (var units in _units) units.Clear(); Array.Clear(_squads); _world = battle; }
        return _units[number - 1].Select(battle.Find).OfType<SkirmishActor>().Where(a => a.Alive && a.Team == 0).ToList();
    }
    public List<uint[]> Keep(Skirmish battle) => [.. Enumerable.Range(1, Count).Select(n => Members(battle, n).Select(a => a.Id).ToArray())];
    public void Restore(Skirmish battle, List<uint[]> kept) { Members(battle, 1); for (int k = 0; k < Math.Min(Count, kept.Count); k++) _units[k].UnionWith(kept[k]); }
    /// <summary>Ctrl+number: the selected own units, or one own building, become the group.</summary>
    public bool Assign(SkirmishMain game, int number, IReadOnlyCollection<uint>? works = null)
    {
        Members(game.Battle, number);
        var own = game.Selection.Select(game.Battle.Find).OfType<SkirmishActor>().Where(a => a.Alive && a.Team == 0).Select(a => a.Id).ToList();
        if (own.Count == 0) return false;
        if (works is { Count: > 1 }) own = [.. works];   // several barracks
        _units[number - 1].Clear(); _units[number - 1].UnionWith(own); _squads[number - 1] = game.SelectedSquad;
        return true;
    }
    /// <summary>Shift+number: the selected own ones join the group.</summary>
    public bool Join(SkirmishMain game, int number)
    {
        var own = game.Selection.Select(game.Battle.Find).OfType<SkirmishActor>().Where(a => a.Alive && a.Team == 0).Select(a => a.Id).ToList();
        if (own.Count == 0) return false;
        if (Members(game.Battle, number) is [{ Structure: true }, ..] || own.Any(id => game.Battle.Find(id)!.Structure)) return Assign(game, number);   // a building stays alone
        _units[number - 1].UnionWith(own); _squads[number - 1] = 0; return true;
    }
    /// <summary>The number alone selects the group.</summary>
    public bool Recall(SkirmishMain game, int number)
    {
        var members = Members(game.Battle, number); if (members.Count == 0) return false;
        _squads[number - 1] = SelectUnits(game, members.Select(a => a.Id).ToList(), _squads[number - 1]);
        return true;
    }
    /// <summary>Selects the units; more than one become a squad. <paramref name="known"/> is taken again while it still holds exactly these units. Returns the squad or 0.</summary>
    public static byte SelectUnits(SkirmishMain game, IReadOnlyCollection<uint> ids, byte known = 0)
    {
        if (ids.Count == 1) { game.SelectOne(ids.First()); return 0; }
        if (known == 0 || !game.Battle.SquadMembers(known).Select(a => a.Id).ToHashSet().SetEquals(ids)) known = game.Battle.FormSquad(ids).Squad;
        if (known != 0) game.SelectSquad(known);
        return known;
    }
}
