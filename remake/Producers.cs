using Godot;
namespace Northwind.Remake;

/// <summary>Several barracks at once and the repeated order. One building stays selected in the port, the others of its kind are only remembered here: an order goes to the one with the shortest queue.
/// Everything is given by the orders of the port, so the journal of the save has it; the team and the repeats themselves are not in a save.</summary>
public sealed class Producers(SkirmishMain game)
{
    private readonly List<uint> _team = [];
    private readonly Dictionary<uint, List<byte>> _repeats = [];   // what the building makes in turn
    private Skirmish? _battle; private int _read;

    private void Forget() { if (_battle == game.Battle) return; _battle = game.Battle; _team.Clear(); _repeats.Clear(); _read = _battle.Journal.Count; }
    private static int Queue(SkirmishActor p) => p.Record.AsSpan(0x22, 5).ToArray().Count(t => t != 0xff);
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
        var free = Team().Where(p => Queue(p) < 5).OrderBy(Queue).FirstOrDefault(); if (free == null || !game.Battle.OrderUnit(free, template)) return false;
        Start(free); return true;
    }
    private void Start(SkirmishActor p) { if ((p.Record[0x14] & 7) != 4 && (p.Record[0x14] & 0x40) == 0) game.Battle.StartProduction(p); }   // the original waits for «Построить»

    public List<RemakeState.Row> Keep() { Forget(); return [.. _repeats.Select(r => new RemakeState.Row(r.Key, [.. r.Value]))]; }
    public void Restore(List<RemakeState.Row> kept) { Forget(); foreach (var r in kept) _repeats[r.Id] = [.. r.Items]; }
    public bool Repeats(uint producer) => _battle == game.Battle && _repeats.ContainsKey(producer);
    /// <summary>The whole team makes what stands in its queues again and again; pressed once more it stops after the queue.</summary>
    public bool ToggleRepeat()
    {
        var team = Team(); ReadOrders(); if (team.Any(p => _repeats.ContainsKey(p.Id))) { foreach (var p in team) _repeats.Remove(p.Id); return true; }
        foreach (var p in team) if (p.Record.AsSpan(0x22, 5).ToArray().Where(t => t != 0xff).ToList() is { Count: > 0 } row) _repeats[p.Id] = row;
        return team.Any(p => _repeats.ContainsKey(p.Id));
    }
    /// <summary>A click on a picture of the queue takes this one order back.</summary>
    public bool Cancel(SkirmishActor producer, int slot)
    {
        ReadOrders(); if (slot is < 0 or > 4 || producer.Record[0x22 + slot] is var what && what == 0xff || !game.Battle.CancelOrderAt(producer, slot)) return false;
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
            if (Queue(p) >= 2) continue;   // one in work and one behind it: nothing is paid before its work begins
            byte next = row[0]; row.RemoveAt(0); row.Add(next); if (b.OrderUnit(p, next)) Start(p); else if (!b.Available(next)) { row.Remove(next); if (row.Count == 0) _repeats.Remove(id); }
        }
        _read = b.Journal.Count;
    }
}
