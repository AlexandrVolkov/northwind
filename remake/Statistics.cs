using Godot;
namespace Northwind.Remake;

/// <summary>What every people has got, spent, made and lost on every map (the page «Статистика» of the journal). It listens to the ledger of the battle (<see cref="Skirmish.Booked"/>) and changes nothing there;
/// the save of the game keeps it (<see cref="RemakeState"/>).</summary>
public sealed class Statistics(SkirmishMain game, Action<LedgerLine> listener)
{
    /// <summary>The lines of the table of the stores: metal, wood, gold.</summary>
    public enum Row { Mined, Tax, Gifts, Wages, Army, Build, Repair, Research, Dead, Mutiny, Ruined, Taken }
    /// <summary>One people on one map. Units: how many were made, died, left with a mutiny and were taken by another people. Buildings: beaten down, pulled down by the owner, taken.</summary>
    public sealed class Tally
    {
        public int Map { get; set; }
        public int Slot { get; set; }
        public bool Mine { get; set; }
        public double Seconds { get; set; }
        public Dictionary<Row, long[]> Goods { get; set; } = [];
        public Dictionary<string, int[]> Units { get; set; } = [];
        public int[] Buildings { get; set; } = new int[3];
        public void Add(Row row, long metal, long wood, long gold)
        { if (!Goods.TryGetValue(row, out var sum)) Goods[row] = sum = new long[3]; sum[0] += metal; sum[1] += wood; sum[2] += gold; }
        public void Count(string unit, int column) { if (!Units.TryGetValue(unit, out var sum)) Units[unit] = sum = new int[4]; sum[column]++; }
        public long[] Of(Row row) => Goods.GetValueOrDefault(row) ?? [0, 0, 0];
    }
    /// <param name="Played">Seconds at the screen with the game open.</param>
    public sealed class Kept { public double Played { get; set; } public List<Tally> Tallies { get; set; } = []; }

    public Kept Counts { get; private set; } = new();
    private Skirmish? _battle; private int _map, _rebel = -1; private double _elapsed;

    public void Restore(Kept? kept) { Counts = kept ?? new(); Attach(game.Battle); }
    /// <summary>The leader comes back to a map: its counts go on, also for the time he was away.</summary>
    public void Reopen(Skirmish battle) => Attach(battle);
    private void Attach(Skirmish battle) { _battle = battle; _map = MapAssets.Current; _rebel = -1; _elapsed = battle.Elapsed; battle.Booked = listener; }
    public void Tick(double delta)
    {
        if (_battle != game.Battle) { Counts.Tallies.RemoveAll(t => t.Map == MapAssets.Current); Attach(game.Battle); }   // a map begun anew
        Counts.Played += delta; double now = _battle!.Elapsed; if (now > _elapsed) Of(_battle.Rules.PlayerSlot).Seconds += now - _elapsed; _elapsed = now;
    }
    private Tally Of(int slot)
    {
        if (Counts.Tallies.Find(t => t.Map == _map && t.Slot == slot) is { } known) return known;
        var fresh = new Tally { Map = _map, Slot = slot, Mine = slot == _battle!.Rules.PlayerSlot }; Counts.Tallies.Add(fresh); return fresh;
    }
    /// <summary>The unit counts by its name; the worker with a load is the same worker.</summary>
    private static string NameOf(SkirmishActor unit) => unit.Hero ? "Предводитель" : unit.Source.TemplateName;
    /// <summary>A man or a machine of the people, no thing, beast or phantom.</summary>
    private static bool Soldier(SkirmishActor a) => !a.Structure && !a.Scenery && Settled(a);
    private static bool Settled(SkirmishActor a) => a.Source.TemplateFile is "ARMY__01.DAT" or "ARMY__02.DAT";

    public void Write(LedgerLine line)
    {
        var of = Of(line.Slot);
        switch (line.Kind)
        {
            case LedgerKind.Mined: of.Add(Row.Mined, line.Metal, line.Wood, line.Gold); break;
            case LedgerKind.Tax: of.Add(Row.Tax, line.Metal, line.Wood, line.Gold); break;
            case LedgerKind.Found or LedgerKind.Tribute: of.Add(Row.Gifts, line.Metal, line.Wood, line.Gold); break;
            case LedgerKind.Wages: of.Add(Row.Wages, line.Metal, line.Wood, line.Gold); break;
            case LedgerKind.Army: of.Add(Row.Army, line.Metal, line.Wood, line.Gold); break;
            case LedgerKind.Build: of.Add(Row.Build, line.Metal, line.Wood, line.Gold); break;
            case LedgerKind.Repair: of.Add(Row.Repair, line.Metal, line.Wood, line.Gold); break;
            case LedgerKind.Research: of.Add(Row.Research, line.Metal, line.Wood, line.Gold); break;
            case LedgerKind.MutinyBegins: _rebel = line.Slot; of.Add(Row.Mutiny, -line.Metal, -line.Wood, -line.Gold); Of(line.Other).Add(Row.Gifts, line.Metal, line.Wood, line.Gold); break;
            case LedgerKind.MutinyEnds: _rebel = -1; break;
            case LedgerKind.Made: of.Count(NameOf(line.Actor!), 0); break;
            case LedgerKind.Lost or LedgerKind.Demolished or LedgerKind.Passed: Lose(of, line); break;
        }
    }
    private void Lose(Tally of, LedgerLine line)
    {
        var actor = line.Actor!; bool passed = line.Kind == LedgerKind.Passed, rebel = passed && line.Slot == _rebel;
        if (Soldier(actor)) { of.Count(NameOf(actor), rebel ? 2 : passed ? 3 : 1); of.Add(rebel ? Row.Mutiny : passed ? Row.Taken : Row.Dead, -line.Metal, -line.Wood, -line.Gold); return; }
        if (!actor.Structure || !Settled(actor)) return;
        of.Buildings[passed ? 2 : line.Kind == LedgerKind.Demolished ? 1 : 0]++;
        if (line.Kind != LedgerKind.Demolished) of.Add(passed ? Row.Taken : Row.Ruined, -line.Metal, -line.Wood, -line.Gold);
    }

    /// <summary>The counts of a people of this map (−1: the player), or of the player on all his maps.</summary>
    public Tally Sum(int slot, bool all)
    {
        var battle = game.Battle; int who = slot < 0 ? battle.Rules.PlayerSlot : slot; bool mine = who == battle.Rules.PlayerSlot; var sum = new Tally { Map = MapAssets.Current, Slot = who, Mine = mine };
        foreach (var t in Counts.Tallies.Where(t => mine && all ? t.Mine : t.Map == MapAssets.Current && t.Slot == who))
        {
            sum.Seconds += t.Seconds; foreach (var (row, g) in t.Goods) sum.Add(row, g[0], g[1], g[2]); for (int k = 0; k < 3; k++) sum.Buildings[k] += t.Buildings[k];
            foreach (var (unit, n) in t.Units) { if (!sum.Units.TryGetValue(unit, out var s)) sum.Units[unit] = s = new int[4]; for (int k = 0; k < 4; k++) s[k] += n[k]; }
        }
        return sum;
    }
    /// <summary>What the people has at this moment on this map.</summary>
    public (ResourceQuad Stores, Dictionary<string, int> Units, int Buildings) Now(int slot)
    {
        var b = game.Battle; int who = slot < 0 ? b.Rules.PlayerSlot : slot; var own = b.Actors.Where(a => a.Alive && a.Record[3] == who).ToList();
        return (who == b.Rules.PlayerSlot ? b.Resources : b.AiResources(who), own.Where(Soldier).GroupBy(NameOf).ToDictionary(g => g.Key, g => g.Count()), own.Count(a => a.Structure && Settled(a)));
    }
}
