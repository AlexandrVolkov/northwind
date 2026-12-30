using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using Godot;

namespace Northwind;

/// <summary>NOT the original (docs/remake.md, G194; an order of the journal, off in the port): full-map terrain-aware A* pathfinding for long distances with seamless 125-step route chunk chaining
/// (<see cref="SkirmishRoute"/>). Short unobstructed routes within <see cref="LongDirectRange"/> still use the native contour search first; any longer or blocked route uses zero-allocation octile A*
/// respecting the unit's exact terrain mask, footprint, bridges, and buildings, with a static-terrain fallback when distant units temporarily plug a chokepoint.</summary>
public sealed partial class Skirmish
{
    /// <summary>Chebyshev distance up to which <c>LongRoutes</c> tries the fast native ±16 contour search first (выбрано Gemini, ждёт решения пользователя).</summary>
    public const int LongDirectRange = 16;

    /// <summary>True when the remake's long-range pathfinding and 125-step route chaining are enabled via the journal order <c>LongRoutes</c> (off in the pure port and in pre-G194 saves).</summary>
    [field: ImageDefault] public bool LongRoutes { get; private set; }

    public void TakeLongRoutes()
    {
        if (LongRoutes) return;
        LogOrder("LongRoutes", null);
        LongRoutes = true;
    }

    // Scratch A* buffers (reused across searches without GC allocations; never serialized into WorldImage).
    [ImageSkip] private int[]? _longStamp, _longClosed, _longG, _longParent;
    [ImageSkip] private (int F, int Cell)[]? _longHeap;
    [ImageSkip] private int _longRun;

    private static readonly int[] LongDx = [0, 1, 1, 1, 0, -1, -1, -1];
    private static readonly int[] LongDy = [-1, -1, 0, 1, 1, 1, 0, -1];
    private static readonly int[] LongStepCost = [10, 14, 10, 14, 10, 14, 10, 14];

    private List<Vector2I> SearchLongPath(SkirmishActor actor, Vector2I goal, Func<byte, byte, byte, bool> admit, Func<Vector2I, List<Vector2I>> nativePath)
    {
        var start = actor.Cell;
        if (start == goal) return [start];
        int cheb = Math.Max(Math.Abs(goal.X - start.X), Math.Abs(goal.Y - start.Y));
        // Keep the original adjacent-wall check: clicking an impassable neighbour cell does not walk around it.
        if (!Rules.OldMoveCell && cheb == 1 && !CanStand(actor, goal)) return [start];

        // 1. Short unobstructed moves: try the fast native contour search first.
        if (cheb <= LongDirectRange)
        {
            var native = nativePath(goal);
            if (native.Count > 1 && native[^1] == goal) return native;
        }

        // 2. Full-map terrain-aware A* using live admission (terrain + buildings + standing units).
        var path = RunLongAStar(actor, goal, admit, ignoreUnits: false, out bool reachedGoal);
        if (reachedGoal && path.Count > 1) return path;
        if (path.Count > 1 && Apart(path[^1], goal) <= 8) return path;

        // 3. Fallback when stationary mobile units plug a chokepoint far from goal: static terrain + buildings + bridges (keeping live admit for step 1).
        var fallback = RunLongAStar(actor, goal, admit, ignoreUnits: true, out bool fallbackReached);
        if (fallbackReached && fallback.Count > 1) return fallback;

        // If the goal itself is unwalkable (e.g., an enemy building footprint), take whichever search got closest to goal.
        if (fallback.Count > 1 && (path.Count <= 1 || Apart(fallback[^1], goal) < Apart(path[^1], goal))) return fallback;
        return path.Count > 1 ? path : [start];
    }

    private List<Vector2I> RunLongAStar(SkirmishActor actor, Vector2I goal, Func<byte, byte, byte, bool> admit, bool ignoreUnits, out bool reachedGoal)
    {
        reachedGoal = false;
        int w = Map.Width, h = Map.Height, area = w * h;
        int fw = actor.Parameters[3], fh = actor.Parameters[4];
        int ox = fw / 2, oy = fh / 2;
        int maxLeft = w - fw, maxTop = h - fh;
        var start = actor.Cell;
        int startIdx = start.Y * w + start.X, goalIdx = goal.Y * w + goal.X;

        if (_longStamp == null || _longStamp.Length != area)
        {
            _longStamp = new int[area];
            _longClosed = new int[area];
            _longG = new int[area];
            _longParent = new int[area];
            _longHeap = new (int, int)[area * 2 + 16];
            _longRun = 0;
        }
        int run = ++_longRun;
        if (run == int.MaxValue - 1)
        {
            Array.Clear(_longStamp); Array.Clear(_longClosed!);
            run = _longRun = 1;
        }

        var stamp = _longStamp; var closed = _longClosed!; var gScore = _longG!; var parent = _longParent!;
        var heap = _longHeap!;
        int heapCount = 0;

        void Push(int f, int cell)
        {
            if (heapCount == heap.Length) { Array.Resize(ref heap, heap.Length * 2); _longHeap = heap; }
            int i = heapCount++;
            while (i > 0)
            {
                int p = (i - 1) >> 1;
                if (heap[p].F <= f) break;
                heap[i] = heap[p]; i = p;
            }
            heap[i] = (f, cell);
        }
        int Pop()
        {
            int top = heap[0].Cell;
            var last = heap[--heapCount];
            int i = 0, half = heapCount >> 1;
            while (i < half)
            {
                int l = (i << 1) + 1, r = l + 1;
                int c = r < heapCount && heap[r].F < heap[l].F ? r : l;
                if (last.F <= heap[c].F) break;
                heap[i] = heap[c]; i = c;
            }
            if (heapCount > 0) heap[i] = last;
            return top;
        }

        static int Heuristic(int x, int y, int gx, int gy)
        {
            int dx = Math.Abs(gx - x), dy = Math.Abs(gy - y);
            int hi = dx > dy ? dx : dy, lo = dx > dy ? dy : dx;
            return hi * 10 + lo * 4;
        }

        bool goalPassable = PassableCell(actor, goal.X, goal.Y, ox, oy, fw, fh, maxLeft, maxTop, admit, ignoreUnits, start);

        stamp[startIdx] = run;
        gScore[startIdx] = 0;
        parent[startIdx] = -1;
        Push(Heuristic(start.X, start.Y, goal.X, goal.Y), startIdx);

        int bestIdx = startIdx;
        int bestDist = Math.Max(Math.Abs(goal.X - start.X), Math.Abs(goal.Y - start.Y));
        int bestG = 0;
        int gx = goal.X, gy = goal.Y;

        while (heapCount > 0)
        {
            int cur = Pop();
            if (closed[cur] == run) continue;
            closed[cur] = run;

            int cx = cur % w, cy = cur / w;
            if (cur == goalIdx) { bestIdx = cur; reachedGoal = true; break; }

            int dist = Math.Max(Math.Abs(gx - cx), Math.Abs(gy - cy));
            if (dist < bestDist || (dist == bestDist && gScore[cur] < bestG))
            {
                bestDist = dist; bestG = gScore[cur]; bestIdx = cur;
                if (!goalPassable && dist <= 1) { reachedGoal = true; break; }
            }

            int cg = gScore[cur];
            for (int d = 0; d < 8; d++)
            {
                int nx = cx + LongDx[d], ny = cy + LongDy[d];
                if ((uint)nx >= (uint)w || (uint)ny >= (uint)h) continue;
                int next = ny * w + nx;
                if (closed[next] == run) continue;
                if (!PassableCell(actor, nx, ny, ox, oy, fw, fh, maxLeft, maxTop, admit, ignoreUnits, start)) continue;

                int ng = cg + LongStepCost[d];
                if (stamp[next] != run || ng < gScore[next])
                {
                    stamp[next] = run;
                    gScore[next] = ng;
                    parent[next] = cur;
                    Push(ng + Heuristic(nx, ny, gx, gy), next);
                }
            }
        }

        if (bestIdx == startIdx) return [start];
        var rev = new List<Vector2I>();
        for (int p = bestIdx; p != -1; p = parent[p]) rev.Add(new Vector2I(p % w, p / w));
        rev.Reverse();
        return rev;
    }

    private bool PassableCell(SkirmishActor actor, int cx, int cy, int ox, int oy, int fw, int fh, int maxLeft, int maxTop,
        Func<byte, byte, byte, bool> admit, bool ignoreUnits, Vector2I start)
    {
        int left = cx - ox, top = cy - oy;
        if (left < 0 || top < 0 || left > maxLeft || top > maxTop) return false;
        // First step (cheb == 1) must always pass live admit (!= 0xff), otherwise 7FA7 immediately rejects it and loops Rebuild.
        if (!ignoreUnits || Math.Max(Math.Abs(cx - start.X), Math.Abs(cy - start.Y)) <= 1)
            return admit((byte)left, (byte)top, 0);
        return !FireStops(actor, new Vector2I(cx, cy)) && StaticPassable(actor, left, top, fw, fh);
    }

    /// <summary>Exact static terrain + bridge + structure passability (matches <see cref="OriginalMovementAdmission.ProbeArea"/> ignoring non-structure mobile units).</summary>
    internal bool StaticPassable(SkirmishActor actor, int left, int top, int fw, int fh)
    {
        int w = Map.Width, area = w * Map.Height, layer = actor.Record[0x0d] & 3;
        if (layer >= 3) return false;
        var cells = Map.Cells; var props = _properties; var occ = Occupancy.Cells; var tmpl = actor.Parameters;
        for (int y = top; y < top + fh; y++)
            for (int x = left; x < left + fw; x++)
            {
                int idx = y * w + x;
                uint r = occ[layer * area + idx];
                if (r != 0 && r != actor.Id)
                {
                    var other = _resolveMovement(r);
                    if ((BinaryPrimitives.ReadUInt32LittleEndian(other.Template.AsSpan(0x40)) & 8) != 0) return false;
                }
                int property = (int)(cells[idx] & 0xffff) * 8;
                if (property + 8 > props.Length) return false;
                byte terrain = props[property], value = tmpl[0x58 + (terrain & 15)];
                byte adjusted = (value & 128) != 0 ? (byte)(value & 127) : unchecked((byte)(value - (terrain >> 3)));
                if ((sbyte)adjusted > 0) continue;
                if (layer != 1 || occ[idx] == 0) return false;
                var support = _resolveMovement(occ[idx]);
                if ((BinaryPrimitives.ReadUInt32LittleEndian(support.Template.AsSpan(0x40)) & 2) == 0 ||
                    (sbyte)support.Record[0x19] <= (sbyte)support.Template[0x46] || support.Template[0x3f] < tmpl[0x3f]) return false;
            }
        return true;
    }

    /// <summary>For G194 checks: exposes native <see cref="OriginalRouteSearch"/> path directly for measuring baseline before/after LongRoutes.</summary>
    internal List<Vector2I> SearchPathForTest(SkirmishActor actor, Vector2I goal) => SearchPath(actor, goal);

    /// <summary>All cells statically passable for <paramref name="actor"/> that are 8-connected to a walkable ring around <paramref name="target"/> (G194: prevents Survival from spawning horsemen in isolated 3-cell forest pockets).</summary>
    internal bool[] StaticReachable(SkirmishActor actor, Vector2I target)
    {
        int w = Map.Width, h = Map.Height, fw = actor.Parameters[3], fh = actor.Parameters[4], ox = fw / 2, oy = fh / 2;
        int maxLeft = w - fw, maxTop = h - fh;
        var seen = new bool[w * h];
        var q = new Queue<int>();
        for (int r = 0; r <= 8 && q.Count == 0; r++)
            for (int dy = -r; dy <= r; dy++)
                for (int dx = -r; dx <= r; dx++)
                {
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != r) continue;
                    int sx = target.X + dx, sy = target.Y + dy, lx = sx - ox, ly = sy - oy;
                    if (lx < 0 || ly < 0 || lx > maxLeft || ly > maxTop) continue;
                    int idx = sy * w + sx;
                    if (!seen[idx] && StaticPassable(actor, lx, ly, fw, fh)) { seen[idx] = true; q.Enqueue(idx); }
                }
        while (q.TryDequeue(out int cur))
        {
            int cx = cur % w, cy = cur / w;
            for (int d = 0; d < 8; d++)
            {
                int nx = cx + LongDx[d], ny = cy + LongDy[d], lx = nx - ox, ly = ny - oy;
                if (lx < 0 || ly < 0 || lx > maxLeft || ly > maxTop) continue;
                int ni = ny * w + nx;
                if (!seen[ni] && StaticPassable(actor, lx, ly, fw, fh)) { seen[ni] = true; q.Enqueue(ni); }
            }
        }
        return seen;
    }
}
