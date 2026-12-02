using Godot;
namespace Northwind;

/// <summary>One event of the journal of a skirmish: the number of world updates run since the previous event (Op "Ticks", Ints[0]) or an order of the player (Move, Attack, Stop, GatherTimber,
/// DeliverTimber, Pause; Ids the selected units, Ints the numbers of the order).</summary>
public sealed record ReplayEvent(string Op, uint[] Ids, int[] Ints);

/// <summary>The saves of the port by replay (docs/port-saves.md, variant 3): the world is deterministic (tests DeterminismChecks), so the journal of the orders of the player between whole
/// updates restores it exactly. Orders given during an update (the AI) are not recorded: replaying the updates repeats them.</summary>
public sealed partial class Skirmish
{
    /// <summary>The journal is written while this is set (before the first update).</summary>
    public bool Recording { get; set; }
    public List<ReplayEvent> Journal { get; } = [];
    private bool _replaying, _inTick;

    private void LogOrder(string op, IEnumerable<uint>? ids, params int[] ints)
    {
        if (!Recording || _replaying || _inTick) return;
        Journal.Add(new ReplayEvent(op, ids?.ToArray() ?? [], ints));
    }

    private void LogTicks(int count)
    {
        if (!Recording || _replaying || count == 0) return;
        if (Journal.Count > 0 && Journal[^1].Op == "Ticks") Journal[^1] = Journal[^1] with { Ints = [Journal[^1].Ints[0] + count] };
        else Journal.Add(new ReplayEvent("Ticks", [], [count]));
    }

    /// <summary>Runs the journal on a fresh skirmish of the same data: the same updates and the same orders in the same order.</summary>
    public void Replay(IEnumerable<ReplayEvent> journal)
    {
        _replaying = true;
        try
        {
            double step = 1.0 / Rules.TicksPerSecond;
            foreach (var e in journal)
            {
                switch (e.Op)
                {
                    case "Ticks": for (int n = e.Ints[0]; n > 0 && Outcome == ""; n--) { _inTick = true; try { Tick(step); } finally { _inTick = false; } } break;
                    case "Move": Move(e.Ids, new Vector2I(e.Ints[0], e.Ints[1])); break;
                    case "Attack": Attack(e.Ids, (uint)e.Ints[0]); break;
                    case "Stop": Stop(e.Ids); break;
                    case "GatherTimber": GatherTimber(e.Ids, new Vector2I(e.Ints[0], e.Ints[1])); break;
                    case "DeliverTimber": DeliverTimber(e.Ids, (uint)e.Ints[0]); break;
                    case "GrantPeople": GrantPeople((uint)e.Ints[0]); break;
                    case "QueueWorker": QueueWorker(); break;
                    case "Pause": Paused = e.Ints[0] != 0; break;
                    default: throw new InvalidOperationException($"Unknown event of the journal: {e.Op}");
                }
            }
        }
        finally { _replaying = false; }
    }
}
