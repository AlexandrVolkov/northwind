using Godot;
namespace Northwind;

/// <summary>NOT the original (docs/remake.md, asked for by the user, 28.12; off in the port): a man of the player who stands with his wood before the door of a sawmill too long takes it to the nearest other sawmill, and the player is told of
/// the jam. An order of the journal, so it works in the maps begun before it.</summary>
public sealed partial class Skirmish
{
    [field: ImageDefault] public bool MillDetours { get; private set; }
    public void TakeMillDetours() { if (MillDetours) return; LogOrder("MillDetours", null); MillDetours = true; _millLook = _wildTicks / MillLookUpdates; }
    /// <summary>A look every 128 updates (7 seconds); after five looks in the same cell (35 seconds) the man goes elsewhere.</summary>
    public const int MillLookUpdates = 128, MillPatience = 5;
    [ImageDefault] private long _millLook;
    /// <summary>For the alerts: how many jams there were, where the last one was and whether its men went to another sawmill.</summary>
    [field: ImageDefault] public int MillJams { get; private set; }
    [field: ImageDefault] public Vector2 MillJamAt { get; private set; }
    [field: ImageDefault] public bool MillJamDetoured { get; private set; }

    internal void DetourForTest(SkirmishActor worker, SkirmishActor mill) => Detour(worker, mill);
    /// <summary>He walks to a free cell before the door of <paramref name="mill"/>; there <see cref="WatchMills"/> gives him the order to bring his load, which takes it to the nearest sawmill.</summary>
    private bool Detour(SkirmishActor w, SkirmishActor mill)
    {
        var door = DoorGround(mill.Parameters, mill.Cell)!.Value; var centre = door.GetCenter();
        var spot = Enumerable.Range(0, 49).Select(k => centre + new Vector2I(k % 7 - 3, k / 7 - 3)).Where(c => Inside(c) && !door.HasPoint(c) && CanStand(w, c)).OrderBy(c => Apart(c, centre)).ThenBy(c => c.Y).ThenBy(c => c.X).Cast<Vector2I?>().FirstOrDefault();
        if (spot is not { } cell || !OrderMove(w, cell, 1)) return false;
        w.DetourMill = mill.Id; return true;
    }
    /// <summary>A sawmill that takes wood now (G188 Q02): not burnt below its working health (the handler at 286 refuses then) and not mending by the order of the player (its script stands in another state).</summary>
    private static bool Takes(SkirmishActor mill) => (sbyte)mill.Record[0x19] > (sbyte)mill.Parameters[0x46] && (mill.Record[0x14] & 7) == 0;
    private void WatchMills()
    {
        if (!MillDetours || _wildTicks / MillLookUpdates <= _millLook) return;
        _millLook = _wildTicks / MillLookUpdates; int me = Rules.PlayerSlot;
        foreach (var w in Actors.Where(a => a.DetourMill != 0).OrderBy(a => a.Id).ToList())
        {   // on the way to the other sawmill: there he brings his load
            if (!w.Alive || w.Record[0x31] != 3 || Find(w.DetourMill) is not { Alive: true } aim) { w.DetourMill = 0; continue; }
            if (w.Stepping || w.Goal != null) continue;
            // He stopped far from it (another order of the player, or no way): the detour is over and he is left as he is (G188 Q04, Q05).
            bool there = DoorGround(aim.Parameters, aim.Cell) is { } door && Apart(w.Cell, door.GetCenter()) <= 4;
            w.DetourMill = 0; if (there) WriteOrder(w, 0x60);
        }
        var mills = Actors.Where(a => a is { Alive: true, Structure: true, Demolished: false, OldRecord: false } && a.Record[3] == me && a.ConstructionRemaining <= 0 && a.Index02 == SawmillIndex && Takes(a) && DoorGround(a.Parameters, a.Cell) != null).ToList();
        if (mills.Count == 0) return;
        bool jam = false; SkirmishActor? jammed = null; bool detoured = false;
        foreach (var w in Actors.Where(a => a is { Alive: true, Worker: true } && a.Record[3] == me).OrderBy(a => a.Id).ToList())
        {
            var mill = w.Record[0x31] != 3 || (w.Record[0x14] & 7) != 4 || w.Record[0x1b] != 0 || w.Holding ? null : mills.FirstOrDefault(m => DoorGround(m.Parameters, m.Cell)!.Value.Grow(2).HasPoint(w.Cell));   // G191 Q03
            if (mill == null || w.DetourMill != 0 || w.Stepping || w.Cell != w.QueueCell) { w.QueueCell = w.Cell; w.QueueLooks = 0; continue; }
            if (++w.QueueLooks < MillPatience) continue;
            w.QueueLooks = 0; jam = true; jammed ??= mill;
            // The nearest other sawmill he can reach (G188 Q04: one behind the water does not end the search).
            foreach (var other in mills.Where(m => m != mill).OrderBy(m => Apart(m.Cell, w.Cell)).ThenBy(m => m.Id))
                if (Detour(w, other)) { detoured = true; break; }
        }
        if (!jam) return;
        MillJams++; MillJamAt = jammed!.Position; MillJamDetoured = detoured;
    }
}
