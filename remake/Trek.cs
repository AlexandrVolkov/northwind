using Godot;
namespace Northwind.Remake;

/// <summary>«В поход»: the chosen men walk over one edge of the map to the neighbouring one, the leader goes last. Ordinary orders «Идти» to the cells of the edge: who comes to rest there leaves by the rule of the port (docs/campaign-transition.md).</summary>
public sealed class Trek(SkirmishMain game)
{
    /// <summary>A side of the map with a neighbour: the cells of the edge the leader can reach, the nearest by the way first.</summary>
    public sealed record Way(int Direction, int X, int Y, int Map, bool Known, List<Vector2I> Edge);
    public static readonly (int Direction, string Name)[] Sides = [(0, "На север"), (6, "На запад"), (2, "На восток"), (4, "На юг")];
    private const int Gate = 24, Second = 18, Patience = 15;   // cells, updates, seconds without a step
    public Action<string> Tell { get; set; } = _ => { };
    public List<Way> Ways { get; private set; } = [];
    public int Chosen { get; set; } = -1;
    /// <summary>The men of the window, the nearest to the leader first, and how many of them the way over the chosen edge takes.</summary>
    public List<SkirmishActor> Men { get; private set; } = [];
    public int Fits => Side is { } way ? game.Battle.RoomFor(Men, (byte)way.X, (byte)way.Y) : Men.Count;
    public Way? Side => Ways.Find(w => w.Direction == Chosen);

    private Skirmish? _battle; private int _read; private long _next, _still; private Way? _way; private List<uint> _units = []; private bool _last; private int _turn; private long _places;
    public bool Running => _battle == game.Battle && _way != null;
    public int Left => Running ? _units.Count : 0;

    /// <summary>For the window: the men from the selection and the sides.</summary>
    public bool Prepare()
    {
        var b = game.Battle; if (b.Hero is not { Alive: true } hero || game.CurrentPlace() == null) return false;
        Men = [.. game.Selection.Select(b.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false, Hero: false }).OrderBy(a => a.Position.DistanceSquaredTo(hero.Position)).ThenBy(a => a.Id)];
        Ways = FindWays(); if (Side is not { Edge.Count: > 0 }) Chosen = Ways.Find(w => w.Edge.Count > 0)?.Direction ?? -1; return true;
    }
    private List<Way> FindWays()
    {
        var b = game.Battle; var here = game.CurrentPlace()!.Value; var episode = CampaignEpisode.Load(); var reach = Reach(b); var ways = new List<Way>();
        foreach (var (direction, _) in Sides)
        {
            var (dx, dy) = OriginalCampaignExit.Steps[direction]; int x = here.X + dx, y = here.Y + dy, map = episode.MapAt(x, y); if (map == 0 || !MapAssets.Exists(map)) continue;
            ways.Add(new(direction, x, y, map, game.LeftPlaces.Contains((x, y)), [.. reach.Where(c => OriginalCampaignExit.Direction(c.X, c.Y, b.Map.Width, b.Map.Height) == direction && (b.TerrainByte(c) & 7) != 1).Take(Gate)]));
        }
        return ways;
    }
    /// <summary>The cells the leader can walk to, in the order of the way; other men are no walls.</summary>
    private static List<Vector2I> Reach(Skirmish b)
    {
        var hero = b.Hero; var seen = new HashSet<Vector2I> { hero.Cell }; var order = new List<Vector2I> { hero.Cell }; int area = b.Map.Width * b.Map.Height;
        bool Open(Vector2I c) => b.Inside(c) && (b.CanStand(hero, c) || b.ActorOf(b.Occupancy.Cells[area + c.Y * b.Map.Width + c.X]) is { Structure: false, Scenery: false });
        for (int k = 0; k < order.Count; k++) for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) if (order[k] + new Vector2I(x, y) is var next && !seen.Contains(next) && Open(next)) { seen.Add(next); order.Add(next); }
        return order;
    }
    /// <summary>The button «80 лучших» (31.12, Alexandr): the most experienced fighters of the whole army, half of them knights, the rest evenly by their kinds; the militia and the
    /// swordsmen (template 0 of the armies, the weakest) only when the others and the knights are too few. The order is the order of the departure, so that the transfer record (103EC) takes the best first.</summary>
    public const int BestCount = 80, KnightShare = BestCount / 2;
    public static bool Knight(SkirmishActor a) => a.Source.TemplateFile == "ARMY__02.DAT" && a.Source.TemplateIndex == 18;
    public static bool Infantry(SkirmishActor a) => a.Source.TemplateIndex == 0 && a.Source.TemplateFile is "ARMY__01.DAT" or "ARMY__02.DAT";
    public static int Experience(SkirmishActor a) => Math.Max(0, (int)(sbyte)a.Record[0x16]);
    public static List<SkirmishActor> PickBest(IEnumerable<SkirmishActor> army, int count = BestCount)
    {
        static List<SkirmishActor> Best(IEnumerable<SkirmishActor> men) => [.. men.OrderByDescending(Experience).ThenByDescending(a => a.Health).ThenBy(a => a.Id)];
        var men = army.Where(a => a is { Team: 0, Alive: true, Removed: false, Structure: false, Scenery: false, Worker: false, Hero: false, LegendName: null } && a.Source.TemplateName != "Забор").ToList();
        var knights = Best(men.Where(Knight)); var picked = knights.Take(Math.Min(KnightShare, count)).ToList();
        var others = men.Where(a => !Knight(a)).ToList();
        var kinds = others.Where(a => !Infantry(a)).GroupBy(a => (a.Source.TemplateFile, a.Source.TemplateIndex)).Select(g => new Queue<SkirmishActor>(Best(g)))
            .OrderByDescending(q => Experience(q.Peek())).ToList();
        while (picked.Count < count && kinds.Exists(q => q.Count > 0))   // by turns: one of each kind, the most experienced first
            foreach (var kind in kinds) if (picked.Count < count && kind.Count > 0) picked.Add(kind.Dequeue());
        picked.AddRange(knights.Skip(picked.Count(Knight)).Take(count - picked.Count));   // too few others: more knights,
        picked.AddRange(Best(others.Where(a => Infantry(a) && !picked.Contains(a))).Take(count - picked.Count));   // then the infantry left out
        return picked;
    }
    public void TakeBest() { Men = PickBest(game.Battle.Actors); }

    /// <summary>The button «Выступить».</summary>
    public bool Start()
    {
        var b = game.Battle; if (Side is not { Edge.Count: > 0 } way || b.Hero is not { Alive: true } hero) return false;
        var going = Men.Where(a => a.Alive && !a.Removed).Take(Fits).ToList(); AttackMove.LeaveSquads(b, going.Append(hero));
        _battle = b; _way = way; _units = [.. going.Select(a => a.Id)]; _last = false; _turn = 0; _next = 0; _still = b.UpdatesRun; _places = -1; _read = b.Journal.Count;
        Tell(going.Count > 0 ? $"В поход: {going.Count}, предводитель уходит последним" : "Предводитель уходит в поход"); return true;
    }
    private void End(string? why = null) { _way = null; _units = []; if (why != null) Tell(why); }
    public RemakeState.Trek? Keep() => Running ? new(_way!.Direction, [.. _units], _last) : null;
    public void Restore(RemakeState.Trek? kept)
    {
        End(); if (kept == null || game.CurrentPlace() == null || !game.Battle.Hero.Alive) return; Ways = FindWays(); if (Ways.Find(w => w.Direction == kept.Direction) is not { Edge.Count: > 0 } way) return;
        _battle = game.Battle; _way = way; _units = [.. kept.Units]; _last = kept.Last; _next = 0; _still = _battle.UpdatesRun; _places = -1; _read = _battle.Journal.Count;
    }

    public void Tick()
    {
        var b = game.Battle; if (_way == null) return; if (_battle != b || b == null || b.Outcome != "") { End(); return; }
        // Another order of the player: the man stays, and without the leader there is no march.
        for (; _read < b.Journal.Count; _read++) foreach (uint id in AttackMove.Ordered(b, b.Journal[_read])) { if (id == b.Hero.Id) { End("Поход отменён"); return; } _units.Remove(id); }
        if (b.Paused || b.UpdatesRun < _next) return; _next = b.UpdatesRun + Second;
        if (b.LeaderSent != null || b.LeaderExit || b.LeaderAway) { End(); return; }
        if (!b.Hero.Alive) { End("Предводитель пал, поход отменён"); return; }
        var left = _units.Select(b.Find).OfType<SkirmishActor>().Where(a => a is { Alive: true, Removed: false, Team: 0 }).ToList(); _units = [.. left.Select(a => a.Id)]; var hero = b.Hero; var way = _way;
        long places = left.Append(hero).Aggregate(17L, (sum, a) => sum * 31 + a.Cell.Y * 1000 + a.Cell.X); if (places != _places || left.Exists(a => a.Target != 0) || hero.Target != 0) { _places = places; _still = b.UpdatesRun; }
        bool stuck = b.UpdatesRun - _still > Patience * Second;
        if (!_last && (left.Count == 0 || stuck)) { if (left.Count > 0) Tell($"Не дошли до края: {left.Count}, предводитель уходит"); _last = true; _units = []; left = []; _still = b.UpdatesRun; stuck = false; }
        if (_last && stuck) { End("До края не дойти, поход остановлен"); _read = b.Journal.Count; return; }
        foreach (var a in left) if (Rests(a)) Send(b, a, way.Edge[_turn++ % way.Edge.Count]);
        if (Rests(hero)) { if (_last) Send(b, hero, way.Edge[_turn++ % Math.Min(8, way.Edge.Count)]); else if (WaitingCell(b, way) is { } wait && Far(hero.Cell, wait) > 3) Send(b, hero, wait); }
        _read = b.Journal.Count;
    }
    private static bool Rests(SkirmishActor a) => a is { Goal: null, Stepping: false, Target: 0 };
    private static void Send(Skirmish b, SkirmishActor a, Vector2I cell) => b.Move([a.Id], cell);
    private static int Far(Vector2I a, Vector2I b) => Math.Max(Math.Abs(a.X - b.X), Math.Abs(a.Y - b.Y));
    /// <summary>Beside the way out, six cells from the edge, so that he does not stand in the way.</summary>
    private static Vector2I? WaitingCell(Skirmish b, Way way)
    {
        var (dx, dy) = OriginalCampaignExit.Steps[way.Direction]; var at = way.Edge[0] - new Vector2I(dx, dy) * 6;
        for (int r = 0; r <= 5; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++) if (Math.Max(Math.Abs(x), Math.Abs(y)) == r && at + new Vector2I(x, y) is var cell && b.Inside(cell) && OriginalCampaignExit.Direction(cell.X, cell.Y, b.Map.Width, b.Map.Height) < 0 && (cell == b.Hero.Cell || b.CanStand(b.Hero, cell))) return cell;
        return null;
    }
}
