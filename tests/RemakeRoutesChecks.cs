using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Northwind;

/// <summary>G194 checks: long-distance pathfinding under journal order <c>LongRoutes</c>, 500-pair connected-terrain measurement on maps 1, 3, and 6 for footmen and horsemen across distance buckets,
/// seamless 125-step chunk chaining, single-order cross-map walk on Map 1 to Ilya's castle, save/load parity, and pure port isolation.</summary>
public partial class TestRunner
{
    private void RemakeRoutesChecks()
    {
        int before = MapAssets.Current;
        try
        {
            RoutesChainUnitChecks();
            RoutesPairMatrixChecks();
            RoutesCrossMapWalkCheck();
            RoutesSaveAndLegacyChecks();
        }
        finally { MapAssets.Current = before; }
    }

    private void RoutesChainUnitChecks()
    {
        // Verify 260-step path chains across three 125-step blocks (125 + 125 + 10) with zero pauses and zero leaked route pool blocks.
        var pool = new OriginalRoutePool(2);
        var rec = new byte[49]; rec[3] = 0;
        var route = new SkirmishRoute();
        route.Attach(pool, rec);
        var path = new List<Vector2I>(261);
        for (int i = 0; i <= 260; i++) path.Add(new Vector2I(i, 0));

        // Without chain (pure port): truncates to PrefixSteps = 125.
        Check(route.Set(path, chain: false) && route.Count == SkirmishRoute.PrefixSteps && route.TotalCount == SkirmishRoute.PrefixSteps,
            $"Without chaining route keeps original PrefixSteps ({route.Count}/{route.TotalCount})");
        route.Clear();

        // With chain (LongRoutes): all 260 steps dequeue seamlessly across block boundaries.
        Check(route.Set(path, chain: true) && route.Count == SkirmishRoute.PrefixSteps && route.TotalCount == 260,
            $"With chaining route queues all 260 steps (first block {route.Count}, total {route.TotalCount})");
        var walked = new List<Vector2I>(260);
        while (route.Count > 0) walked.Add(route.Dequeue());
        Check(walked.Count == 260 && walked[^1] == new Vector2I(260, 0) && OriginalRoutePool.Cursor(rec) == OriginalRoutePool.NoRoute && pool.Bytes[0] == 255,
            $"Dequeue walks all {walked.Count} steps across 125-step chunks and releases the route block cleanly");

        // Advance() path (used by ported 7FA7): stepping to cell 125 immediately reloads chunk 2 without hitting AtTerminator.
        Check(route.Set(path, chain: true), "Chained route set for Advance() test");
        for (int step = 1; step <= 260; step++)
        {
            if (step < 260)
            {
                OriginalRoutePool.SetCursor(rec, OriginalRoutePool.Cursor(rec) + 1);
                route.Advance(path[step]);
                Check(!route.AtTerminator && route.Count > 0 && OriginalRoutePool.Cursor(rec) != OriginalRoutePool.NoRoute,
                    $"Step {step} seamlessly continues without pausing (count {route.Count}, total {route.TotalCount})");
            }
            else
            {
                OriginalRoutePool.SetCursor(rec, OriginalRoutePool.Cursor(rec) + 1);
                route.Advance(path[step]);
                Check(route.AtTerminator && route.Count == 0 && route.TotalCount == 0, "Final step 260 reaches terminator cleanly");
            }
        }
        route.Clear();
        Check(pool.Bytes[0] == 255 && OriginalRoutePool.Cursor(rec) == OriginalRoutePool.NoRoute, "Final Clear() frees the last route block");
    }

    private void RoutesPairMatrixChecks()
    {
        int[] maps = [1, 3, 6];
        var kinds = new (string Label, int Template)[] { ("foot", 0), ("horse", 21) };   // ARMY__02: 0 Ополченец, 21 Всадник
        var bucketNames = new[] { "<=30", "31-60", "61-100", ">100" };
        static int Bucket(int d) => d <= 30 ? 0 : d <= 60 ? 1 : d <= 100 ? 2 : 3;

        foreach (int map in maps)
            foreach (var (label, tmpl) in kinds)
            {
                using var b = StrongBattle(map, 0);
                b.AiEnabled = false;
                b.ProvisionalGuidance = false;   // measure pure original 73F5 before LongRoutes
                Check(!b.LongRoutes, $"Map {map} {label}: LongRoutes is off by default");

                // Clear mobile units so static terrain + buildings connectivity matches live passability cleanly.
                foreach (var u in b.Actors.Where(a => a.Alive && !a.Structure).ToList())
                {
                    b.Occupancy.ClearReference(u.Id); u.Health = 0; u.Record[0x19] = 0;
                }
                // Spawn one probe unit on any free walkable cell.
                SkirmishActor? probe = null;
                for (int y = 4; y < b.Map.Height - 4 && probe == null; y++)
                    for (int x = 4; x < b.Map.Width - 4 && probe == null; x++)
                    {
                        var candidate = b.SpawnForTest(tmpl, new Vector2I(x, y), 0);
                        if (b.StaticPassable(candidate, x - candidate.Parameters[3] / 2, y - candidate.Parameters[4] / 2, candidate.Parameters[3], candidate.Parameters[4]))
                            probe = candidate;
                        else { b.Occupancy.ClearReference(candidate.Id); b.DetachFromPool(candidate); candidate.Health = 0; candidate.Record[0x19] = 0; }
                    }
                Check(probe != null, $"Map {map} {label}: probe spawned");
                if (probe == null) continue;
                b.Occupancy.ClearReference(probe.Id);   // probe teleports between test starts without leaving ghost occupancy

                // Build static passability grid and find the largest 8-connected component.
                int w = b.Map.Width, h = b.Map.Height, fw = probe.Parameters[3], fh = probe.Parameters[4], ox = fw / 2, oy = fh / 2;
                var passable = new bool[w * h];
                for (int y = oy; y <= h - fh + oy; y++)
                    for (int x = ox; x <= w - fw + ox; x++)
                        passable[y * w + x] = b.StaticPassable(probe, x - ox, y - oy, fw, fh);

                var compId = new int[w * h];
                var bestComp = new List<Vector2I>();
                int nextComp = 0;
                var q = new Queue<int>();
                for (int i = 0; i < w * h; i++)
                {
                    if (!passable[i] || compId[i] != 0) continue;
                    int cid = ++nextComp;
                    var list = new List<Vector2I>();
                    compId[i] = cid; q.Enqueue(i);
                    while (q.TryDequeue(out int cur))
                    {
                        int cx = cur % w, cy = cur / w;
                        list.Add(new Vector2I(cx, cy));
                        for (int dy = -1; dy <= 1; dy++)
                            for (int dx = -1; dx <= 1; dx++)
                            {
                                if (dx == 0 && dy == 0) continue;
                                int nx = cx + dx, ny = cy + dy;
                                if ((uint)nx >= (uint)w || (uint)ny >= (uint)h) continue;
                                int ni = ny * w + nx;
                                if (passable[ni] && compId[ni] == 0) { compId[ni] = cid; q.Enqueue(ni); }
                            }
                    }
                    if (list.Count > bestComp.Count) bestComp = list;
                }
                Check(bestComp.Count >= 500, $"Map {map} {label}: main connected component has {bestComp.Count} cells");

                // Sample 500 deterministic connected pairs balanced across the 4 distance buckets (up to 125 per bucket).
                var rng = new Random(19400 + map * 100 + tmpl);
                var buckets = Enumerable.Range(0, 4).Select(_ => new List<(Vector2I A, Vector2I B)>()).ToArray();
                int attempts = 0;
                while (buckets.Sum(x => x.Count) < 500 && attempts < 200000)
                {
                    attempts++;
                    var a = bestComp[rng.Next(bestComp.Count)];
                    var c = bestComp[rng.Next(bestComp.Count)];
                    if (a == c) continue;
                    int d = Math.Max(Math.Abs(a.X - c.X), Math.Abs(a.Y - c.Y));
                    int bi = Bucket(d);
                    if (buckets[bi].Count < 125) buckets[bi].Add((a, c));
                    else if (attempts > 40000 && buckets.Sum(x => x.Count) < 500) buckets[bi].Add((a, c));
                }
                var pairs = buckets.SelectMany(x => x).ToList();
                Check(pairs.Count == 500, $"Map {map} {label}: sampled {pairs.Count} connected pairs");

                void PlaceProbe(Vector2I cell)
                {
                    uint px = (uint)(cell.X * 32 + 16), py = (uint)(cell.Y * 32 + 16);
                    BinaryPrimitives.WriteUInt32LittleEndian(probe.Record.AsSpan(4), px);
                    BinaryPrimitives.WriteUInt32LittleEndian(probe.Record.AsSpan(8), py);
                }

                // Measure BEFORE (LongRoutes = false, pure native 73F5) and AFTER (LongRoutes = true).
                var beforeTot = new int[4]; var beforeFail = new int[4]; var beforePart = new int[4];
                foreach (var (a, c) in pairs)
                {
                    int bi = Bucket(Math.Max(Math.Abs(a.X - c.X), Math.Abs(a.Y - c.Y)));
                    beforeTot[bi]++;
                    PlaceProbe(a);
                    var p = b.SearchPathForTest(probe, c);
                    if (p.Count <= 1) beforeFail[bi]++;
                    else if (p[^1] != c) beforePart[bi]++;
                }

                b.TakeLongRoutes();
                var afterTot = new int[4]; var afterFail = new int[4]; var afterPart = new int[4];
                foreach (var (a, c) in pairs)
                {
                    int bi = Bucket(Math.Max(Math.Abs(a.X - c.X), Math.Abs(a.Y - c.Y)));
                    afterTot[bi]++;
                    PlaceProbe(a);
                    var p = b.SearchPathForTest(probe, c);
                    if (p.Count <= 1) afterFail[bi]++;
                    else if (p[^1] != c) afterPart[bi]++;
                }

                for (int bi = 0; bi < 4; bi++)
                {
                    if (afterTot[bi] == 0) continue;
                    double bfPct = 100.0 * beforeFail[bi] / beforeTot[bi];
                    double bpPct = 100.0 * beforePart[bi] / beforeTot[bi];
                    double afPct = 100.0 * afterFail[bi] / afterTot[bi];
                    double apPct = 100.0 * afterPart[bi] / afterTot[bi];
                    GD.Print($"ROUTES map={map} kind={label} dist={bucketNames[bi]} n={afterTot[bi]} | before: fail={beforeFail[bi]} ({bfPct:0.0}%) partial={beforePart[bi]} ({bpPct:0.0}%) | after: fail={afterFail[bi]} ({afPct:0.0}%) partial={afterPart[bi]} ({apPct:0.0}%)");
                    Check(afterFail[bi] * 100 <= afterTot[bi] && afterPart[bi] * 100 <= afterTot[bi],
                        $"Map {map} {label} {bucketNames[bi]}: with LongRoutes failures ({afPct:0.0}%) and partials ({apPct:0.0}%) are <= 1%");
                }
                int beforeBadTotal = beforeFail.Sum() + beforePart.Sum();
                Check(beforeBadTotal > 50, $"Map {map} {label}: without LongRoutes native 73F5 keeps original long-range limits ({beforeFail.Sum()} fail, {beforePart.Sum()} partial of 500)");
            }
    }

    private void RoutesCrossMapWalkCheck()
    {
        // Footman crosses Map 1 from the player's castle to Ilya's castle on ONE move order without any new orders.
        using var b = StrongBattle(1, 1);
        b.AiEnabled = false;
        b.TakeBigPools();
        b.TakeLongRoutes();
        foreach (var beast in b.Actors.Where(a => a.Alive && !a.Structure && a.Record[3] == 7).ToList())
        {   // clear wildlife so wolves do not kill the lone scout on the way
            b.Occupancy.ClearReference(beast.Id); beast.Health = 0; beast.Record[0x19] = 0;
        }
        var playerCastle = b.PlayerCastle;
        var ilyaCastle = b.Actors.First(a => a.Alive && a.Structure && a.Record[3] == b.Rules.EnemySlot && a.Source.TemplateName == "Замок");

        // Place footman near the far NW corner behind the player's castle (>= 50 cells from Ilya's castle).
        Vector2I? startCell = null;
        for (int y = 4; y < 20 && startCell == null; y++)
            for (int x = 4; x < 20 && startCell == null; x++)
            {
                var c = new Vector2I(x, y);
                if (b.Inside(c) && b.CanStand(b.Hero, c) && b.CellEmptyForTest(c)) startCell = c;
            }
        Check(startCell != null, "Found start cell near NW corner of Map 1");
        if (startCell == null) return;
        var footman = b.SpawnForTest(0, startCell.Value, 0);   // ARMY__02 Ополченец

        // Pick a free walkable cell right beside Ilya's castle.
        Vector2I? destCell = null;
        for (int r = 3; r <= 8 && destCell == null; r++)
            for (int dy = -r; dy <= r && destCell == null; dy++)
                for (int dx = -r; dx <= r && destCell == null; dx++)
                {
                    var c = ilyaCastle.Cell + new Vector2I(dx, dy);
                    if (b.Inside(c) && b.CanStand(footman, c) && b.CellEmptyForTest(c)) destCell = c;
                }
        Check(destCell != null, $"Found destination near Ilya's castle ({ilyaCastle.Cell})");
        if (destCell == null) return;

        int distance = Math.Max(Math.Abs(destCell.Value.X - footman.Cell.X), Math.Abs(destCell.Value.Y - footman.Cell.Y));
        Check(distance >= 50, $"Cross-map distance to Ilya's castle is far ({distance} cells: {footman.Cell} -> {destCell.Value})");

        // Issue ONE single Move order and never issue another order.
        b.Move([footman.Id], destCell.Value);
        int ticks = 0;
        for (; ticks < 5000 && footman.Alive && footman.Cell != destCell.Value; ticks += 10)
            Steps(b, 10);
        int finalDist = Math.Max(Math.Abs(footman.Cell.X - ilyaCastle.Cell.X), Math.Abs(footman.Cell.Y - ilyaCastle.Cell.Y));
        Check(footman.Alive && (footman.Cell == destCell.Value || finalDist <= 8),
            $"Footman crossed Map 1 to Ilya's castle on a single Move order (start {startCell.Value}, goal {destCell.Value}, ended at {footman.Cell}, dist to castle {finalDist}, ticks {ticks})");
    }

    private void RoutesSaveAndLegacyChecks()
    {
        // Both journal and WorldImage restore LongRoutes and active mid-walk routes identically.
        foreach (bool image in new[] { false, true })
        {
            using var b = StrongBattle(1, 1);
            b.FrameBudgetMs = b.SearchTimeLimitMs = 0;
            b.Recording = true;
            var place = CampaignEpisode.Load().PlaceOf(1)!.Value; b.CampaignPlace = ((byte)place.X, (byte)place.Y);
            b.TakeLongRoutes();
            var goal = b.Actors.First(a => a.Alive && a.Structure && a.Record[3] == b.Rules.EnemySlot && a.Source.TemplateName == "Замок").Cell + new Vector2I(4, 4);
            b.Move([b.Hero.Id], goal);
            Steps(b, 80);
            b.Sounds.Clear(); b.SyncObjectPool();
            using var kept = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "routes-save", image: image));
            kept.SyncObjectPool();
            string diff = WorldImage.Differ(b, kept, image ? [] : WorldImage.OfReplay);
            Check(kept.LongRoutes && kept.LoadedFromImage == image && diff == "",
                $"Save restores LongRoutes identically (image={image}, diff={diff})");
        }

        // Pre-G194 WorldImage loads cleanly with LongRoutes off.
        var old = SkirmishSave.Unpack(Godot.FileAccess.GetFileAsBytes("res://tests/fixtures/save-compatibility/1101-map1-500.sav"));
        using var legacy = SkirmishMain.RestoreSkirmish(old);
        Check(legacy.LoadedFromImage && !legacy.LongRoutes, "Pre-G194 WorldImage loads cleanly with LongRoutes off");
    }
}
