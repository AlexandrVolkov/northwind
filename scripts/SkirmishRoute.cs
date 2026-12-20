using System.Collections;
using Godot;
namespace Northwind;

/// <summary>Prototype adapter: native search prefixes in the original shared route pool.</summary>
public sealed class SkirmishRoute : IEnumerable<Vector2I>
{
    private static readonly Vector2I[] Deltas = [new(0,-1),new(1,-1),new(1,0),new(1,1),new(0,1),new(-1,1),new(-1,0),new(-1,-1)];
    // A terminal high nibble in byte 62 avoids the source writer's stale byte-63 low nibble.
    public const int PrefixSteps = 125;
    private OriginalRoutePool? _pool;
    private byte[] _record = [];
    private Vector2I _head;
    public int Count { get; private set; }
    /// <summary>All steps were read by 7FA7 and the cursor stands on the terminator: the route is still allocated until the next call of 7FA7 releases it (8120).</summary>
    public bool AtTerminator { get; private set; }
    public void Attach(OriginalRoutePool pool, byte[] record)
    {
        if (_pool != null) throw new InvalidOperationException("Route already attached");
        _pool = pool; _record = record; OriginalRoutePool.SetCursor(record, OriginalRoutePool.NoRoute);
    }
    public bool Set(IReadOnlyList<Vector2I> path)
    {
        Clear();
        if (path.Count < 2) return false;
        if (_pool == null) throw new InvalidOperationException("Route is not attached");
        int count = Math.Min(PrefixSteps, path.Count - 1);
        var directions = new byte[count + 1]; directions[count] = 8;
        for (int i = 0; i < count; i++)
        {
            int direction = Array.IndexOf(Deltas, path[i + 1] - path[i]);
            if (direction < 0) throw new ArgumentException("Route contains a nonadjacent step");
            directions[i] = (byte)direction;
        }
        if (!_pool.Allocate(_record, directions)) return false;
        _head = path[0]; Count = count; return true;
    }
    /// <summary>The ported walk (70B0, state default: Put(r, 28h, FFFFFFFFh)) can release the cursor of the record without the object knowing: a count with no cursor is stale and becomes an empty route.</summary>
    public int Live()
    {
        if (Count > 0 && _pool != null && OriginalRoutePool.Cursor(_record) == OriginalRoutePool.NoRoute) { Count = 0; AtTerminator = false; }
        return Count;
    }
    public Vector2I Peek()
    {
        if (Count == 0) throw new InvalidOperationException("Route is empty");
        return _head + Deltas[_pool!.Peek(_record)];
    }
    public Vector2I Dequeue()
    {
        var next = Peek(); _pool!.Consume(_record); _head = next;
        if (--Count == 0) _pool.Release(_record);
        return next;
    }
    /// <summary>The step was read by the ported 7FA7, which moved the cursor of the record itself: the head moves, the route is released after the last step.</summary>
    public void Advance(Vector2I next)
    {
        _head = next;
        if (--Count == 0) AtTerminator = true;
    }
    public void Clear()
    {
        // +28 is a union: the swing 93AD writes the target's coordinates there (two words, 93C6/93D5, 93F3/93FA) over the cursor without releasing the block, and other code reuses the field too.
        // 8071 allocates a block only in the region of the record's owner (+3 · 2000h bytes), so a value outside that region is not this record's cursor: the mirror forgets the route and releases
        // nothing (20.12: a horde worker with +28 = 0 released the block 0 of participant 0, and a militiaman of the player walking on it failed in SkirmishRoute.Peek; the original never releases from here).
        if ((Count > 0 || AtTerminator) && OriginalRoutePool.Cursor(_record) is var cursor && (cursor == OriginalRoutePool.NoRoute || cursor / 2 < (uint)_pool!.Bytes.Length && cursor / 2 / OriginalRoutePool.OwnerBytes == _record[3])) _pool.Release(_record);
        Count = 0; AtTerminator = false;
    }
    public IEnumerator<Vector2I> GetEnumerator()
    {
        var cell = _head;
        uint cursor = Count == 0 ? OriginalRoutePool.NoRoute : OriginalRoutePool.Cursor(_record);
        for (int i = 0; i < Count; i++) { cell += Deltas[_pool!.Read(cursor + (uint)i)]; yield return cell; }
    }
    IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
}
