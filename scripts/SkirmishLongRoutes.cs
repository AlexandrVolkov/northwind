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
    [ImageSkip] private int[]? _longStamp, _longClosed, _longG, _longParent, _longStaticStamp;   // G196
    [ImageSkip] private byte[]? _longStaticOk;   // G196
    [ImageSkip] private (long F, int Cell)[]? _longHeap;
    [ImageSkip] private int _longRun;
    [ImageSkip] private ulong _staticGridWorldSig;   // G196
    [ImageSkip] private Dictionary<(int Fw, int Fh, int Layer, byte Weight, ulong TerrainMask), byte[]>? _staticGridCache;   // G196
    [ImageSkip] private Dictionary<((int Fw, int Fh, int Layer, byte Weight, ulong TerrainMask) GridKey, int GoalIdx), int[]>? _staticGoalDistCache;   // G196
    [ImageSkip] private int[]? _dialHead;   // G196: scratch array for O(V) Dial bucket reverse Dijkstra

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
        if (reachedGoal && path.Count > 1) { Array.Clear(_searchCache); return path; }
        if (path.Count > 1 && Apart(path[^1], goal) <= 8) { Array.Clear(_searchCache); return path; }

        // 3. Fallback when stationary mobile units plug a chokepoint far from goal: static terrain + buildings + bridges (keeping live admit for step 1).
        var fallback = RunLongAStar(actor, goal, admit, ignoreUnits: true, out bool fallbackReached);
        Array.Clear(_searchCache);
        if (fallbackReached && fallback.Count > 1) return fallback;

        // If the goal itself is unwalkable (e.g., an enemy building footprint), take whichever search got closest to goal.
        if (fallback.Count > 1 && (path.Count <= 1 || Apart(fallback[^1], goal) < Apart(path[^1], goal))) return fallback;
        return path.Count > 1 ? path : [start];
    }

    private byte[] GetStaticPassabilityGrid(SkirmishActor actor, int fw, int fh, int layer, ReadOnlySpan<byte> terrainOk, ReadOnlySpan<uint> occ,
        Dictionary<uint, (SkirmishActor Actor, MovementObject Obj)> liveMap, out (int Fw, int Fh, int Layer, byte Weight, ulong TerrainMask) gridKey)
    {
        ulong sig = ComputeStaticWorldSignature();
        if (_staticGridCache == null || _staticGridWorldSig != sig)
        {
            _staticGridCache?.Clear();
            _staticGridCache ??= [];
            _staticGoalDistCache?.Clear();
            _staticGoalDistCache ??= [];
            _staticGridWorldSig = sig;
        }
        ulong tmask = BinaryPrimitives.ReadUInt64LittleEndian(actor.Parameters.AsSpan(0x58));
        ulong tmask2 = BinaryPrimitives.ReadUInt64LittleEndian(actor.Parameters.AsSpan(0x60));
        ulong combinedMask = tmask ^ (tmask2 * 0x9E3779B97F4A7C15ul);
        byte weight = actor.Parameters[0x3f];
        gridKey = (fw, fh, layer, weight, combinedMask);
        if (_staticGridCache.TryGetValue(gridKey, out var cached)) return cached;

        int w = Map.Width, h = Map.Height, area = w * h;
        int ox = fw / 2, oy = fh / 2, maxLeft = w - fw, maxTop = h - fh;
        int layerOffset = layer * area;
        var grid = new byte[area];
        var cells = Map.Cells; var props = _properties;
        if (layer < 3)
        {
            if (fw == 1 && fh == 1)
            {
                for (int idx = 0; idx < area; idx++)
                {
                    uint r = occ[layerOffset + idx];
                    if (r != 0)
                    {
                        var other = ResolveMovementFastNoSync(r, liveMap);
                        if ((BinaryPrimitives.ReadUInt32LittleEndian(other.Template.AsSpan(0x40)) & 8) != 0) continue;
                    }
                    if (terrainOk[props[(int)(cells[idx] & 0xffff) * 8]] == 0)
                    {
                        if (layer != 1 || occ[idx] == 0) continue;
                        var sup = ResolveMovementFastNoSync(occ[idx], liveMap);
                        if ((BinaryPrimitives.ReadUInt32LittleEndian(sup.Template.AsSpan(0x40)) & 2) == 0 ||
                            (sbyte)sup.Record[0x19] <= (sbyte)sup.Template[0x46] || sup.Template[0x3f] < weight) continue;
                    }
                    grid[idx] = 1;
                }
            }
            else
            {
                for (int cy = 0; cy < h; cy++)
                    for (int cx = 0; cx < w; cx++)
                    {
                        int left = cx - ox, top = cy - oy;
                        if ((uint)left > (uint)maxLeft || (uint)top > (uint)maxTop) continue;
                        if (StaticPassable(actor, left, top, fw, fh)) grid[cy * w + cx] = 1;
                    }
            }
        }
        if (_staticGridCache.Count >= 12) { _staticGridCache.Clear(); _staticGoalDistCache?.Clear(); }
        _staticGridCache[gridKey] = grid;
        return grid;
    }

    /// <summary>G196: computes exact shortest static-grid distance (with 10/14 octile edge costs) from every reachable cell to <paramref name="goalIdx"/>
    /// (or its passable 8-neighbours if <paramref name="goalIdx"/> itself is statically blocked) using an O(V) Dial bucket queue, cached per static world state.</summary>
    private int[] GetStaticGoalDistances((int Fw, int Fh, int Layer, byte Weight, ulong TerrainMask) gridKey, byte[] staticGrid, int goalIdx)
    {
        _staticGoalDistCache ??= [];
        var key = (gridKey, goalIdx);
        if (_staticGoalDistCache.TryGetValue(key, out var cached)) return cached;

        int w = Map.Width, h = Map.Height, area = w * h;
        var dist = new int[area];
        Array.Fill(dist, int.MaxValue);

        // Step costs are even (10, 14), so dist/2 is a small integer. Ring buffer of 16 buckets covers max edge delta 14/2 = 7.
        const int RingMask = 15;
        var head = _dialHead ??= new int[16];
        Array.Fill(head, -1);
        var poolCell = _dialPoolCell;
        var poolNext = _dialPoolNext;
        if (poolCell == null || poolNext == null || poolCell.Length < area * 3)
        {
            poolCell = _dialPoolCell = new int[area * 3];
            poolNext = _dialPoolNext = new int[area * 3];
        }
        int poolUsed = 0;
        int queued = 0;

        int gx = goalIdx % w, gy = goalIdx / w;
        if (staticGrid[goalIdx] != 0)
        {
            dist[goalIdx] = 0;
            int idx = poolUsed++; poolCell[idx] = goalIdx; poolNext[idx] = head[0]; head[0] = idx; queued++;
        }
        else
        {
            for (int d = 0; d < 8; d++)
            {
                int nx = gx + LongDx[d], ny = gy + LongDy[d];
                if ((uint)nx >= (uint)w || (uint)ny >= (uint)h) continue;
                int nb = ny * w + nx;
                if (staticGrid[nb] == 0) continue;
                dist[nb] = 0;
                int idx = poolUsed++; poolCell[idx] = nb; poolNext[idx] = head[0]; head[0] = idx; queued++;
            }
        }

        int wShift = (w & (w - 1)) == 0 ? System.Numerics.BitOperations.TrailingZeroCount(w) : -1;
        int wMask = w - 1;
        int wm1 = w - 1, hm1 = h - 1;
        var dxArr = LongDx; var dyArr = LongDy; var costArr = LongStepCost;
        Span<int> nbOff = [-w, -w + 1, 1, w + 1, w, w - 1, -1, -w - 1];
        int curHalfD = 0;

        while (queued > 0)
        {
            int b = curHalfD & RingMask;
            while (head[b] == -1) { curHalfD++; b = curHalfD & RingMask; }
            int curD = curHalfD << 1;
            int node = head[b];
            head[b] = poolNext[node];
            queued--;
            int u = poolCell[node];
            if (dist[u] != curD) continue;

            int uy = wShift >= 0 ? u >> wShift : u / w;
            int ux = wShift >= 0 ? u & wMask : u - uy * w;
            if (ux > 0 && ux < wm1 && uy > 0 && uy < hm1)
            {
                for (int d = 0; d < 8; d++)
                {
                    int v = u + nbOff[d];
                    if (staticGrid[v] == 0) continue;
                    int nd = curD + costArr[d];
                    if (nd < dist[v])
                    {
                        dist[v] = nd;
                        if (poolUsed == poolCell.Length)
                        {
                            Array.Resize(ref poolCell, poolCell.Length * 2); _dialPoolCell = poolCell;
                            Array.Resize(ref poolNext, poolNext.Length * 2); _dialPoolNext = poolNext;
                        }
                        int nb = (nd >> 1) & RingMask;
                        int p = poolUsed++; poolCell[p] = v; poolNext[p] = head[nb]; head[nb] = p; queued++;
                    }
                }
            }
            else
            {
                for (int d = 0; d < 8; d++)
                {
                    int vx = ux + dxArr[d], vy = uy + dyArr[d];
                    if ((uint)vx >= (uint)w || (uint)vy >= (uint)h) continue;
                    int v = vy * w + vx;
                    if (staticGrid[v] == 0) continue;
                    int nd = curD + costArr[d];
                    if (nd < dist[v])
                    {
                        dist[v] = nd;
                        if (poolUsed == poolCell.Length)
                        {
                            Array.Resize(ref poolCell, poolCell.Length * 2); _dialPoolCell = poolCell;
                            Array.Resize(ref poolNext, poolNext.Length * 2); _dialPoolNext = poolNext;
                        }
                        int nb = (nd >> 1) & RingMask;
                        int p = poolUsed++; poolCell[p] = v; poolNext[p] = head[nb]; head[nb] = p; queued++;
                    }
                }
            }
        }

        if (_staticGoalDistCache.Count >= 256) _staticGoalDistCache.Clear();
        _staticGoalDistCache[key] = dist;
        return dist;
    }
    [ImageSkip] private int[]? _dialPoolCell, _dialPoolNext;   // G196

    /// <summary>The first step goes round every unit of his own owner beside the walker, also one that is walking itself: two walkers that took each other's cell
    /// for free stood face to face for good (the waves of the survival, 31.12). The native search (73F5) meets the same pair with its own contour. Both loops (FastTick on and off) ask it.</summary>
    private bool FirstStepBlocked(bool unit1x1, int layer, int nx, int ny, int sx, int sy, uint occupant, uint actorId, byte owner)
    {
        if (!unit1x1 || layer >= 3 || Math.Abs(nx - sx) > 1 || Math.Abs(ny - sy) > 1 || occupant == 0 || occupant == actorId) return false;
        var o = ResolveMovementObject(occupant);
        return o.Record[3] == owner;   // only his own: a stranger keeps the rule of 7D4C (one who walks gives way)
    }
    private List<Vector2I> RunLongAStar(SkirmishActor actor, Vector2I goal, Func<byte, byte, byte, bool> admit, bool ignoreUnits, out bool reachedGoal)
    {
        reachedGoal = false;
        int w = Map.Width, h = Map.Height, area = w * h;
        int fw = actor.Parameters[3], fh = actor.Parameters[4];
        int ox = fw / 2, oy = fh / 2;
        int maxLeft = w - fw, maxTop = h - fh;
        var start = actor.Cell;
        int sx = start.X, sy = start.Y, gx = goal.X, gy = goal.Y;
        int startIdx = sy * w + sx, goalIdx = gy * w + gx;

        if (_longStamp == null || _longStamp.Length != area)
        {
            _longStamp = new int[area];
            _longClosed = new int[area];
            _longG = new int[area];
            _longParent = new int[area];
            _longStaticStamp = new int[area];
            _longStaticOk = new byte[area];
            _longHeap = new (long, int)[area * 2 + 16];
            _longRun = 0;
        }
        int run = ++_longRun;
        if (run == int.MaxValue - 1)
        {
            Array.Clear(_longStamp); Array.Clear(_longClosed!); Array.Clear(_longStaticStamp!);
            run = _longRun = 1;
        }

        var stamp = _longStamp; var closed = _longClosed!; var gScore = _longG!; var parent = _longParent!;
        var staticStamp = _longStaticStamp!; var staticOk = _longStaticOk!;
        var heap = _longHeap!;
        int heapCount = 0;

        // Build cached exact static passability grid & reverse-Dijkstra distance oracle (used by both FastTick=true and FastTick=false when OriginalBrain is on so LongRoutes stays identical).
        int layer = actor.Record[0x0d] & 3;
        int layerOffset = layer * area;
        uint actorId = actor.Id;
        var cells = Map.Cells; var props = _properties; var occ = Occupancy.Cells; var tmpl = actor.Parameters;
        byte actorWeight = tmpl[0x3f];
        uint baseWarMask = actor.Record[3] < Diplomacy.Count ? Diplomacy.Hostile[actor.Record[3]] : 0;
        bool hasBribes = _bribes != null;
        var burning = _burning;
        var liveCache = _searchCache;
        bool unit1x1 = fw == 1 && fh == 1;
        bool actorIsStatic = (BinaryPrimitives.ReadUInt32LittleEndian(tmpl.AsSpan(0x40)) & 8) != 0;

        bool useFastAdmit = FastTick && OriginalBrain;   // G196
        Span<byte> terrainOk = stackalloc byte[256];
        for (int t = 0; t < 256; t++)
        {
            byte val = tmpl[0x58 + (t & 15)];
            byte adj = (val & 128) != 0 ? (byte)(val & 127) : unchecked((byte)(val - (t >> 3)));
            terrainOk[t] = (sbyte)adj > 0 ? (byte)1 : (byte)0;
        }

        SyncLiveMovementIndex();
        var liveMap = _liveMovementIndex!;
        (int Fw, int Fh, int Layer, byte Weight, ulong TerrainMask) gridKey = default;
        byte[]? staticGrid = OriginalBrain && !actorIsStatic ? GetStaticPassabilityGrid(actor, fw, fh, layer, terrainOk, occ, liveMap, out gridKey) : null;
        int[]? goalDist = staticGrid != null ? GetStaticGoalDistances(gridKey, staticGrid, goalIdx) : null;
        bool staticGoalOk = staticGrid != null && staticGrid[goalIdx] != 0;

        if (!useFastAdmit)
        {
            bool goalPassSlow = PassableCell(actor, gx, gy, ox, oy, fw, fh, maxLeft, maxTop, admit, ignoreUnits, start, w, run, staticStamp, staticOk);
            int hSlackSlow = staticGoalOk && !goalPassSlow ? 14 : 0;
            stamp[startIdx] = run; gScore[startIdx] = 0; parent[startIdx] = -1;
            int sdx = Math.Abs(gx - sx), sdy = Math.Abs(gy - sy);
            int sh = goalDist != null && goalDist[startIdx] != int.MaxValue ? Math.Max(0, goalDist[startIdx] - hSlackSlow) : (sdx > sdy ? sdx * 10 + sdy * 4 : sdy * 10 + sdx * 4);
            heap[0] = (((long)sh << 20) | (uint)(sh & 0xFFFFF), startIdx); heapCount = 1;
            int bestIdxS = startIdx, bestDistS = Math.Max(sdx, sdy), bestGS = 0;
            while (heapCount > 0)
            {
                int cur = heap[0].Cell;
                var last = heap[--heapCount];
                int pi = 0, half = heapCount >> 1;
                while (pi < half) { int l = (pi << 1) + 1, r = l + 1; int c = r < heapCount && heap[r].F < heap[l].F ? r : l; if (last.F <= heap[c].F) break; heap[pi] = heap[c]; pi = c; }
                if (heapCount > 0) heap[pi] = last;
                if (closed[cur] == run) continue;
                closed[cur] = run;
                int cy = cur / w, cx = cur - cy * w;
                if (cur == goalIdx) { bestIdxS = cur; reachedGoal = true; break; }
                int dist = Math.Max(Math.Abs(gx - cx), Math.Abs(gy - cy));
                if (dist < bestDistS || (dist == bestDistS && gScore[cur] < bestGS))
                {
                    bestDistS = dist; bestGS = gScore[cur]; bestIdxS = cur;
                    if (!goalPassSlow && dist <= 1) { reachedGoal = true; break; }
                }
                int cg = gScore[cur];
                for (int d = 0; d < 8; d++)
                {
                    int nx = cx + LongDx[d], ny = cy + LongDy[d];
                    if ((uint)nx >= (uint)w || (uint)ny >= (uint)h) continue;
                    int next = ny * w + nx;
                    if (closed[next] == run) continue;
                    if (FirstStepBlocked(unit1x1, layer, nx, ny, sx, sy, layer < 3 ? occ[layerOffset + next] : 0, actorId, actor.Record[3])) continue;
                    if (!PassableCell(actor, nx, ny, ox, oy, fw, fh, maxLeft, maxTop, admit, ignoreUnits, start, w, run, staticStamp, staticOk)) continue;
                    int ng = cg + LongStepCost[d];
                    if (stamp[next] != run || ng < gScore[next])
                    {
                        stamp[next] = run; gScore[next] = ng; parent[next] = cur;
                        int nh;
                        if (goalDist != null && goalDist[next] != int.MaxValue) nh = goalDist[next] > hSlackSlow ? goalDist[next] - hSlackSlow : 0;
                        else { int hdx = Math.Abs(gx - nx), hdy = Math.Abs(gy - ny); nh = hdx > hdy ? hdx * 10 + hdy * 4 : hdy * 10 + hdx * 4; }
                        long nf = ((long)(ng + nh) << 20) | (uint)(nh & 0xFFFFF);
                        if (heapCount == heap.Length) { Array.Resize(ref heap, heap.Length * 2); _longHeap = heap; }
                        int hi = heapCount++;
                        while (hi > 0) { int p = (hi - 1) >> 1; if (heap[p].F <= nf) break; heap[hi] = heap[p]; hi = p; }
                        heap[hi] = (nf, next);
                    }
                }
            }
            if (bestIdxS == startIdx) return [start];
            var revS = new List<Vector2I>();
            for (int p = bestIdxS; p != -1; p = parent[p]) revS.Add(new Vector2I(p % w, p / w));
            revS.Reverse();
            return revS;
        }

        // FastTick path: zero closures, cached static passability grid + exact reverse-Dijkstra oracle heuristic with (f<<20)|h tie-breaking.
        bool fast1x1Clean = unit1x1 && staticGrid != null && !hasBribes && burning == null && layer < 3;
        int wShift = (w & (w - 1)) == 0 ? System.Numerics.BitOperations.TrailingZeroCount(w) : -1;
        int wMask = w - 1;

        bool goalPassable = false;
        {
            int gl = gx - ox, gt = gy - oy;
            if ((uint)gl <= (uint)maxLeft && (uint)gt <= (uint)maxTop)
            {
                bool useLive = !ignoreUnits || (Math.Abs(gx - sx) <= 1 && Math.Abs(gy - sy) <= 1);
                if (!useLive && staticGrid != null && burning == null) goalPassable = staticGrid[goalIdx] != 0;
                else goalPassable = useLive
                    ? FastLiveAdmitCell(actor, gx, gy, gl, gt, fw, fh, w, layer, layerOffset, actorId, actorWeight, baseWarMask, hasBribes, burning, cells, props, occ, terrainOk, liveCache, liveMap)
                    : FastStaticAdmitCell(actor, gx, gy, gl, gt, fw, fh, w, layer, layerOffset, actorId, actorWeight, burning, cells, props, occ, terrainOk, staticStamp, staticOk, run, liveMap);
            }
        }
        int hSlack = staticGoalOk && !goalPassable ? 14 : 0;

        stamp[startIdx] = run;
        gScore[startIdx] = 0;
        parent[startIdx] = -1;
        {
            int sdx = Math.Abs(gx - sx), sdy = Math.Abs(gy - sy);
            int sh = goalDist != null && goalDist[startIdx] != int.MaxValue ? (goalDist[startIdx] > hSlack ? goalDist[startIdx] - hSlack : 0) : (sdx > sdy ? sdx * 10 + sdy * 4 : sdy * 10 + sdx * 4);
            heap[0] = (((long)sh << 20) | (uint)(sh & 0xFFFFF), startIdx);
            heapCount = 1;
        }

        int bestIdx = startIdx;
        int bestDist = Math.Max(Math.Abs(gx - sx), Math.Abs(gy - sy));
        int bestG = 0;
        var dxArr = LongDx; var dyArr = LongDy; var costArr = LongStepCost;

        while (heapCount > 0)
        {
            // Inline Pop
            int cur = heap[0].Cell;
            var last = heap[--heapCount];
            int pi = 0, half = heapCount >> 1;
            while (pi < half)
            {
                int l = (pi << 1) + 1, r = l + 1;
                int c = r < heapCount && heap[r].F < heap[l].F ? r : l;
                if (last.F <= heap[c].F) break;
                heap[pi] = heap[c]; pi = c;
            }
            if (heapCount > 0) heap[pi] = last;

            if (closed[cur] == run) continue;
            closed[cur] = run;

            int cy = wShift >= 0 ? cur >> wShift : cur / w;
            int cx = wShift >= 0 ? cur & wMask : cur - cy * w;
            if (cur == goalIdx) { bestIdx = cur; reachedGoal = true; break; }

            int adx = gx >= cx ? gx - cx : cx - gx;
            int ady = gy >= cy ? gy - cy : cy - gy;
            int dist = adx > ady ? adx : ady;
            int cg = gScore[cur];
            if (dist < bestDist || (dist == bestDist && cg < bestG))
            {
                bestDist = dist; bestG = cg; bestIdx = cur;
                if (!goalPassable && dist <= 1) { reachedGoal = true; break; }
            }

            for (int d = 0; d < 8; d++)
            {
                int nx = cx + dxArr[d], ny = cy + dyArr[d];
                if ((uint)nx >= (uint)w || (uint)ny >= (uint)h) continue;
                int next = ny * w + nx;
                if (closed[next] == run) continue;

                bool useLive = !ignoreUnits || (Math.Abs(nx - sx) <= 1 && Math.Abs(ny - sy) <= 1);
                if (FirstStepBlocked(unit1x1, layer, nx, ny, sx, sy, layer < 3 ? occ[layerOffset + next] : 0, actorId, actor.Record[3])) continue;
                if (useLive)
                {
                    if (fast1x1Clean)
                    {
                        if (staticGrid![next] == 0) continue;
                        uint r = occ[layerOffset + next];
                        if (r != 0 && r != actorId)
                        {
                            byte cached = liveCache[next];
                            if (cached == 2) continue;
                            if (cached == 0)
                            {
                                var other = ResolveMovementFastNoSync(r, liveMap); var rec = other.Record; var param = other.Template;
                                // As ProbeArea (7D4C): a building (DAT[40] bit 8) that is not trampled stops the step before its +14/+2D are read (a building's record may be shorter).
                                bool ok = (baseWarMask & (1u << rec[3])) != 0 && actorWeight - param[0x3f] >= 10
                                    || (BinaryPrimitives.ReadUInt32LittleEndian(param.AsSpan(0x40)) & 8) == 0 && ((rec[0x14] & 0x40) != 0 || ((rec[0x2d] >> 4) == 2 && rec[0x24] != 2));
                                liveCache[next] = ok ? (byte)1 : (byte)2;
                                if (!ok) continue;
                            }
                        }
                    }
                    else if (unit1x1)
                    {
                        byte cached = liveCache[next];
                        if (cached == 2) continue;
                        if (cached == 0 && !FastLiveAdmitCell(actor, nx, ny, nx, ny, 1, 1, w, layer, layerOffset, actorId, actorWeight, baseWarMask, hasBribes, burning, cells, props, occ, terrainOk, liveCache, liveMap))
                            continue;
                    }
                    else
                    {
                        int nl = nx - ox, nt = ny - oy;
                        if ((uint)nl > (uint)maxLeft || (uint)nt > (uint)maxTop) continue;
                        int cIdx = nt * w + nl;
                        byte cached = liveCache[cIdx];
                        if (cached == 2) continue;
                        if (cached == 0 && !FastLiveAdmitCell(actor, nx, ny, nl, nt, fw, fh, w, layer, layerOffset, actorId, actorWeight, baseWarMask, hasBribes, burning, cells, props, occ, terrainOk, liveCache, liveMap))
                            continue;
                    }
                }
                else
                {
                    if (staticGrid != null && burning == null)
                    {
                        if (staticGrid[next] == 0) continue;
                    }
                    else if (staticStamp[next] == run) { if (staticOk[next] == 0) continue; }
                    else
                    {
                        int nl = nx - ox, nt = ny - oy;
                        if ((uint)nl > (uint)maxLeft || (uint)nt > (uint)maxTop) continue;
                        if (!FastStaticAdmitCell(actor, nx, ny, nl, nt, fw, fh, w, layer, layerOffset, actorId, actorWeight, burning, cells, props, occ, terrainOk, staticStamp, staticOk, run, liveMap))
                            continue;
                    }
                }

                int ng = cg + costArr[d];
                if (stamp[next] != run || ng < gScore[next])
                {
                    stamp[next] = run;
                    gScore[next] = ng;
                    parent[next] = cur;
                    int nh;
                    if (goalDist != null && goalDist[next] != int.MaxValue) nh = goalDist[next] > hSlack ? goalDist[next] - hSlack : 0;
                    else
                    {
                        int hdx = gx >= nx ? gx - nx : nx - gx;
                        int hdy = gy >= ny ? gy - ny : ny - gy;
                        nh = hdx > hdy ? hdx * 10 + hdy * 4 : hdy * 10 + hdx * 4;
                    }
                    long nf = ((long)(ng + nh) << 20) | (uint)(nh & 0xFFFFF);
                    // Inline Push
                    if (heapCount == heap.Length) { Array.Resize(ref heap, heap.Length * 2); _longHeap = heap; }
                    int hi = heapCount++;
                    while (hi > 0)
                    {
                        int p = (hi - 1) >> 1;
                        if (heap[p].F <= nf) break;
                        heap[hi] = heap[p]; hi = p;
                    }
                    heap[hi] = (nf, next);
                }
            }
        }

        if (bestIdx == startIdx) return [start];
        var rev = new List<Vector2I>();
        for (int p = bestIdx; p != -1; p = parent[p]) rev.Add(new Vector2I(wShift >= 0 ? p & wMask : p % w, wShift >= 0 ? p >> wShift : p / w));
        rev.Reverse();
        return rev;
    }

    private MovementObject ResolveMovementFastNoSync(uint reference, Dictionary<uint, (SkirmishActor Actor, MovementObject Obj)> liveMap)
    {
        if (liveMap.TryGetValue(reference, out var entry))
        {
            if (!ReferenceEquals(entry.Obj.Template, entry.Actor.Parameters) || !ReferenceEquals(entry.Obj.Record, entry.Actor.Record))
            {
                entry.Obj = new MovementObject(entry.Actor.Record, entry.Actor.Parameters);
                liveMap[reference] = entry;
            }
            return entry.Obj;
        }
        if (_sourceMovementObjects.TryGetValue(reference, out var src)) return src;
        if (ActorOf(reference) is { } gone) return new(gone.Record, gone.Parameters);
        throw new InvalidDataException($"Unknown movement reference {reference:X}");
    }

    private bool FastLiveAdmitCell(SkirmishActor actor, int cx, int cy, int left, int top, int fw, int fh, int w, int layer, int layerOffset,
        uint actorId, byte actorWeight, uint baseWarMask, bool hasBribes, byte[]? burning, uint[] cells, byte[] props,
        ReadOnlySpan<uint> occ, ReadOnlySpan<byte> terrainOk, byte[] liveCache, Dictionary<uint, (SkirmishActor Actor, MovementObject Obj)> liveMap)
    {
        int cIdx = top * w + left;
        bool ok = true;
        if (layer >= 3 || (burning != null && FireStops(actor, new Vector2I(cx, cy)))) ok = false;
        else
        {
            uint warMask = hasBribes ? StepMask(actor, baseWarMask, left, top) : baseWarMask;
            if (fw == 1 && fh == 1)
            {
                uint r = occ[layerOffset + cIdx];
                if (r != 0 && r != actorId)
                {
                    var other = ResolveMovementFastNoSync(r, liveMap); var rec = other.Record; var param = other.Template;
                    if (!((warMask & (1u << rec[3])) != 0 && actorWeight - param[0x3f] >= 10))
                    {
                        if ((BinaryPrimitives.ReadUInt32LittleEndian(param.AsSpan(0x40)) & 8) != 0) ok = false;
                        else if ((rec[0x14] & 0x40) == 0 && ((rec[0x2d] >> 4) != 2 || rec[0x24] == 2)) ok = false;
                    }
                }
                if (ok && terrainOk[props[(int)(cells[cIdx] & 0xffff) * 8]] == 0)
                {
                    if (layer != 1 || occ[cIdx] == 0) ok = false;
                    else
                    {
                        var sup = ResolveMovementFastNoSync(occ[cIdx], liveMap);
                        if ((BinaryPrimitives.ReadUInt32LittleEndian(sup.Template.AsSpan(0x40)) & 2) == 0 ||
                            (sbyte)sup.Record[0x19] <= (sbyte)sup.Template[0x46] || sup.Template[0x3f] < actorWeight) ok = false;
                    }
                }
            }
            else
            {
                for (int y = top; y < top + fh && ok; y++)
                    for (int x = left; x < left + fw; x++)
                    {
                        uint r = occ[layerOffset + y * w + x];
                        if (r == 0 || r == actorId) continue;
                        var other = ResolveMovementFastNoSync(r, liveMap); var rec = other.Record; var param = other.Template;
                        if ((warMask & (1u << rec[3])) != 0 && actorWeight - param[0x3f] >= 10) continue;
                        if ((BinaryPrimitives.ReadUInt32LittleEndian(param.AsSpan(0x40)) & 8) != 0) { ok = false; break; }
                        if ((rec[0x14] & 0x40) != 0) continue;
                        if ((rec[0x2d] >> 4) != 2 || rec[0x24] == 2) { ok = false; break; }
                    }
                for (int y = top; y < top + fh && ok; y++)
                    for (int x = left; x < left + fw; x++)
                    {
                        int idx = y * w + x;
                        if (terrainOk[props[(int)(cells[idx] & 0xffff) * 8]] != 0) continue;
                        if (layer != 1 || occ[idx] == 0) { ok = false; break; }
                        var sup = ResolveMovementFastNoSync(occ[idx], liveMap);
                        if ((BinaryPrimitives.ReadUInt32LittleEndian(sup.Template.AsSpan(0x40)) & 2) == 0 ||
                            (sbyte)sup.Record[0x19] <= (sbyte)sup.Template[0x46] || sup.Template[0x3f] < actorWeight) { ok = false; break; }
                    }
            }
        }
        liveCache[cIdx] = ok ? (byte)1 : (byte)2;
        return ok;
    }

    private bool FastStaticAdmitCell(SkirmishActor actor, int cx, int cy, int left, int top, int fw, int fh, int w, int layer, int layerOffset,
        uint actorId, byte actorWeight, byte[]? burning, uint[] cells, byte[] props, ReadOnlySpan<uint> occ, ReadOnlySpan<byte> terrainOk,
        int[] staticStamp, byte[] staticOk, int run, Dictionary<uint, (SkirmishActor Actor, MovementObject Obj)> liveMap)
    {
        int idx = cy * w + cx;
        bool ok = true;
        if (layer >= 3 || (burning != null && FireStops(actor, new Vector2I(cx, cy)))) ok = false;
        else if (fw == 1 && fh == 1)
        {
            uint r = occ[layerOffset + idx];
            if (r != 0 && r != actorId)
            {
                var other = ResolveMovementFastNoSync(r, liveMap);
                if ((BinaryPrimitives.ReadUInt32LittleEndian(other.Template.AsSpan(0x40)) & 8) != 0) ok = false;
            }
            if (ok && terrainOk[props[(int)(cells[idx] & 0xffff) * 8]] == 0)
            {
                if (layer != 1 || occ[idx] == 0) ok = false;
                else
                {
                    var sup = ResolveMovementFastNoSync(occ[idx], liveMap);
                    if ((BinaryPrimitives.ReadUInt32LittleEndian(sup.Template.AsSpan(0x40)) & 2) == 0 ||
                        (sbyte)sup.Record[0x19] <= (sbyte)sup.Template[0x46] || sup.Template[0x3f] < actorWeight) ok = false;
                }
            }
        }
        else ok = StaticPassable(actor, left, top, fw, fh);
        staticStamp[idx] = run;
        staticOk[idx] = ok ? (byte)1 : (byte)0;
        return ok;
    }

    private bool PassableCell(SkirmishActor actor, int cx, int cy, int ox, int oy, int fw, int fh, int maxLeft, int maxTop,
        Func<byte, byte, byte, bool> admit, bool ignoreUnits, Vector2I start, int w, int run, int[] staticStamp, byte[] staticOk)
    {
        int left = cx - ox, top = cy - oy;
        if (left < 0 || top < 0 || left > maxLeft || top > maxTop) return false;
        // First step (cheb == 1) must always pass live admit (!= 0xff), otherwise 7FA7 immediately rejects it and loops Rebuild.
        if (!ignoreUnits || Math.Max(Math.Abs(cx - start.X), Math.Abs(cy - start.Y)) <= 1)
            return admit((byte)left, (byte)top, 0);
        if (FastTick)   // G196: cache per-cell StaticPassable within this A* search
        {
            int idx = cy * w + cx;
            if (staticStamp[idx] == run) return staticOk[idx] != 0;
            bool ok = !FireStops(actor, new Vector2I(cx, cy)) && StaticPassable(actor, left, top, fw, fh);
            staticStamp[idx] = run;
            staticOk[idx] = ok ? (byte)1 : (byte)0;
            return ok;
        }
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
