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
    /// <summary>The block of the pool this mirror stored its route in (8071 writes +28 = block · 2), or -1.</summary>
    private int _block = -1;
    /// <summary>NOT the original (G194, LongRoutes): remaining waypoints past the first 125-step route block, loaded into the pool seamlessly on step 125 without pausing. Null in the port and pre-G194 images.</summary>
    [ImageDefault] private List<Vector2I>? _tail;
    public int Count { get; private set; }
    /// <summary>Total remaining steps across the current 125-step block and any queued tail chunks (G194).</summary>
    public int TotalCount => Count + (_tail is { Count: > 1 } t ? t.Count - 1 : 0);
    /// <summary>All steps were read by 7FA7 and the cursor stands on the terminator: the route is still allocated until the next call of 7FA7 releases it (8120).</summary>
    public bool AtTerminator { get; private set; }
    [ImageSkip] private Func<int>? _liveDel;   // G196
    [ImageSkip] private Func<Vector2I>? _peekDel;   // G196
    [ImageSkip] private Action? _clearDel;   // G196
    internal Func<int> LiveDelegate => _liveDel ??= Live;   // G196
    internal Func<Vector2I> PeekDelegate => _peekDel ??= Peek;   // G196
    internal Action ClearDelegate => _clearDel ??= Clear;   // G196
    public void Attach(OriginalRoutePool pool, byte[] record)
    {
        if (_pool != null) throw new InvalidOperationException("Route already attached");
        _pool = pool; _record = record; OriginalRoutePool.SetCursor(record, OriginalRoutePool.NoRoute);
    }
    public bool Set(IReadOnlyList<Vector2I> path, bool chain = false)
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
        _head = path[0]; Count = count; _block = (int)(OriginalRoutePool.Cursor(_record) / 2) & ~(OriginalRoutePool.BlockBytes - 1);
        if (chain && path.Count - 1 > PrefixSteps)
        {   // G194: keep remaining cells starting at path[PrefixSteps] so Advance/Dequeue loads the next 125-step chunk without stopping
            _tail = new List<Vector2I>(path.Count - PrefixSteps);
            for (int i = PrefixSteps; i < path.Count; i++) _tail.Add(path[i]);
        }
        return true;
    }
    /// <summary>The ported walk (70B0, state default: Put(r, 28h, FFFFFFFFh)) can release the cursor of the record without the object knowing: a count with no cursor is stale and becomes an empty route.</summary>
    public int Live()
    {
        if (Count > 0 && _pool != null && OriginalRoutePool.Cursor(_record) == OriginalRoutePool.NoRoute) { Count = 0; AtTerminator = false; _tail = null; }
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
        if (--Count == 0)
        {
            _pool.Release(_record);
            if (_tail is { Count: > 1 } tail && tail[0] == next) { _tail = null; Set(tail, chain: true); }   // G194
        }
        return next;
    }
    /// <summary>The step was read by the ported 7FA7, which moved the cursor of the record itself: the head moves, the route is released after the last step.</summary>
    public void Advance(Vector2I next)
    {
        _head = next;
        if (--Count == 0)
        {
            AtTerminator = true;
            if (_tail is { Count: > 1 } tail && tail[0] == next) { _tail = null; Set(tail, chain: true); }   // G194
        }
    }
    public void Clear()
    {
        // +28 is a union: the swing 93AD/93DF writes the target's coordinates there (two words, 93C6/93D5, 93F3/93FA) over the cursor without releasing the block, and A758 creates a record
        // with +28 = 0 (docs/record28-writers.md, G9). The mirror releases only the block it stored its route in; when +28 points elsewhere the route is forgotten and nothing is released
        // (20.12: a cursor 0 left by the swing released the block 0 of participant 0 while a militiaman of the player walked on it).
        if ((Count > 0 || AtTerminator) && OriginalRoutePool.Cursor(_record) is var cursor && cursor != OriginalRoutePool.NoRoute && cursor / 2 < (uint)_pool!.Bytes.Length && ((int)(cursor / 2) & ~(OriginalRoutePool.BlockBytes - 1)) == _block) _pool.Release(_record);
        Count = 0; AtTerminator = false; _block = -1; _tail = null;
    }
    public IEnumerator<Vector2I> GetEnumerator()
    {
        var cell = _head;
        uint cursor = Count == 0 ? OriginalRoutePool.NoRoute : OriginalRoutePool.Cursor(_record);
        for (int i = 0; i < Count; i++) { cell += Deltas[_pool!.Read(cursor + (uint)i)]; yield return cell; }
    }
    IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
}
