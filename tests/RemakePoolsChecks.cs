using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using Godot;
using Northwind;

/// <summary>G193 checks: expandable per-owner object pool and route pool under journal order <c>BigPools</c> (5000+ objects/routes, 3000 live ARMY__01 warriors with 1000 simultaneous routes moving within 1 minute,
/// detachment and reuse across block boundaries, journal &amp; WorldImage save/load, pre-G193 compatibility, and pure port isolation).</summary>
public partial class TestRunner
{
    private void RemakePoolsChecks()
    {
        int before = MapAssets.Current;
        try
        {
            PoolsPurePortLimitChecks();
            PoolsFiveThousandCapacityChecks();
            PoolsThreeThousandWarriorsAndRoutesChecks();
            PoolsSaveAndLegacyChecks();
        }
        finally { MapAssets.Current = before; }
    }

    private void PoolsPurePortLimitChecks()
    {
        using var port = StrongBattle(1, 0);
        int owner = port.Rules.HordeSlot;
        Check(!port.BigPools && !port.ObjectPool.Grow && !port.RoutePool.Grow, "Pure port keeps BigPools off");

        // Original 64 KiB per-owner object pool ceiling (~1333 ARMY__01 49-byte records).
        byte army = 1, template = 0;   // ARMY__01 swordsman (49 bytes)
        int placed = 0;
        for (int i = 0; i < 2000; i++)
        {
            if (port.ObjectPool.Place(owner, army, template, 320, 320, 1, 100, 0) < 0) break;
            placed++;
        }
        Check(placed is >= 1200 and <= 1340, $"Without BigPools one owner hits the original 64 KiB object limit ({placed} ARMY__01 records)");

        // Original 128-block per-owner route pool ceiling.
        var path = new byte[] { 2, 2, 8 };
        var recs = new List<byte[]>();
        int routed = 0;
        for (int i = 0; i < 200; i++)
        {
            var r = new byte[49]; r[3] = (byte)owner; OriginalRoutePool.SetCursor(r, OriginalRoutePool.NoRoute);
            if (!port.RoutePool.Allocate(r, path)) break;
            recs.Add(r); routed++;
        }
        Check(routed == OriginalRoutePool.BlocksPerOwner, $"Without BigPools one owner hits the original 128-route limit ({routed})");
        foreach (var r in recs) port.RoutePool.Release(r);
    }

    private void PoolsFiveThousandCapacityChecks()
    {
        using var b = StrongBattle(1, 1);
        b.TakeBigPools();
        int owner = b.Rules.HordeSlot;
        Check(b.BigPools && b.ObjectPool.Grow && b.RoutePool.Grow, "BigPools enables growth in both pools");

        // 5000 objects for one owner in ObjectPool (must exceed 64 KiB and cross extension block boundaries without colliding with other owners).
        var offsets = new List<int>(5000);
        for (int i = 0; i < 5000; i++)
        {
            int at = b.ObjectPool.Place(owner, 1, 0, 320, 320, 1, 100, 0);
            if (at < 0) break;
            offsets.Add(at);
        }
        var chain = b.ObjectPool.Chain(owner).ToList();
        bool monotonic = true;
        for (int i = 1; i < chain.Count; i++) if (chain[i] <= chain[i - 1]) { monotonic = false; break; }
        bool noOtherOwnerHit = offsets.All(o => o >= owner * SkirmishObjectPool.Span && o < (owner + 1) * SkirmishObjectPool.Span || o >= SkirmishObjectPool.Owners * SkirmishObjectPool.Span);
        Check(offsets.Count == 5000 && offsets.All(o => o >= 0) && monotonic && noOtherOwnerHit && chain.Count >= 5000,
            $"BigPools holds 5000 objects for one owner in a monotonic disjoint chain ({offsets.Count} placed, chain {chain.Count}, max offset 0x{offsets[^1]:X})");

        // 5000 simultaneous routes for one owner in RoutePool, plus release/reuse without unbounded growth.
        var path = new byte[] { 2, 2, 8 };
        var routeRecs = new List<byte[]>(5000);
        var routeBlocks = new HashSet<int>();
        for (int i = 0; i < 5000; i++)
        {
            var r = new byte[49]; r[3] = (byte)owner; OriginalRoutePool.SetCursor(r, OriginalRoutePool.NoRoute);
            if (!b.RoutePool.Allocate(r, path)) break;
            routeRecs.Add(r);
            routeBlocks.Add((int)(OriginalRoutePool.Cursor(r) / 2) / OriginalRoutePool.BlockBytes);
        }
        int lenAfter5000 = b.RoutePool.Bytes.Length;
        Check(routeRecs.Count == 5000 && routeBlocks.Count == 5000, $"BigPools holds 5000 simultaneous routes for one owner ({routeRecs.Count} routes, {routeBlocks.Count} distinct blocks, pool {lenAfter5000} bytes)");
        for (int i = 500; i < 1000; i++) b.RoutePool.Release(routeRecs[i]);
        for (int i = 500; i < 1000; i++) Check(b.RoutePool.Allocate(routeRecs[i], path), $"Re-allocating freed extra route {i}");
        Check(b.RoutePool.Bytes.Length == lenAfter5000, $"Released extra route blocks are reused without growing the pool ({b.RoutePool.Bytes.Length} == {lenAfter5000})");
        foreach (var r in routeRecs) b.RoutePool.Release(r);
    }

    private void PoolsThreeThousandWarriorsAndRoutesChecks()
    {
        using var b = StrongBattle(1, 1);
        b.AiEnabled = false;
        b.Recording = true;
        b.TakeBigPools();
        byte slot = (byte)b.Rules.HordeSlot;
        var probe = b.Hero.Alive ? b.Hero : b.Actors.First(a => a.Alive && !a.Structure);

        // Collect 3000+ free walkable cells on Map 1 (128x128), leaving a 1-cell margin for movement.
        var spots = new List<Vector2I>(3200);
        for (int y = 3; y < b.Map.Height - 3 && spots.Count < 3200; y++)
            for (int x = 3; x < b.Map.Width - 3 && spots.Count < 3200; x++)
            {
                var c = new Vector2I(x, y);
                if (b.CanStand(probe, c) && b.CellEmptyForTest(c)) spots.Add(c);
            }
        Check(spots.Count >= 3000, $"Map 1 has at least 3000 free walkable cells ({spots.Count})");
        if (spots.Count < 3000) return;

        // Spawn 3000 live ARMY__01 warriors in three 1000-unit stages so we can also benchmark 10 s (182 ticks) at 1000, 2000, and 3000 live warriors.
        var warriors = new List<SkirmishActor>(3000);
        var bench = new List<string>();
        foreach (int target in new[] { 1000, 2000, 3000 })
        {
            while (warriors.Count < target)
            {
                var w = b.SpawnHordeForTest(0, spots[warriors.Count], slot);
                if (w == null) break;
                warriors.Add(w);
            }
            var sw = Stopwatch.StartNew();
            Steps(b, 182);
            bench.Add($"{target}:{sw.Elapsed.TotalSeconds:0.00}s");
        }
        GD.Print($"POOLS_BENCH 10s (182 updates): {string.Join(", ", bench)}");

        int inExtra = warriors.Count(w => w.PoolRecord >= SkirmishObjectPool.Owners * SkirmishObjectPool.Span);
        Check(warriors.Count == 3000 && warriors.All(w => w.PoolRecord >= 0) && inExtra > 1500,
            $"3000 ARMY__01 warriors stand with PoolRecord >= 0 ({warriors.Count} spawned, {inExtra} in extension blocks)");

        // Verify chain walkers traverse both Block 0 and extension blocks seamlessly.
        var chainSet = b.ObjectPool.Chain(slot).ToHashSet();
        int templatesWalked = b.ChainTemplatesForTest(slot).Count;
        int recordsWalked = b.ChainRecords(slot).Count();
        Check(warriors.All(w => chainSet.Contains(w.PoolRecord)) && templatesWalked >= 3000 && recordsWalked >= 3000,
            $"Chain walkers reach all 3000 warriors across block boundaries (chain {chainSet.Count}, templates {templatesWalked}, records {recordsWalked})");

        // WorldImage save/load at 3000 warriors preserves the exact count and state.
        b.SyncObjectPool();
        using (var img = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "pools-3000", image: true)))
        {
            int restoredWarriors = img.Actors.Count(a => a.Alive && a.Record[3] == slot && a.Source.TemplateFile == Skirmish.HordeFile && a.PoolRecord >= 0);
            string diff = WorldImage.Differ(b, img);
            Check(img.LoadedFromImage && img.BigPools && restoredWarriors == warriors.Count && diff == "",
                $"WorldImage restores all {restoredWarriors}/{warriors.Count} warriors identically ({diff})");
        }

        // Detach killed warriors spanning Block 0 and extension blocks, then confirm freed slots are reused.
        var toKill = warriors.Take(50).Concat(warriors.Skip(1500).Take(50)).ToList();
        var freedOffsets = toKill.Select(w => w.PoolRecord).ToHashSet();
        foreach (var victim in toKill)
        {
            b.Occupancy.ClearReference(victim.Id);
            b.DetachFromPool(victim);
            victim.Health = 0; victim.Record[0x19] = 0;
        }
        var chainAfterDetach = b.ObjectPool.Chain(slot).ToHashSet();
        Check(toKill.All(w => w.PoolRecord == Skirmish.PoolDetached) && freedOffsets.All(o => !chainAfterDetach.Contains(o)),
            $"100 killed warriors across Block 0 and extension blocks leave the chain cleanly");
        int reused = 0, reusedInBlock0 = 0, reusedInExtra = 0;
        for (int i = 0; i < toKill.Count; i++)
        {
            var fresh = b.SpawnHordeForTest(0, toKill[i].Cell, slot);
            if (fresh == null) continue;
            warriors.Add(fresh);
            if (freedOffsets.Contains(fresh.PoolRecord))
            {
                reused++;
                if (fresh.PoolRecord < SkirmishObjectPool.Owners * SkirmishObjectPool.Span) reusedInBlock0++;
                else reusedInExtra++;
            }
        }
        Check(reused >= 80 && reusedInBlock0 > 0 && reusedInExtra > 0,
            $"Freed pool slots are reused in both Block 0 and extension blocks ({reused}/100 reused: block0={reusedInBlock0}, extra={reusedInExtra})");

        // 1000 warriors simultaneously hold routes and move within 1 minute (1092 updates).
        // Pick 1000 living warriors whose southern/eastern neighbour cell is walkable and give each a real path + native walk order 48h.
        var movers = new List<(SkirmishActor Unit, Vector2I Start, Vector2I Goal)>(1000);
        // Clear occupancy of non-movers in a thin strip? Better: pick 1000 warriors on a fresh battle with generous spacing so every one of the 1000 has a free step!
        using var walkBattle = StrongBattle(1, 1);
        walkBattle.AiEnabled = false;
        walkBattle.TakeBigPools();
        foreach (var other in walkBattle.Actors.Where(a => a.Alive && !a.Structure && a.Record[3] != slot).ToList())
        {   // keep wildlife/garrisons from killing or blocking the 1000 test walkers
            walkBattle.Occupancy.ClearReference(other.Id); walkBattle.DetachFromPool(other); other.Health = 0; other.Record[0x19] = 0;
        }
        var dirs = new[] { new Vector2I(1, 0), new Vector2I(0, 1), new Vector2I(-1, 0), new Vector2I(0, -1) };
        var reserved = new HashSet<Vector2I>();
        for (int y = 3; y < walkBattle.Map.Height - 4 && movers.Count < 1000; y += 2)
        {
            for (int x = 3; x < walkBattle.Map.Width - 4 && movers.Count < 1000; x += 2)
            {
                var start = new Vector2I(x, y);
                if (reserved.Contains(start) || !walkBattle.CanStand(probe, start) || !walkBattle.CellEmptyForTest(start)) continue;
                Vector2I? goal = null;
                foreach (var d in dirs)
                {
                    var g = start + d;
                    if (!reserved.Contains(g) && walkBattle.Inside(g) && walkBattle.CanStand(probe, g) && walkBattle.CellEmptyForTest(g)) { goal = g; break; }
                }
                if (goal is not { } dst) continue;
                var man = walkBattle.SpawnHordeForTest(0, start, slot);
                if (man == null) break;
                reserved.Add(start); reserved.Add(dst);
                movers.Add((man, start, dst));
            }
        }
        int routesHeld = 0;
        foreach (var (man, start, dst) in movers)
        {
            walkBattle.OrderWalkForTest(man, dst);
            if (man.Route.Set([start, dst])) routesHeld++;
        }
        Check(movers.Count == 1000 && routesHeld == 1000, $"1000 warriors of one owner hold simultaneous routes ({routesHeld}/{movers.Count})");
        var movedIds = new HashSet<uint>();
        for (int t = 0; t < 1092 && movedIds.Count < movers.Count; t += 12)
        {
            Steps(walkBattle, 12);
            foreach (var (man, start, _) in movers) if (man.Cell != start) movedIds.Add(man.Id);
        }
        Check(movedIds.Count == 1000, $"All 1000 warriors with simultaneous routes move within 1 minute ({movedIds.Count}/{movers.Count})");
    }

    private void PoolsSaveAndLegacyChecks()
    {
        // Journal and WorldImage round-trip with BigPools enabled.
        foreach (bool image in new[] { false, true })
        {
            using var b = StrongBattle(1, 1);
            b.FrameBudgetMs = b.SearchTimeLimitMs = 0;
            b.Recording = true;
            var place = CampaignEpisode.Load().PlaceOf(1)!.Value; b.CampaignPlace = ((byte)place.X, (byte)place.Y);
            b.TakeBigPools();
            b.TakeSurvival();
            Steps(b, 4000, () => b.Wave == 1);
            Steps(b, 60);
            b.Sounds.Clear(); b.SyncObjectPool();
            using var kept = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "pools-save", image: image));
            kept.SyncObjectPool();
            string diff = WorldImage.Differ(b, kept, image ? [] : WorldImage.OfReplay);
            Check(kept.BigPools && kept.ObjectPool.Grow && kept.RoutePool.Grow && kept.RaidersAlive == b.RaidersAlive && kept.LoadedFromImage == image && diff == "",
                $"Save restores BigPools identically (image={image}, raiders={kept.RaidersAlive}/{b.RaidersAlive}, diff={diff})");
        }

        // Pre-G193 WorldImage loads cleanly with BigPools off.
        var old = SkirmishSave.Unpack(Godot.FileAccess.GetFileAsBytes("res://tests/fixtures/save-compatibility/1101-map1-500.sav"));
        using var legacy = SkirmishMain.RestoreSkirmish(old);
        Check(legacy.LoadedFromImage && !legacy.BigPools && !legacy.ObjectPool.Grow && !legacy.RoutePool.Grow,
            $"Pre-G193 WorldImage loads cleanly with BigPools off (image {legacy.LoadedFromImage}: {WorldImage.Refused}, pools {legacy.BigPools} {legacy.ObjectPool.Grow} {legacy.RoutePool.Grow})");
    }
}
