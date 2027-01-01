using Godot;
namespace Northwind.Remake;

/// <summary>Several barracks at once and the repeated order. One building stays selected in the port, the others of its kind are only remembered here: an order goes to the one with the shortest queue.
/// Everything is given by the orders of the port, so the journal of the save has it; the team and the repeats themselves are not in a save.</summary>
public sealed class Producers(SkirmishMain game)
{
    private readonly List<uint> _team = [];
    private readonly Dictionary<uint, List<byte>> _repeats = [];   // what the building makes in turn
    private readonly Dictionary<(uint Building, byte Kind), int> _wanted = [];   // so many of the kind the building keeps on the map
    private Skirmish? _battle; private int _read;

    private void Forget() { if (_battle == game.Battle) return; _battle = game.Battle; _team.Clear(); _repeats.Clear(); _wanted.Clear(); _next = 0; _read = _battle.Journal.Count; }
    private static int Queue(SkirmishActor p) => Skirmish.QueueCount(p);
    /// <summary>How many units the building makes at once.</summary>
    private int AtOnce(SkirmishActor p) => 1 + game.Battle.SideLinesOf(p);
    /// <summary>The buildings that take the orders: the selected one first, then the others of its team.</summary>
    public List<SkirmishActor> Team()
    {
        Forget(); if (game.Selection.Count != 1 || game.Battle.Find(game.Selection.Single()) is not { } lead || !RallyPoints.Produces(lead)) return [];
        return _team.Contains(lead.Id) ? [lead, .. _team.Where(id => id != lead.Id).Select(game.Battle.Find).OfType<SkirmishActor>().Where(a => RallyPoints.Produces(a) && a.Source.TemplateName == lead.Source.TemplateName)] : [lead];
    }
    public bool Select(IReadOnlyCollection<uint> ids)
    {
        Forget(); var own = ids.Select(game.Battle.Find).OfType<SkirmishActor>().Where(RallyPoints.Produces).ToList(); if (own.Count == 0) return false;
        _team.Clear(); _team.AddRange(own.Where(a => a.Source.TemplateName == own[0].Source.TemplateName).Select(a => a.Id)); game.SelectOne(_team[0]); return true;
    }
    /// <summary>A unit for the freest building of the team, at once in work.</summary>
    public bool Order(int template)
    {
        var free = Team().Where(p => Queue(p) < game.Battle.QueueLimit(p)).OrderBy(Queue).FirstOrDefault(); if (free == null || !game.Battle.OrderUnit(free, template)) return false;
        Start(free); return true;
    }
    private void Start(SkirmishActor p) { if ((p.Record[0x14] & 7) != 4 && (p.Record[0x14] & 0x40) == 0) game.Battle.StartProduction(p); }   // the original waits for «Построить»

    public List<RemakeState.Row> Keep() { Forget(); return [.. _repeats.Select(r => new RemakeState.Row(r.Key, [.. r.Value]))]; }
    public void Restore(List<RemakeState.Row> kept) { Forget(); foreach (var r in kept) _repeats[r.Id] = [.. r.Items]; }
    public const int MostWanted = 999;   // 01.01.2027, Alexandr: «убери лимит в 99… поставь 999»
    public List<RemakeState.Stock> KeepStocks() { Forget(); return [.. _wanted.Select(w => new RemakeState.Stock(w.Key.Building, w.Key.Kind, w.Value))]; }
    public void RestoreStocks(List<RemakeState.Stock> kept) { Forget(); foreach (var w in kept) _wanted[(w.Id, w.Kind)] = w.Count; }
    /// <summary>The number the building keeps, 0: it does not.</summary>
    public int Wanted(uint producer, int kind) => _battle == game.Battle ? _wanted.GetValueOrDefault((producer, (byte)kind)) : 0;
    /// <summary>The wheel over the picture of a unit: one more or one less for the selected building.</summary>
    public void Want(int kind, int change)
    {
        if (Team() is not [var lead, ..]) return; var key = (lead.Id, (byte)kind); int now = Math.Clamp(_wanted.GetValueOrDefault(key) + change, 0, MostWanted); if (now == 0) _wanted.Remove(key); else _wanted[key] = now;
    }
    /// <summary>Shift and a click on the picture of a unit (01.01.2027, Alexandr: «чтобы не скроллить… shift + клик — для максимального значения»): the building keeps
    /// <see cref="MostWanted"/>; once more, and it keeps none. Returns the number kept now.</summary>
    public int WantMost(int kind)
    {
        if (Team() is not [var lead, ..]) return 0; var key = (lead.Id, (byte)kind);
        if (_wanted.GetValueOrDefault(key) >= MostWanted) { _wanted.Remove(key); return 0; }
        _wanted[key] = MostWanted; return MostWanted;
    }
    /// <summary>The living units of the kind and those in the queues of all the buildings.</summary>
    public int Have(SkirmishActor producer, int kind)
    {
        var own = game.Battle.Actors.Where(a => a is { Team: 0, Alive: true }).ToList();
        return own.Count(a => !a.Structure && (kind == 10 ? a.Worker : a.Source.TemplateIndex == kind) && a.Source.TemplateFile == producer.Source.TemplateFile) + own.Where(RallyPoints.Produces).Sum(p => game.Battle.Orders(p).Count(o => o.Template == kind));
    }
    /// <summary>A building with an empty queue fills the gaps, the kind that lacks most first.</summary>
    private void FillStocks(Skirmish b)
    {
        foreach (var place in _wanted.GroupBy(w => w.Key.Building).ToList())
        {
            if (b.Find(place.Key) is not { Alive: true, Team: 0 } p) { foreach (var w in place.ToList()) _wanted.Remove(w.Key); continue; }
            if (!RallyPoints.Produces(p) || p.ConstructionRemaining > 0 || Queue(p) >= AtOnce(p)) continue;
            foreach (var (kind, _) in place.Select(w => (w.Key.Kind, Gap: w.Value - Have(p, w.Key.Kind))).Where(w => w.Gap > 0).OrderByDescending(w => w.Gap).ToList()) if (b.CanAfford(b.TemplateOf(kind)) && b.OrderUnit(p, kind)) { Start(p); break; }
        }
    }
    public bool Repeats(uint producer) => _battle == game.Battle && _repeats.ContainsKey(producer);
    /// <summary>The whole team makes what stands in its queues again and again; pressed once more it stops after the queue.</summary>
    public bool ToggleRepeat()
    {
        var team = Team(); ReadOrders(); if (team.Any(p => _repeats.ContainsKey(p.Id))) { foreach (var p in team) _repeats.Remove(p.Id); return true; }
        foreach (var p in team) if (game.Battle.Orders(p).Select(o => o.Template).ToList() is { Count: > 0 } row) _repeats[p.Id] = row;
        return team.Any(p => _repeats.ContainsKey(p.Id));
    }
    /// <summary>A click on a picture of the queue takes this one order back.</summary>
    public bool Cancel(SkirmishActor producer, int place)
    {
        ReadOrders(); byte what = game.Battle.Orders(producer).Where(o => o.Place == place).Select(o => o.Template).DefaultIfEmpty((byte)0xff).First(); if (what == 0xff || !game.Battle.CancelOrderAt(producer, place)) return false;
        if (_repeats.TryGetValue(producer.Id, out var row) && row.Remove(what) && row.Count == 0) _repeats.Remove(producer.Id);
        _read = game.Battle.Journal.Count; return true;
    }
    /// <summary>A new order joins the repeat of its building; «Отмена» ends it.</summary>
    private void ReadOrders()
    {
        Forget(); var b = game.Battle;
        for (; _read < b.Journal.Count; _read++)
        {
            var e = b.Journal[_read]; if (_repeats.Count == 0 || e.Ids is not [var id] || !_repeats.TryGetValue(id, out var row)) continue;
            if (e.Op is "Halt" or "Cancel") _repeats.Remove(id); else if (e.Op is "Order" or "Queue") row.Add((byte)e.Ints[0]);
        }
    }
    public void Tick()
    {
        ReadOrders(); var b = game.Battle; if (b.Paused || b.Outcome != "") return;
        foreach (var (id, row) in _repeats.ToList())
        {
            if (b.Find(id) is not { } p || !RallyPoints.Produces(p)) { _repeats.Remove(id); continue; }
            if (Queue(p) > AtOnce(p)) continue;   // one in work and one behind it: nothing is paid before its work begins
            byte next = row[0]; row.RemoveAt(0); row.Add(next); if (b.OrderUnit(p, next)) Start(p); else if (!b.Available(next)) { row.Remove(next); if (row.Count == 0) _repeats.Remove(id); }
        }
        if (_wanted.Count > 0 && b.UpdatesRun >= _next) { _next = b.UpdatesRun + 9; FillStocks(b); }
        _read = b.Journal.Count;
    }
    private long _next;
}
